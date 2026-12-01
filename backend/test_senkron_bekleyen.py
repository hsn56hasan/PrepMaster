"""
Mobil 2.4.0: çevrimdışı ve anahtarı telefonda olmayan denemeler (01.12.2026).

Sunucu 2.4.0'dan itibaren mobile cevap anahtarı göndermiyor ve ücretli havuzlar
APK'da yok. Telefon böyle bir sınavı PUANLAMAZ; denemeyi `pending: true` ile giden
kutusuna yazar (`exam_attempts`), dinlemede ayrı bir kuyruk kullanır
(`listening_attempts`). Bu testler sunucunun o denemeleri KENDİ anahtarıyla
puanladığını, istemcinin gönderdiği skora güvenmediğini ve eski (2.3.x) davranışın
bozulmadığını kilitler.
"""

import json
import os
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

TEST_DB_PATH = BASE_DIR / "backend" / "test_senkron_bekleyen.db"
os.environ["PREPMASTER_DB_PATH"] = str(TEST_DB_PATH)
os.environ["SECRET_KEY"] = "senkron_bekleyen_suite_secret_key_2026_qwerty"

from fastapi.testclient import TestClient
from backend.app import app
import backend.app as app_module
import backend.database as db
import backend.security as sec

DATA = BASE_DIR / "data"
QUESTIONS = json.loads((DATA / "questions.json").read_text(encoding="utf-8"))
LISTENING = json.loads((DATA / "listening.json").read_text(encoding="utf-8"))

GENEL = [q for q in QUESTIONS if q.get("university_id") == "general" and q.get("options")][:3]
GENEL_PARCA = next(t for t in LISTENING if t.get("university_id") == "general" and len(t.get("questions", [])) >= 2)


def yanlis(q):
    return next(o["key"] for o in q["options"] if o["key"] != q["correct_answer"])


