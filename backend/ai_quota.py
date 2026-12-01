"""
Yapay zeka değerlendirmeleri için öğrenci başına günlük kullanım sınırı (writing, speaking).

Neden: Değerlendirme uçları dışarıdaki bir dil modeline (EVREN) bağlandığında her istek para tutar.
Dakikalık hız sınırı tek başına yetmez; bir hesap gün boyunca yavaş yavaş binlerce istek atabilir.
Sayaç veritabanında tutulur, sunucu yeniden başlasa da sıfırlanmaz. Gün Türkiye saatine göre döner.
Sınırlar ortam değişkeniyle değiştirilebilir: WRITING_DAILY_LIMIT, SPEAKING_DAILY_LIMIT.
"""
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from database import get_db

TURKEY_TZ = timezone(timedelta(hours=3))  # Türkiye yaz saati uygulamıyor
RETENTION_DAYS = 30

_DEFAULT_LIMITS = {"writing": 20, "speaking": 30}
QUOTA_LABELS = {"writing": "writing değerlendirmesi", "speaking": "speaking değerlendirmesi"}


def daily_limit(kind: str) -> int:
    raw = os.getenv(f"{kind.upper()}_DAILY_LIMIT", "").strip()
    try:
        value = int(raw)
        if value > 0:
            return value
    except ValueError:
        pass
    return _DEFAULT_LIMITS[kind]


def today(now: Optional[datetime] = None) -> str:
    return (now or datetime.now(timezone.utc)).astimezone(TURKEY_TZ).strftime("%Y-%m-%d")


_CREATE_SQL = """
CREATE TABLE IF NOT EXISTS ai_usage (
    user_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    day TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, kind, day)
)
"""


def init_quota_tables() -> None:
    conn = get_db()
    with conn:
        conn.execute(_CREATE_SQL)
        cutoff = (datetime.now(TURKEY_TZ) - timedelta(days=RETENTION_DAYS)).strftime("%Y-%m-%d")
        conn.execute("DELETE FROM ai_usage WHERE day < ?", (cutoff,))
    conn.close()


def _status(kind: str, used: int) -> Dict[str, Any]:
    limit = daily_limit(kind)
    return {"kind": kind, "used": used, "limit": limit, "remaining": max(0, limit - used)}


def get_usage(user_id: int, kind: str) -> Dict[str, Any]:
    conn = get_db()
    conn.execute(_CREATE_SQL)  # tablo yoksa (yeni/başka veritabanı) sorgu çökmesin
    row = conn.execute(
        "SELECT count FROM ai_usage WHERE user_id = ? AND kind = ? AND day = ?", (user_id, kind, today())
    ).fetchone()
    conn.close()
    return _status(kind, int(row[0]) if row else 0)


def consume(user_id: int, kind: str) -> Dict[str, Any]:
    """Bir hak harcar. Sınır dolmuşsa harcamaz; dönen sözlükte allowed=False olur.

    Okuma ve yazma tek işlemde yapılır (BEGIN IMMEDIATE), aynı anda gelen iki istek sınırı aşamaz.
    """
    if kind not in _DEFAULT_LIMITS:
        raise ValueError(kind)
    limit = daily_limit(kind)
    day = today()
    conn = get_db()
    conn.execute(_CREATE_SQL)
    conn.commit()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT count FROM ai_usage WHERE user_id = ? AND kind = ? AND day = ?", (user_id, kind, day)
        ).fetchone()
        used = int(row[0]) if row else 0
        if used >= limit:
            conn.rollback()
            return {**_status(kind, used), "allowed": False}
        conn.execute(
            """
            INSERT INTO ai_usage (user_id, kind, day, count) VALUES (?, ?, ?, 1)
            ON CONFLICT(user_id, kind, day) DO UPDATE SET count = count + 1
            """,
            (user_id, kind, day),
        )
        conn.commit()
        return {**_status(kind, used + 1), "allowed": True}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def limit_message(kind: str, limit: int) -> str:
    return (
        f"Bugünkü {QUOTA_LABELS[kind]} hakkın doldu (günde {limit}). "
        "Hakların gece yarısı (Türkiye saati) yenilenir."
    )
