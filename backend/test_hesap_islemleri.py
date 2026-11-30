"""
Öğrencinin kendi hesabı:
- E-posta doğrulama: tek kullanımlık, süreli bağlantı; bağlantı adresi isteğin Host başlığından KURULMAZ;
  süresi dolan/uydurma/başka adrese ait belirteç kabul edilmez.
- Hesabı silme: şifre + açık onay ister; hesap ve tüm çalışma verileri silinir, işlem kayda geçer.
- Ticari ileti listesi yalnızca e-postası doğrulanmış öğrencileri içerir.
"""
import os
import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

TEST_DB_PATH = BASE_DIR / "backend" / "test_hesap_islemleri.db"
os.environ.setdefault("PREPMASTER_DB_PATH", str(TEST_DB_PATH))
os.environ.setdefault("SECRET_KEY", "hesap_islemleri_suite_secret_key_2026")

from fastapi.testclient import TestClient  # noqa: E402

import backend.app as app_module  # noqa: E402
import backend.database as db  # noqa: E402
import backend.security as sec  # noqa: E402
import account  # noqa: E402  (app.py ile aynı modül nesnesi)


class HesapTestleri(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        app_module.init_admin_tables()
        cls.client = TestClient(app_module.app)
        cls.suffix = str(os.getpid())
        cls.sent = []
        cls._saved = (app_module.email_configured, app_module.send_verification_email, app_module.send_account_deleted_email)
        app_module.email_configured = lambda: True
        app_module.send_verification_email = lambda to, name, link, hours, welcome=False: cls.sent.append(("verify", to, link, welcome)) or True
        app_module.send_account_deleted_email = lambda to, name: cls.sent.append(("deleted", to)) or True

    @classmethod
    def tearDownClass(cls):
        app_module.email_configured, app_module.send_verification_email, app_module.send_account_deleted_email = cls._saved
        if Path(db.DB_PATH) == TEST_DB_PATH:
            for p in BASE_DIR.joinpath("backend").glob("test_hesap_islemleri.db*"):
                try:
                    p.unlink()
                except Exception:
                    pass

    def setUp(self):
        sec.rate_limiter.reset()
        self.sent.clear()

    def register(self, name, marketing=False):
        name = f"hs_{name}_{self.suffix}"
        res = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "privacy_notice_ack": True, "marketing_consent": marketing,
            "email": f"{name}@example.com", "username": name, "password": "Parola123!",
            "full_name": "Hesap Test", "university_id": "itu",
        })
        self.assertEqual(res.status_code, 200, res.text)
        d = res.json()
        return d, {"Authorization": f"Bearer {d['token']}"}

    def token_from_last_mail(self):
        link = [m for m in self.sent if m[0] == "verify"][-1][2]
        return link, parse_qs(urlparse(link).query)["token"][0]

    # ---------------- e-posta doğrulama ----------------
    def test_register_sends_one_welcome_verification_mail(self):
        d, _ = self.register("kayit")
        self.assertFalse(d["user"]["email_verified"])
        self.assertTrue(d["user"]["verification_email_sent"])
        mails = [m for m in self.sent if m[0] == "verify"]
        self.assertEqual(len(mails), 1)
        self.assertTrue(mails[0][3], "kayıt e-postası hoş geldin ile birleşik olmalı")

    def test_link_verifies_once(self):
        d, h = self.register("dogrula")
        _, token = self.token_from_last_mail()
        r = self.client.get(f"/api/auth/verify-email?token={token}", follow_redirects=False)
        self.assertEqual((r.status_code, r.headers["location"]), (302, "/?eposta=dogrulandi"))
        self.assertTrue(self.client.get("/api/auth/me", headers=h).json()["email_verified"])
        again = self.client.get(f"/api/auth/verify-email?token={token}", follow_redirects=False)
        self.assertEqual(again.headers["location"], "/?eposta=dogrulandi")
        self.assertTrue(self.client.post("/api/auth/verify-email/resend", headers=h).json()["already_verified"])

    def test_invalid_and_expired_tokens(self):
        r = self.client.get("/api/auth/verify-email?token=uydurma", follow_redirects=False)
        self.assertEqual(r.headers["location"], "/?eposta=gecersiz")
        d, _ = self.register("sure")
        _, token = self.token_from_last_mail()
        conn = db.get_db()
        conn.execute("UPDATE email_verifications SET expires_at = '2000-01-01 00:00:00' WHERE user_id = ?", (d["user"]["id"],))
        conn.commit()
        conn.close()
        r = self.client.get(f"/api/auth/verify-email?token={token}", follow_redirects=False)
        self.assertEqual(r.headers["location"], "/?eposta=suresi-doldu")
        self.assertFalse(db.get_profile(d["user"]["id"])["email_verified"])

    def test_resend_replaces_old_token(self):
        d, h = self.register("tekrar")
        _, old = self.token_from_last_mail()
        r = self.client.post("/api/auth/verify-email/resend", headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["sent"])
        _, new = self.token_from_last_mail()
        self.assertNotEqual(old, new)
        self.assertEqual(self.client.get(f"/api/auth/verify-email?token={old}", follow_redirects=False).headers["location"], "/?eposta=gecersiz")
        self.assertEqual(self.client.get(f"/api/auth/verify-email?token={new}", follow_redirects=False).headers["location"], "/?eposta=dogrulandi")
        self.assertEqual(self.client.post("/api/auth/verify-email/resend").status_code, 401)

    def test_link_ignores_spoofed_host_header(self):
        _, h = self.register("hostu")
        self.client.post("/api/auth/verify-email/resend", headers={**h, "host": "kotu-site.example"})
        link, _ = self.token_from_last_mail()
        self.assertTrue(link.startswith("https://prepkampus.com/api/auth/verify-email?token="), link)

    def test_token_is_stored_only_as_hash(self):
        d, _ = self.register("ozet")
        _, token = self.token_from_last_mail()
        conn = db.get_db()
        stored = [r[0] for r in conn.execute("SELECT token_hash FROM email_verifications WHERE user_id = ?", (d["user"]["id"],))]
        conn.close()
        self.assertNotIn(token, stored)
        self.assertEqual(len(stored[0]), 64)

    def test_marketing_list_only_has_verified_emails(self):
        d, _ = self.register("pazarlama", marketing=True)
        uid = d["user"]["id"]
        ids = lambda verified_only=True: {r["id"] for r in app_module.admin_marketing_consents(verified_only)}  # noqa: E731
        self.assertNotIn(uid, ids())
        self.assertIn(uid, ids(False))
        _, token = self.token_from_last_mail()
        self.client.get(f"/api/auth/verify-email?token={token}", follow_redirects=False)
        self.assertIn(uid, ids())

    # ---------------- hesabı silme ----------------
    def test_delete_requires_login_password_and_confirm(self):
        d, h = self.register("silme_red")
        self.assertEqual(self.client.post("/api/account/delete", json={"password": "Parola123!", "confirm": True}).status_code, 401)
        self.assertEqual(self.client.post("/api/account/delete", json={"password": "Parola123!", "confirm": False}, headers=h).status_code, 400)
        r = self.client.post("/api/account/delete", json={"password": "yanlis", "confirm": True}, headers=h)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.get("/api/auth/me", headers=h).status_code, 200, "yanlış şifrede hesap kalmalı")

    def test_delete_removes_account_and_data(self):
        d, h = self.register("silme")
        uid = d["user"]["id"]
        db.bump_daily_activity(uid, answered=4, correct=3)
        db.record_lesson_result(uid, "a1-01", "A1", 10, 13, 10)
        r = self.client.post("/api/account/delete", json={"password": "Parola123!", "confirm": True}, headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json(), {"deleted": True})
        self.assertEqual(self.client.get("/api/auth/me", headers=h).status_code, 401)
        login = self.client.post("/api/auth/login", json={"identifier": d["user"]["email"], "password": "Parola123!"})
        self.assertEqual(login.status_code, 401)
        conn = db.get_db()
        for table, col in (("users", "id"), ("daily_activity", "user_id"), ("lesson_progress", "user_id")):
            self.assertEqual(conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {col} = ?", (uid,)).fetchone()[0], 0, table)
        log = conn.execute("SELECT action, target FROM admin_audit_log WHERE action = 'self_delete' AND target = ?", (str(uid),)).fetchall()
        conn.close()
        self.assertEqual(len(log), 1)
        self.assertIn(("deleted", d["user"]["email"]), self.sent)


if __name__ == "__main__":
    unittest.main()
