"""
Öğrencinin kendi hesabıyla ilgili işlemler:
- E-posta doğrulama: kayıtta tek kullanımlık, süreli bir bağlantı gönderilir; veritabanında yalnızca
  belirtecin SHA-256 özeti tutulur (veritabanı sızsa bile bağlantı yeniden üretilemez).
- Hesabı silme: öğrenci şifresini girerek hesabını ve tüm çalışma verilerini kendisi siler
  (yönetici panelindeki tam silme ile aynı kapsam; sipariş ve onay kayıtları yasal süre için saklanır).
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

try:
    from database import get_db
    from security import verify_password
    from admin_db import admin_delete_user_everywhere
except ImportError:  # paket olarak içe aktarıldığında
    from backend.database import get_db
    from backend.security import verify_password
    from backend.admin_db import admin_delete_user_everywhere

EMAIL_VERIFY_HOURS = 48


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_email_verification(user_id: int) -> Optional[Dict[str, str]]:
    """Yeni bir doğrulama bağlantısı belirteci üretir; öncekiler geçersiz olur.
    Kullanıcı yoksa veya e-postası zaten doğrulanmışsa None döner."""
    conn = get_db()
    row = conn.execute("SELECT email, email_verified_at FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row or not row["email"] or row["email_verified_at"]:
        conn.close()
        return None
    token = secrets.token_urlsafe(32)
    expires = (_now() + timedelta(hours=EMAIL_VERIFY_HOURS)).strftime("%Y-%m-%d %H:%M:%S")
    with conn:
        conn.execute(
            "UPDATE email_verifications SET used_at = 'replaced' WHERE user_id = ? AND used_at IS NULL", (user_id,)
        )
        conn.execute(
            "INSERT INTO email_verifications (user_id, email, token_hash, expires_at) VALUES (?, ?, ?, ?)",
            (user_id, row["email"], _hash(token), expires),
        )
    conn.close()
    return {"token": token, "email": row["email"]}


def confirm_email_verification(token: str) -> Dict[str, Any]:
    """Bağlantıdaki belirteci doğrular. status: ok | expired | invalid | already"""
    if not token or len(token) > 200:
        return {"status": "invalid"}
    conn = get_db()
    row = conn.execute(
        "SELECT id, user_id, email, expires_at, used_at FROM email_verifications WHERE token_hash = ?",
        (_hash(token),),
    ).fetchone()
    if not row:
        conn.close()
        return {"status": "invalid"}
    user = conn.execute("SELECT email, email_verified_at FROM users WHERE id = ?", (row["user_id"],)).fetchone()
    # Belirteç başka bir adrese aitse (e-posta sonradan değiştiyse) kabul edilmez.
    if not user or (user["email"] or "").lower() != (row["email"] or "").lower():
        conn.close()
        return {"status": "invalid"}
    if user["email_verified_at"]:
        conn.close()
        return {"status": "already", "user_id": row["user_id"]}
    if row["used_at"]:
        conn.close()
        return {"status": "invalid"}
    if row["expires_at"] < _now().strftime("%Y-%m-%d %H:%M:%S"):
        conn.close()
        return {"status": "expired", "user_id": row["user_id"]}
    with conn:
        conn.execute("UPDATE users SET email_verified_at = CURRENT_TIMESTAMP WHERE id = ?", (row["user_id"],))
        conn.execute("UPDATE email_verifications SET used_at = CURRENT_TIMESTAMP WHERE id = ?", (row["id"],))
    conn.close()
    return {"status": "ok", "user_id": row["user_id"]}


def delete_own_account(user_id: int, password: str) -> Dict[str, Any]:
    """Şifre doğruysa hesabı ve kişisel çalışma verilerini siler."""
    conn = get_db()
    row = conn.execute("SELECT password_hash, email, full_name FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if not row:
        return {"success": False, "code": 404, "detail": "Hesap bulunamadı."}
    if not row["password_hash"] or not verify_password(password or "", row["password_hash"]):
        return {"success": False, "code": 403, "detail": "Şifre hatalı. Hesabınız silinmedi."}
    res = admin_delete_user_everywhere(user_id)
    if not res.get("success"):
        return {"success": False, "code": 400, "detail": res.get("detail", "Hesap silinemedi.")}
    return {"success": True, "email": row["email"], "full_name": row["full_name"]}


def user_exists(user_id: int) -> bool:
    """Oturum belirtecinin sahibi hala var mı (silinen hesabın belirteci reddedilsin)."""
    conn = get_db()
    row = conn.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return row is not None
