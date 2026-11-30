"""
Hata takibi ve izleme (üçüncü taraf servis yok; veriler kendi veritabanımızda kalır):
- Sunucudaki beklenmeyen hatalar, tarayıcı (web) ve mobil uygulama hataları `error_events` tablosunda
  "parmak izi"ne göre gruplanır: aynı hata tekrar edince yeni satır açılmaz, sayaç artar.
- Yeni bir hata (ya da çözüldü işaretlenip tekrar eden) yöneticiye e-postayla bildirilir; günde en fazla
  ALERT_DAILY_LIMIT bildirim (Brevo kotası korunur).
- Kayıtlarda şifre, oturum belirteci ve sorgu dizesi tutulmaz (scrub). 90 günden eski kayıtlar silinir.
"""
import hashlib
import logging
import os
import re
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

try:
    from database import get_db
except ImportError:  # paket olarak içe aktarıldığında
    from backend.database import get_db

log = logging.getLogger("prepmaster.monitoring")

ERROR_KINDS = ("server", "web", "mobile")
RETENTION_DAYS = 90
ALERT_DAILY_LIMIT = 10
STARTED_AT = datetime.now(timezone.utc)


def app_version() -> str:
    """Yayındaki commit (Railway GitHub'dan yayınlarken RAILWAY_GIT_COMMIT_SHA verir)."""
    sha = (os.getenv("RAILWAY_GIT_COMMIT_SHA") or os.getenv("GIT_COMMIT_SHA") or "").strip()
    return sha[:7] if sha else "yerel"


def init_monitoring_tables() -> None:
    conn = get_db()
    with conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS error_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fingerprint TEXT NOT NULL UNIQUE,
                kind TEXT NOT NULL,
                message TEXT NOT NULL,
                detail TEXT,
                location TEXT,
                last_path TEXT,
                last_user_id INTEGER,
                last_user_agent TEXT,
                app_version TEXT,
                count INTEGER DEFAULT 1,
                first_seen TEXT DEFAULT CURRENT_TIMESTAMP,
                last_seen TEXT DEFAULT CURRENT_TIMESTAMP,
                resolved INTEGER DEFAULT 0,
                resolved_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_error_events_open ON error_events(resolved, last_seen);
        """)
    conn.close()


# ---------------- Kişisel/gizli veriyi ayıklama ----------------
_SCRUB_PATTERNS = [
    (re.compile(r"(?i)bearer\s+[a-z0-9._\-]+"), "Bearer ***"),
    (re.compile(r"(?i)eyJ[a-z0-9_\-]+\.[a-z0-9_\-]+\.[a-z0-9_\-]+"), "***jwt***"),
    (re.compile(r"(?i)((?:password|parola|sifre|şifre|token|secret|api[_-]?key|merchant_(?:key|salt))[\"']?\s*[:=]\s*)[\"']?[^\s\"'&,}]+"), r"\1***"),
    (re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"), "***@***"),
]


def scrub(text: Optional[str], limit: int) -> str:
    s = str(text or "")
    for pattern, repl in _SCRUB_PATTERNS:
        s = pattern.sub(repl, s)
    return s[:limit]


def path_only(url_or_path: Optional[str]) -> str:
    """Sorgu dizesini ve parçayı atar (?token=... gibi değerler kaydedilmesin)."""
    s = str(url_or_path or "")
    s = re.sub(r"^https?://[^/]+", "", s)
    return s.split("?", 1)[0].split("#", 1)[0][:200]


def fingerprint(kind: str, message: str, location: str) -> str:
    # Sayılar ve kimlikler değişse de aynı hata aynı grupta kalsın
    norm = re.sub(r"\d+", "N", f"{kind}|{message[:200]}|{location}")
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:20]


# ---------------- Kayıt ----------------
def record_error(kind: str, message: str, detail: str = "", location: str = "", path: str = "",
                 user_id: Optional[int] = None, user_agent: str = "", version: str = "") -> Dict[str, Any]:
    """Hatayı kaydeder. Dönen sözlükte `alert`: bu hata için bildirim gönderilmeli mi (yeni ya da yeniden açıldı)."""
    kind = kind if kind in ERROR_KINDS else "web"
    message = scrub(message, 500) or "(boş hata mesajı)"
    detail = scrub(detail, 6000)
    location = scrub(location, 300)
    fp = fingerprint(kind, message, location)
    conn = get_db()
    row = conn.execute("SELECT id, resolved FROM error_events WHERE fingerprint = ?", (fp,)).fetchone()
    with conn:
        if row:
            conn.execute(
                """UPDATE error_events SET count = count + 1, last_seen = CURRENT_TIMESTAMP, detail = ?,
                       last_path = ?, last_user_id = ?, last_user_agent = ?, app_version = ?,
                       resolved = 0, resolved_at = NULL WHERE id = ?""",
                (detail, path_only(path), user_id, scrub(user_agent, 200), version[:40], row["id"]),
            )
            result = {"id": row["id"], "new": False, "alert": bool(row["resolved"])}
        else:
            cur = conn.execute(
                """INSERT INTO error_events (fingerprint, kind, message, detail, location, last_path, last_user_id,
                       last_user_agent, app_version) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (fp, kind, message, detail, location, path_only(path), user_id, scrub(user_agent, 200), version[:40]),
            )
            result = {"id": cur.lastrowid, "new": True, "alert": True}
    conn.close()
    if result["new"] and result["id"] % 50 == 0:
        prune_old_errors()
    return result


