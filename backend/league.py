"""
XP defteri ve haftalık lig (01.12.2026).

XP DEFTERİ (xp_events): Öğrencinin kazandığı her XP bir satırdır; (öğrenci, kaynak, ref) tekildir,
aynı kazanç iki kez yazılamaz. Kaynaklar:
  - lesson: Sunucunun puanladığı ders (/api/path/lesson/finish). İlk bitiş tam XP; aynı dersin
    tekrarı günde bir kez REPEAT_LESSON_XP. (Eskiden her tekrar tam XP veriyordu; ödüllü ligde
    en kolay dersi tekrarlayarak sınırsız XP toplanırdı.)
  - task / task_bonus: Günlük görevler (gün + görev başına bir kez).
Telefonun kendi bildirdiği ders sonucu (/api/path/result) deftere XP YAZMAZ.
Bir öğrenci günde en fazla DAILY_XP_CAP XP kazanabilir.

HAFTALIK LİG: Pazartesi 00:00 - Pazar 23:59 (Türkiye saati). Katılım gönüllü, takma adla.
Her üniversitenin kendi ligi vardır; hafta bitince en az LEAGUE_MIN_PLAYERS katılımcılı liglerde
ilk LEAGUE_WINNERS kişi ödüle aday olur. Sıralama: haftalık XP (çok olan önde), eşitlikte o XP'ye
DAHA ÖNCE ulaşan önde. KURA YOK: kazanan yalnızca başarı sıralamasıyla belirlenir (şans unsuru
girerse iş Milli Piyango iznine tabi çekilişe döner). Ödül (ücretsiz üniversite paketi) yönetici
onayından sonra öğrencinin kullanımına açılır.
"""
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from database import get_db

TURKEY_TZ = timezone(timedelta(hours=3))
REPEAT_LESSON_XP = 3
DAILY_XP_CAP = 250
LEAGUE_WINNERS = int(os.getenv("LEAGUE_WINNERS", "3") or 3)
LEAGUE_MIN_PLAYERS = int(os.getenv("LEAGUE_MIN_PLAYERS", "5") or 5)
LEADERBOARD_SIZE = 50
REWARD_LABEL = "Ücretsiz üniversite paketi"

_NICK_RE = re.compile(r"^[A-Za-z0-9ÇĞİÖŞÜçğıöşü_.-]{3,20}$")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS xp_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    source TEXT NOT NULL,
    ref TEXT NOT NULL,
    xp INTEGER NOT NULL,
    day TEXT NOT NULL,
    week TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (user_id, source, ref)
);
CREATE INDEX IF NOT EXISTS idx_xp_events_week ON xp_events(week, user_id);
CREATE INDEX IF NOT EXISTS idx_xp_events_day ON xp_events(user_id, day);