class TestSenkronBekleyenDeneme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for p in BASE_DIR.joinpath("backend").glob("test_senkron_bekleyen.db*"):
            p.unlink()
        db.init_db()
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        for p in BASE_DIR.joinpath("backend").glob("test_senkron_bekleyen.db*"):
            try:
                p.unlink()
            except Exception:
                pass

    def setUp(self):
        sec.rate_limiter.reset()
        app_module.DEMO_MODE = False

    def _kayit(self, ad):
        res = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "email": f"{ad}@example.com", "username": ad,
            "password": "Parola123!", "full_name": "Test Ogrenci", "university_id": "itu",
        })
        self.assertEqual(res.status_code, 200, res.text)
        d = res.json()
        return d["user"]["id"], {"Authorization": f"Bearer {d['token']}"}

    def _push(self, h, govde):
        res = self.client.post("/api/sync/push", json=govde, headers=h)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["synced"]

    # ------------------------------------------------------------ sınav
    def test_bekleyen_sinav_sunucuda_puanlanir_istemci_skoru_yok_sayilir(self):
        uid, h = self._kayit("bekleyen1")
        q1, q2, q3 = GENEL
        synced = self._push(h, {"exam_attempts": [{
            "pending": True,
            "university_id": "itu", "level": "B2", "duration_seconds": 90,
            # İstemci sahte bir skor gönderse bile kullanılmamalı.
            "score": 100, "correct_count": 3, "total_questions": 3,
            "answers": {q1["id"]: q1["correct_answer"], q2["id"]: yanlis(q2)},
            "question_ids": [q1["id"], q2["id"], q3["id"]],
            "created_at": "2026-12-01T10:00:00",
        }]})
        self.assertEqual(synced["exams_saved"], 1)

        gecmis = db.get_exam_history(uid)
        self.assertEqual(len(gecmis), 1)
        d = gecmis[0]
        self.assertEqual(d["total_questions"], 3, "boş bırakılan soru da paydada")
        self.assertEqual(d["correct_count"], 1)
        self.assertAlmostEqual(d["score"], 33.3, places=1)

        hatalar = {m["question_id"] for m in db.get_mistakes(uid)}
        self.assertIn(q2["id"], hatalar, "yanlış cevap Hata Kasası'na sunucuda yazılmalı")
        self.assertNotIn(q3["id"], hatalar, "boş bırakılan soru kasaya yazılmaz")
        self.assertNotIn(q1["id"], hatalar)

    def test_taninan_soru_yoksa_sahte_kayit_acilmaz(self):
        uid, h = self._kayit("bekleyen2")
        synced = self._push(h, {"exam_attempts": [{
            "pending": True, "university_id": "itu", "level": "B2",
            "answers": {"q-yok-1": "A"}, "question_ids": ["q-yok-1", "q-yok-2"],
        }]})
        self.assertEqual(synced["exams_saved"], 0)
        self.assertEqual(db.get_exam_history(uid), [])

    def test_bozuk_bekleyen_govde_500_vermez(self):
        _, h = self._kayit("bekleyen3")
        synced = self._push(h, {"exam_attempts": [
            {"pending": True, "answers": "metin", "question_ids": "metin"},
            {"pending": True, "answers": {GENEL[0]["id"]: None}, "question_ids": [GENEL[0]["id"]],
             "duration_seconds": "abc"},
        ]})
        self.assertEqual(synced["exams_saved"], 1, "ikincisi tanınan soru içeriyor, boş cevap yanlış sayılır")

    def test_eski_mobil_denemesi_eskisi_gibi_kaydedilir(self):
        # 2.3.x telefonlar pending göndermez ve skoru kendisi hesaplar.
        uid, h = self._kayit("eskimobil")
        self._push(h, {"exam_attempts": [{
            "university_id": "itu", "level": "B2", "score": 75, "total_questions": 4,
            "correct_count": 3, "duration_seconds": 60, "answers": {},
        }]})
        d = db.get_exam_history(uid)[0]
        self.assertEqual(d["score"], 75)
        self.assertEqual(d["correct_count"], 3)

    # ------------------------------------------------------------ dinleme
    def test_bekleyen_dinleme_sunucuda_puanlanir(self):
        uid, h = self._kayit("dinleme1")
        sorular = GENEL_PARCA["questions"]
        cevaplar = {sorular[0]["id"]: sorular[0]["correct_answer"], sorular[1]["id"]: yanlis(sorular[1])}
        synced = self._push(h, {"listening_attempts": [{
            "track_id": GENEL_PARCA["id"], "answers": cevaplar, "duration_seconds": 30,
        }]})
        self.assertEqual(synced["exams_saved"], 1)
        d = db.get_exam_history(uid)[0]
        self.assertEqual(d["total_questions"], len(sorular))
        self.assertEqual(d["correct_count"], 1)
        hatalar = {m["question_id"] for m in db.get_mistakes(uid)}
        self.assertIn(sorular[1]["id"], hatalar)

    def test_erisimi_olmayan_ucretli_parca_puanlanmaz(self):
        uid, h = self._kayit("dinleme2")
        kilitli = next(t for t in LISTENING
                       if t.get("university_id") not in (None, "general", "all") and t.get("questions")
                       and not db.check_university_access(uid, t["university_id"]))
        q = kilitli["questions"][0]
        synced = self._push(h, {"listening_attempts": [{
            "track_id": kilitli["id"], "answers": {q["id"]: q["correct_answer"]},
        }]})
        self.assertEqual(synced["exams_saved"], 0)
        self.assertEqual(db.get_exam_history(uid), [])

    def test_bilinmeyen_parca_ve_bos_cevap_atlanir(self):
        uid, h = self._kayit("dinleme3")
        synced = self._push(h, {"listening_attempts": [
            {"track_id": "lis_yok_99", "answers": {"x": "A"}},
            {"track_id": GENEL_PARCA["id"], "answers": {}},
            {"track_id": None, "answers": "metin"},
        ]})
        self.assertEqual(synced["exams_saved"], 0)
        self.assertEqual(db.get_exam_history(uid), [])


if __name__ == "__main__":
    unittest.main()