def prune_old_errors(days: int = RETENTION_DAYS) -> int:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    with conn:
        n = conn.execute("DELETE FROM error_events WHERE last_seen < ?", (cutoff,)).rowcount
    conn.close()
    return n


def list_errors(status: str = "open", kind: str = "", limit: int = 200) -> List[Dict[str, Any]]:
    sql = """SELECT id, kind, message, detail, location, last_path, last_user_id, last_user_agent, app_version,
                    count, first_seen, last_seen, resolved, resolved_at FROM error_events"""
    where, args = [], []
    if status == "open":
        where.append("resolved = 0")
    elif status == "resolved":
        where.append("resolved = 1")
    if kind in ERROR_KINDS:
        where.append("kind = ?")
        args.append(kind)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY last_seen DESC LIMIT ?"
    args.append(limit)
    conn = get_db()
    rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
    conn.close()
    return rows


def resolve_error(error_id: int, resolved: bool = True) -> bool:
    conn = get_db()
    with conn:
        n = conn.execute(
            "UPDATE error_events SET resolved = ?, resolved_at = CASE WHEN ? = 1 THEN CURRENT_TIMESTAMP ELSE NULL END WHERE id = ?",
            (1 if resolved else 0, 1 if resolved else 0, error_id),
        ).rowcount
    conn.close()
    return n > 0


def error_summary() -> Dict[str, Any]:
    day_ago = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    open_by_kind = {k: 0 for k in ERROR_KINDS}
    for r in conn.execute("SELECT kind, COUNT(*) FROM error_events WHERE resolved = 0 GROUP BY kind").fetchall():
        open_by_kind[r[0]] = r[1]
    last_24h = conn.execute("SELECT COUNT(*) FROM error_events WHERE last_seen >= ?", (day_ago,)).fetchone()[0]
    conn.close()
    return {"open": sum(open_by_kind.values()), "open_by_kind": open_by_kind, "active_last_24h": last_24h}


# ---------------- Bildirim ----------------
_alert_lock = threading.Lock()
_alert_day = {"day": "", "count": 0}


def _alert_allowed() -> bool:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with _alert_lock:
        if _alert_day["day"] != today:
            _alert_day.update(day=today, count=0)
        if _alert_day["count"] >= ALERT_DAILY_LIMIT:
            return False
        _alert_day["count"] += 1
        return True


def send_error_alert(event: Dict[str, Any], kind: str, message: str, location: str, sender) -> bool:
    """`sender(to, subject, text, html)` ile yöneticiye kısa bir bildirim gönderir (arka planda)."""
    if not event.get("alert") or not _alert_allowed():
        return False
    labels = {"server": "Sunucu", "web": "Tarayıcı", "mobile": "Mobil"}
    subject = f"[PrepKampüs hata] {labels.get(kind, kind)}: {message[:80]}"
    text = (f"Yeni bir hata kaydedildi (#{event.get('id')}).\n\nTür: {labels.get(kind, kind)}\nMesaj: {message}\n"
            f"Yer: {location or '-'}\nSürüm: {app_version()}\n\nAyrıntılar: Yönetim paneli → Hatalar sekmesi.")
    threading.Thread(target=sender, args=(subject, text), daemon=True).start()
    return True


def database_ok() -> bool:
    try:
        conn = get_db()
        conn.execute("SELECT 1").fetchone()
        conn.close()
        return True
    except Exception:
        return False