CREATE TABLE IF NOT EXISTS league_members (
    user_id INTEGER PRIMARY KEY,
    nickname TEXT NOT NULL,
    nickname_key TEXT NOT NULL UNIQUE,
    league TEXT NOT NULL,
    terms_version TEXT NOT NULL,
    joined_at TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS league_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week TEXT NOT NULL,
    league TEXT NOT NULL,
    rank INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    nickname TEXT NOT NULL,
    xp INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    reward_university TEXT,
    note TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT,
    redeemed_at TEXT,
    UNIQUE (week, league, rank)
);
CREATE TABLE IF NOT EXISTS league_weeks_settled (
    week TEXT PRIMARY KEY,
    settled_at TEXT NOT NULL
);
"""

TERMS_VERSION = "01.12.2026"


# ---------------------------------------------------------------- zaman

def now_tr(now: Optional[datetime] = None) -> datetime:
    return (now or datetime.now(timezone.utc)).astimezone(TURKEY_TZ)


def week_id(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def week_bounds(week: str) -> Dict[str, str]:
    y, w = week.split("-W")
    monday = date.fromisocalendar(int(y), int(w), 1)
    return {"start": monday.isoformat(), "end": (monday + timedelta(days=6)).isoformat()}


def _now_iso(now: Optional[datetime] = None) -> str:
    return now_tr(now).isoformat(timespec="seconds")


# ---------------------------------------------------------------- kurulum

def init_league_tables() -> None:
    conn = get_db()
    with conn:
        conn.executescript(_SCHEMA)
    conn.close()


def _conn():
    conn = get_db()
    conn.executescript(_SCHEMA)  # tablo yoksa (yeni/başka veritabanı) sorgular çökmesin
    return conn


# ---------------------------------------------------------------- XP defteri

def award_xp(user_id: int, source: str, ref: str, xp: int, now: Optional[datetime] = None) -> int:
    """XP yazar ve gerçekten yazılan miktarı döndürür (tekrar ya da günlük tavan aşımında 0)."""
    xp = int(xp)
    if xp <= 0:
        return 0
    t = now_tr(now)
    day = t.date().isoformat()
    conn = _conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        exists = conn.execute("SELECT 1 FROM xp_events WHERE user_id = ? AND source = ? AND ref = ?",
                              (user_id, source, ref)).fetchone()
        if exists:
            conn.rollback()
            return 0
        today_total = conn.execute("SELECT COALESCE(SUM(xp), 0) FROM xp_events WHERE user_id = ? AND day = ?",
                                   (user_id, day)).fetchone()[0]
        granted = max(0, min(xp, DAILY_XP_CAP - int(today_total)))
        # Tavan dolsa da satır yazılır (0 XP): aynı kazanç daha sonra yeniden verilmesin.
        conn.execute(
            "INSERT INTO xp_events (user_id, source, ref, xp, day, week, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, source, ref, granted, day, week_id(t.date()), _now_iso(now)),
        )
        conn.commit()
        return granted
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def award_lesson_xp(user_id: int, node_id: str, xp: int, first_completion: bool, stars: int,
                    now: Optional[datetime] = None) -> int:
    """Sunucunun puanladığı ders sonucu: ilk bitiş tam XP, tekrar günde bir kez az XP."""
    if not stars:
        return 0
    if first_completion:
        return award_xp(user_id, "lesson", node_id, xp, now)
    day = now_tr(now).date().isoformat()
    return award_xp(user_id, "lesson_repeat", f"{node_id}:{day}", min(int(xp), REPEAT_LESSON_XP), now)


def xp_summary(user_id: int, now: Optional[datetime] = None) -> Dict[str, Any]:
    t = now_tr(now)
    conn = _conn()
    row = conn.execute(
        """SELECT COALESCE(SUM(xp), 0) AS total,
                  COALESCE(SUM(CASE WHEN week = ? THEN xp END), 0) AS week,
                  COALESCE(SUM(CASE WHEN day = ? THEN xp END), 0) AS today
           FROM xp_events WHERE user_id = ?""",
        (week_id(t.date()), t.date().isoformat(), user_id),
    ).fetchone()
    conn.close()
    return {"total": int(row["total"]), "week": int(row["week"]), "today": int(row["today"]),
            "daily_cap": DAILY_XP_CAP}


# ---------------------------------------------------------------- lig üyeliği

def league_for_user(user_row: Dict[str, Any]) -> str:
    """Öğrencinin ligi: doğrulanmış okulu, yoksa kayıtta seçtiği okul."""
    uni = (user_row.get("verified_university") or user_row.get("university_id") or "general").strip()
    return uni or "general"


def normalize_nickname(nick: str) -> str:
    return " ".join((nick or "").split())


def nickname_error(nick: str) -> Optional[str]:
    if not _NICK_RE.match(nick):
        return "Takma ad 3-20 karakter olmalı; harf, rakam, nokta, tire ve alt çizgi kullanılabilir."
    if "@" in nick or re.search(r"\d{6,}", nick):
        return "Takma adda e-posta adresi ya da numara kullanma."
    return None


def get_member(user_id: int) -> Optional[Dict[str, Any]]:
    conn = _conn()
    row = conn.execute("SELECT * FROM league_members WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def join_league(user_id: int, nickname: str, league: str, now: Optional[datetime] = None) -> Dict[str, Any]:
    nick = normalize_nickname(nickname)
    err = nickname_error(nick)
    if err:
        return {"ok": False, "detail": err}
    key = nick.casefold()
    conn = _conn()
    try:
        taken = conn.execute("SELECT user_id FROM league_members WHERE nickname_key = ? AND user_id != ?",
                             (key, user_id)).fetchone()
        if taken:
            return {"ok": False, "detail": "Bu takma ad kullanılıyor, başka bir tane seç."}
        with conn:
            conn.execute(
                """INSERT INTO league_members (user_id, nickname, nickname_key, league, terms_version, joined_at, active)
                   VALUES (?, ?, ?, ?, ?, ?, 1)
                   ON CONFLICT(user_id) DO UPDATE SET nickname = excluded.nickname,
                       nickname_key = excluded.nickname_key, league = excluded.league,
                       terms_version = excluded.terms_version, active = 1""",
                (user_id, nick, key, league, TERMS_VERSION, _now_iso(now)),
            )
    finally:
        conn.close()
    return {"ok": True, "nickname": nick, "league": league}


def leave_league(user_id: int) -> None:
    conn = _conn()
    with conn:
        conn.execute("UPDATE league_members SET active = 0 WHERE user_id = ?", (user_id,))
    conn.close()


# ---------------------------------------------------------------- sıralama

def standings(league: str, week: str, conn=None) -> List[Dict[str, Any]]:
    """Ligin haftalık sıralaması. Eşitlikte o toplama daha önce ulaşan önde (son kazanç zamanı)."""
    own = conn is None
    conn = conn or _conn()
    rows = conn.execute(
        """SELECT m.user_id, m.nickname, SUM(e.xp) AS xp, MAX(e.created_at) AS reached_at
           FROM league_members m JOIN xp_events e ON e.user_id = m.user_id AND e.week = ?
           WHERE m.league = ? AND m.active = 1
           GROUP BY m.user_id HAVING SUM(e.xp) > 0
           ORDER BY xp DESC, reached_at ASC, m.user_id ASC""",
        (week, league),
    ).fetchall()
    if own:
        conn.close()
    return [{"rank": i + 1, "user_id": r["user_id"], "nickname": r["nickname"], "xp": int(r["xp"]),
             "reached_at": r["reached_at"]} for i, r in enumerate(rows)]


def league_view(user_id: int, league_hint: str, now: Optional[datetime] = None) -> Dict[str, Any]:
    t = now_tr(now)
    week = week_id(t.date())
    member = get_member(user_id)
    league = member["league"] if member and member["active"] else league_hint
    table = standings(league, week)
    me = next((r for r in table if r["user_id"] == user_id), None)
    top = [{"rank": r["rank"], "nickname": r["nickname"], "xp": r["xp"], "me": r["user_id"] == user_id}
           for r in table[:LEADERBOARD_SIZE]]
    ends = datetime.combine(date.fromisoformat(week_bounds(week)["end"]) + timedelta(days=1),
                            datetime.min.time(), tzinfo=TURKEY_TZ)
    return {
        "week": week, **week_bounds(week),
        "seconds_left": max(0, int((ends - t).total_seconds())),
        "league": league,
        "joined": bool(member and member["active"]),
        "nickname": member["nickname"] if member else None,
        "my_rank": me["rank"] if me else None,
        "players": len(table),
        "leaderboard": top,
        "winners": LEAGUE_WINNERS,
        "min_players": LEAGUE_MIN_PLAYERS,
        "reward": REWARD_LABEL,
        "terms_version": TERMS_VERSION,
        "xp": xp_summary(user_id, now),
    }


# ---------------------------------------------------------------- hafta kapanışı

def settle_due_weeks(now: Optional[datetime] = None) -> int:
    """Biten ve henüz kapatılmamış haftaların kazananlarını 'pending' (yönetici onayı bekliyor) yazar."""
    current = week_id(now_tr(now).date())
    conn = _conn()
    created = 0
    try:
        weeks = [r[0] for r in conn.execute(
            "SELECT DISTINCT week FROM xp_events WHERE week < ? AND week NOT IN (SELECT week FROM league_weeks_settled)",
            (current,),
        ).fetchall()]
        for week in sorted(weeks):
            leagues = [r[0] for r in conn.execute("SELECT DISTINCT league FROM league_members").fetchall()]
            with conn:
                for league in leagues:
                    table = standings(league, week, conn)
                    if len(table) < LEAGUE_MIN_PLAYERS:
                        continue
                    for r in table[:LEAGUE_WINNERS]:
                        cur = conn.execute(
                            """INSERT OR IGNORE INTO league_results (week, league, rank, user_id, nickname, xp, status, created_at)
                               VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)""",
                            (week, league, r["rank"], r["user_id"], r["nickname"], r["xp"], _now_iso(now)),
                        )
                        created += cur.rowcount
                conn.execute("INSERT OR IGNORE INTO league_weeks_settled (week, settled_at) VALUES (?, ?)",
                             (week, _now_iso(now)))
    finally:
        conn.close()
    return created


def list_results(status: Optional[str] = None, limit: int = 200) -> List[Dict[str, Any]]:
    conn = _conn()
    q = "SELECT * FROM league_results"
    args: List[Any] = []
    if status and status != "all":
        q += " WHERE status = ?"
        args.append(status)
    q += " ORDER BY week DESC, league, rank LIMIT ?"
    args.append(limit)
    rows = [dict(r) for r in conn.execute(q, args).fetchall()]
    conn.close()
    return rows


def decide_result(result_id: int, approve: bool, note: str = "", now: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
    conn = _conn()
    try:
        row = conn.execute("SELECT * FROM league_results WHERE id = ?", (result_id,)).fetchone()
        if not row or row["status"] not in ("pending", "approved", "rejected"):
            return None
        with conn:
            conn.execute("UPDATE league_results SET status = ?, note = ?, decided_at = ? WHERE id = ?",
                         ("approved" if approve else "rejected", note[:300], _now_iso(now), result_id))
        out = dict(conn.execute("SELECT * FROM league_results WHERE id = ?", (result_id,)).fetchone())
    finally:
        conn.close()
    return out


def user_rewards(user_id: int) -> List[Dict[str, Any]]:
    conn = _conn()
    rows = conn.execute(
        """SELECT id, week, league, rank, xp, status, reward_university, redeemed_at FROM league_results
           WHERE user_id = ? AND status IN ('approved', 'redeemed') ORDER BY week DESC""",
        (user_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def redeem_reward(user_id: int, result_id: int, university_id: str, now: Optional[datetime] = None) -> Dict[str, Any]:
    """Onaylı ödülle seçilen üniversitenin paketini açar. Satış/fatura kaydı OLUŞTURMAZ (ücretsiz ödül)."""
    conn = _conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT status FROM league_results WHERE id = ? AND user_id = ?",
                           (result_id, user_id)).fetchone()
        if not row:
            conn.rollback()
            return {"ok": False, "code": 404, "detail": "Ödül bulunamadı."}
        if row["status"] != "approved":
            conn.rollback()
            return {"ok": False, "code": 409, "detail": "Bu ödül kullanılamaz (onay bekliyor ya da zaten kullanıldı)."}
        u = conn.execute("SELECT unlocked_universities FROM users WHERE id = ?", (user_id,)).fetchone()
        try:
            unlocked = json.loads(u["unlocked_universities"]) if u and u["unlocked_universities"] else ["general"]
        except Exception:
            unlocked = ["general"]
        if university_id in unlocked:
            conn.rollback()
            return {"ok": False, "code": 409, "detail": "Bu üniversitenin paketi zaten açık; başka bir üniversite seç."}
        unlocked.append(university_id)
        conn.execute("UPDATE users SET unlocked_universities = ? WHERE id = ?", (json.dumps(unlocked), user_id))
        conn.execute("UPDATE league_results SET status = 'redeemed', reward_university = ?, redeemed_at = ? WHERE id = ?",
                     (university_id, _now_iso(now), result_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {"ok": True, "university_id": university_id, "unlocked_universities": unlocked}
