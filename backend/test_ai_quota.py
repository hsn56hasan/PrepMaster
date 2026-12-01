"""
Yapay zeka değerlendirmeleri: giriş zorunlu ve öğrenci başına günlük sınır (01.12.2026).
Neden: EVREN gibi ücretli bir dil modeli bağlandığında her değerlendirme para tutacak; girişsiz
ya da sınırsız uç, tek bir kişinin faturayı şişirmesine açıktı.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

TEST_DB_PATH = BASE_DIR / "backend" / "test_ai_quota.db"
os.environ.setdefault("PREPMASTER_DB_PATH", str(TEST_DB_PATH))
os.environ.setdefault("SECRET_KEY", "ai_quota_suite_secret_key_2026_abcdef")

from fastapi.testclient import TestClient  # noqa: E402

import ai_quota  # noqa: E402
import backend.app as app_module  # noqa: E402
import backend.database as db  # noqa: E402
import backend.security as sec  # noqa: E402
from backend.admin_db import admin_delete_user_everywhere  # noqa: E402

ESSAY = (
    "In my opinion, universities should invest in renewable energy because it is crucial.\n"
    "Firstly, solar panels demonstrate a significant reduction in costs for every campus.\n"
    "In conclusion, this perspective is sustainable and evident for the future of education."
)
SHORT_ESSAY = "This is a short text."
SPEECH = "I believe that studying abroad is a valuable experience because students learn new languages."


class AiQuotaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        ai_quota.init_quota_tables()
        cls.client = TestClient(app_module.app)
        cls.speaking_task = app_module.speaking_data[0]["id"]
        cls.users = []
        for i in range(2):
            sec.rate_limiter.reset()
            name = f"kota{i}_{os.getpid()}"
            res = cls.client.post("/api/auth/register", json={
                "terms_accepted": True, "email": f"{name}@example.com", "username": name,
                "password": "Parola123!", "full_name": "Kota Deneme", "university_id": "itu",
            })
            assert res.status_code == 200, res.text
            cls.users.append({"id": res.json()["user"]["id"],
                              "h": {"Authorization": f"Bearer {res.json()['token']}"}})

    @classmethod
    def tearDownClass(cls):
        if Path(db.DB_PATH) == TEST_DB_PATH:
            for p in BASE_DIR.joinpath("backend").glob("test_ai_quota.db*"):
                try:
                    p.unlink()
                except Exception:
                    pass

    def setUp(self):
        sec.rate_limiter.reset()
        conn = db.get_db()
        with conn:
            conn.execute("DELETE FROM ai_usage")
        conn.close()

    def writing(self, user=0, essay=ESSAY):
        return self.client.post("/api/writing/evaluate", json={"essay": essay}, headers=self.users[user]["h"])

    def speaking(self, user=0, transcript=SPEECH):
        return self.client.post("/api/speaking/evaluate", headers=self.users[user]["h"],
                                json={"transcript": transcript, "task_id": self.speaking_task, "duration_seconds": 30})

    # ------------------------------------------------------------------ giriş
    def test_girissiz_istek_reddedilir(self):
        anon = TestClient(app_module.app)
        self.assertEqual(anon.post("/api/writing/evaluate", json={"essay": ESSAY}).status_code, 401)
        self.assertEqual(anon.post("/api/speaking/evaluate", json={"transcript": SPEECH}).status_code, 401)
        self.assertEqual(anon.get("/api/ai/quota").status_code, 401)
        pdf = anon.post("/api/writing/extract-pdf", files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")})
        self.assertEqual(pdf.status_code, 401)

    def test_gecersiz_oturum_reddedilir(self):
        res = self.client.post("/api/writing/evaluate", json={"essay": ESSAY},
                               headers={"Authorization": "Bearer sahte.belirtec"})
        self.assertEqual(res.status_code, 401)

    # ------------------------------------------------------------------ günlük sınır
    def test_writing_gunluk_siniri(self):
        with mock.patch.dict(os.environ, {"WRITING_DAILY_LIMIT": "3"}):
            for i in range(3):
                r = self.writing()
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(r.json()["daily_quota"], {"kind": "writing", "used": i + 1, "limit": 3, "remaining": 2 - i})
            blocked = self.writing()
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("hakkın doldu", blocked.json()["detail"])
        self.assertIn("günde 3", blocked.json()["detail"])

    def test_kisa_metin_hak_harcamaz(self):
        with mock.patch.dict(os.environ, {"WRITING_DAILY_LIMIT": "1"}):
            self.assertEqual(self.writing().status_code, 200)
            # Hak doldu ama çok kısa metin modele gitmediği için yine geri bildirim alır.
            r = self.writing(essay=SHORT_ESSAY)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["overall_score"], 25)
        self.assertEqual(r.json()["daily_quota"]["used"], 1)

    def test_speaking_gunluk_siniri_writingden_ayri(self):
        with mock.patch.dict(os.environ, {"SPEAKING_DAILY_LIMIT": "2", "WRITING_DAILY_LIMIT": "1"}):
            self.assertEqual(self.writing().status_code, 200)
            self.assertEqual(self.writing().status_code, 429)
            self.assertEqual(self.speaking().status_code, 200)
            r = self.speaking()
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["daily_quota"]["remaining"], 0)
            self.assertEqual(self.speaking().status_code, 429)
            # Birkaç kelimelik kayıt hak harcamaz.
            self.assertEqual(self.speaking(transcript="Hello there").status_code, 200)

    def test_sinir_ogrenci_basina(self):
        with mock.patch.dict(os.environ, {"WRITING_DAILY_LIMIT": "1"}):
            self.assertEqual(self.writing(0).status_code, 200)
            self.assertEqual(self.writing(0).status_code, 429)
            self.assertEqual(self.writing(1).status_code, 200)

    def test_haklar_ertesi_gun_yenilenir(self):
        with mock.patch.dict(os.environ, {"WRITING_DAILY_LIMIT": "1"}):
            with mock.patch.object(ai_quota, "today", return_value="2026-12-01"):
                self.assertEqual(self.writing().status_code, 200)
                self.assertEqual(self.writing().status_code, 429)
            with mock.patch.object(ai_quota, "today", return_value="2026-12-02"):
                self.assertEqual(self.writing().status_code, 200)

    def test_gun_turkiye_saatine_gore_doner(self):
        from datetime import datetime, timezone
        # 21:30 UTC = Türkiye'de ertesi gün 00:30
        self.assertEqual(ai_quota.today(datetime(2026, 12, 1, 21, 30, tzinfo=timezone.utc)), "2026-12-02")
        self.assertEqual(ai_quota.today(datetime(2026, 12, 1, 20, 59, tzinfo=timezone.utc)), "2026-12-01")

    def test_hatali_ortam_degiskeni_varsayilana_doner(self):
        with mock.patch.dict(os.environ, {"WRITING_DAILY_LIMIT": "sınırsız"}):
            self.assertEqual(ai_quota.daily_limit("writing"), 20)
        with mock.patch.dict(os.environ, {"SPEAKING_DAILY_LIMIT": "0"}):
            self.assertEqual(ai_quota.daily_limit("speaking"), 30)

    def test_kota_ucu(self):
        self.writing()
        r = self.client.get("/api/ai/quota", headers=self.users[0]["h"])
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["writing"]["used"], 1)
        self.assertEqual(r.json()["speaking"]["used"], 0)

    def test_hesap_silinince_kullanim_kaydi_silinir(self):
        sec.rate_limiter.reset()
        name = f"kotasil_{os.getpid()}"
        res = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "email": f"{name}@example.com", "username": name,
            "password": "Parola123!", "full_name": "Kota Sil", "university_id": "itu",
        })
        uid = res.json()["user"]["id"]
        h = {"Authorization": f"Bearer {res.json()['token']}"}
        self.assertEqual(self.client.post("/api/writing/evaluate", json={"essay": ESSAY}, headers=h).status_code, 200)
        self.assertTrue(admin_delete_user_everywhere(uid)["success"])
        conn = db.get_db()
        left = conn.execute("SELECT COUNT(*) FROM ai_usage WHERE user_id = ?", (uid,)).fetchone()[0]
        conn.close()
        self.assertEqual(left, 0)


if __name__ == "__main__":
    unittest.main()
