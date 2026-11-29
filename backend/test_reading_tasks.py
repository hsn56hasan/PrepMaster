"""BUEPT okuma görevleri: kısa cevap ve eşleştirme.

Bu tipler data/reading_tasks.json içinde AYRI durur; data/questions.json'a konmazlar.
Gerekçe: o dosyayı okuyan deneme paketi, yönetici paneli ve güncellenemeyen mobil 2.3.1
her kaydın `options` taşıdığını varsayıyor. Bu dosya hem veri bütünlüğünü hem de
puanlama ve uç davranışını kendi başına doğrular; mevcut testlerin hiçbiri gevşetilmedi.

Resmî kaynak (yadyok.bogazici.edu.tr): BUEPT okuma bölümünde sorular "kısa cevap,
çoktan seçmeli ve eşleştirme" biçiminde olabiliyor; her soru 2 puan ve çok boşluklu
sorularda tam puan için hepsinin doğru olması gerekiyor.
"""

import json
import os
import re
import sys
import unittest
import uuid
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

TEST_DB_PATH = BASE_DIR / "backend" / "test_reading_tasks.db"
os.environ.setdefault("PREPMASTER_DB_PATH", str(TEST_DB_PATH))
os.environ.setdefault("SECRET_KEY", "reading_tasks_suite_secret_key_2026")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app import app, check_answer, _public_reading_task  # noqa: E402
import backend.database as db  # noqa: E402
import backend.security as sec  # noqa: E402

GOREVLER = json.loads((BASE_DIR / "data" / "reading_tasks.json").read_text(encoding="utf-8"))
SORU_BANKASI_IDLER = {q["id"] for q in
                      json.loads((BASE_DIR / "data" / "questions.json").read_text(encoding="utf-8"))}
KIMLIK_DESENI = re.compile(r"^[a-zA-Z0-9_-]+$")


class TestVeriButunlugu(unittest.TestCase):
    def test_gorevler_var(self):
        self.assertGreaterEqual(len(GOREVLER), 2, "En az bir kısa cevap ve bir eşleştirme görevi olmalı")
        tipler = {t["task_type"] for t in GOREVLER}
        self.assertEqual(tipler, {"short_answer", "matching"})

    def test_zorunlu_alanlar(self):
        for t in GOREVLER:
            for alan in ("id", "university_id", "level", "category", "task_type", "title",
                         "instruction", "passage", "questions"):
                self.assertIn(alan, t, f"{t.get('id')} içinde {alan} yok")
            self.assertTrue(t["questions"], f"{t['id']} alt sorusuz")

    def test_hicbir_yerde_options_yok(self):
        """options bulunursa istemcideki 'desteklenmiyor' koruması yanlış dalda çalışır."""
        for t in GOREVLER:
            self.assertNotIn("options", t)
            for sq in t["questions"]:
                self.assertNotIn("options", sq, f"{sq['id']} options taşıyor")

    def test_alt_soru_kimlikleri_tekil_ve_desene_uyuyor(self):
        gorulen = set()
        for t in GOREVLER:
            for sq in t["questions"]:
                sid = sq["id"]
                self.assertTrue(KIMLIK_DESENI.match(sid),
                                f"{sid} istek modelinin ^[a-zA-Z0-9_-]+$ desenine uymuyor")
                self.assertTrue(sid.startswith(t["id"] + "__"),
                                f"{sid} görev kimliğiyle başlamıyor")
                self.assertNotIn(sid, gorulen, f"{sid} tekrar ediyor")
                gorulen.add(sid)

    def test_soru_bankasiyla_kimlik_cakismasi_yok(self):
        """_all_question_map dict.update yapıyor: çakışan kimlik sessizce ezilir."""
        for t in GOREVLER:
            self.assertNotIn(t["id"], SORU_BANKASI_IDLER)
            for sq in t["questions"]:
                self.assertNotIn(sq["id"], SORU_BANKASI_IDLER, f"{sq['id']} soru bankasıyla çakışıyor")

    def test_kisa_cevap_semasi(self):
        for t in [x for x in GOREVLER if x["task_type"] == "short_answer"]:
            for sq in t["questions"]:
                self.assertEqual(sq["question_type"], "short_answer")
                kabul = sq.get("accepted_answers")
                self.assertTrue(kabul, f"{sq['id']} accepted_answers boş")
                self.assertEqual(sq["correct_answer"], kabul[0]["text"],
                                 f"{sq['id']} gösterim kopyası accepted_answers[0] ile aynı olmalı")
                self.assertGreaterEqual(int(sq.get("max_words", 0)), 1,
                                        f"{sq['id']} max_words yok")

    def test_eslestirme_semasi(self):
        for t in [x for x in GOREVLER if x["task_type"] == "matching"]:
            anahtarlar = [c["key"] for c in t["choices"]]
            self.assertEqual(len(anahtarlar), len(set(anahtarlar)), f"{t['id']} seçenek anahtarı tekrar ediyor")
            dogrular = []
            for sq in t["questions"]:
                self.assertEqual(sq["question_type"], "matching")
                self.assertIn(sq["correct_answer"], anahtarlar,
                              f"{sq['id']} doğru cevabı seçenekler arasında değil")
                dogrular.append(sq["correct_answer"])
            if t.get("allow_reuse") is False:
                self.assertEqual(len(dogrular), len(set(dogrular)),
                                 f"{t['id']} allow_reuse kapalı ama aynı seçenek iki kez doğru")


class TestCheckAnswerTipleri(unittest.TestCase):
    KISA = {
        "question_type": "short_answer",
        "ignore_articles": True,
        "accepted_answers": [{"text": "overfishing", "variants": ["over-fishing", "over fishing"]}],
        "correct_answer": "overfishing",
    }

    def test_kisa_cevap_birebir(self):
        self.assertTrue(check_answer(self.KISA, "overfishing"))

    def test_kisa_cevap_buyuk_harf_ve_bosluk(self):
        self.assertTrue(check_answer(self.KISA, "  OverFishing  "))

    def test_kisa_cevap_ic_bosluk_ve_tire(self):
        self.assertTrue(check_answer(self.KISA, "over-fishing"))
        self.assertTrue(check_answer(self.KISA, "over  fishing"))

    def test_kisa_cevap_artikel_yok_sayilir(self):
        self.assertTrue(check_answer(self.KISA, "the overfishing"))

    def test_kisa_cevap_noktalama(self):
        self.assertTrue(check_answer(self.KISA, "overfishing."))

    def test_kisa_cevap_yanlis(self):
        self.assertFalse(check_answer(self.KISA, "pollution"))
        self.assertFalse(check_answer(self.KISA, ""))
        self.assertFalse(check_answer(self.KISA, "   "))

    def test_kisa_cevapta_ALT_DIZE_kabul_EDILMEZ(self):
        """Yoksa bütün adayları içeren uzun bir cevap her soruyu kazanır."""
        self.assertFalse(check_answer(self.KISA, "the answer is overfishing because of trawlers"))
        self.assertFalse(check_answer(self.KISA, "overfishing or pollution or warming"))

    def test_kisa_cevap_varyant(self):
        soru = {"question_type": "short_answer",
                "accepted_answers": [{"text": "crab and shrimp", "variants": ["shrimp and crab"]}],
                "correct_answer": "crab and shrimp"}
        self.assertTrue(check_answer(soru, "shrimp and crab"))
        self.assertFalse(check_answer(soru, "crab"))

    def test_eslestirme(self):
        soru = {"question_type": "matching", "correct_answer": "iii"}
        self.assertTrue(check_answer(soru, "iii"))
        self.assertTrue(check_answer(soru, "III"))
        self.assertFalse(check_answer(soru, "ii"))

    def test_coktan_secmeli_davranisi_DEGISMEDI(self):
        soru = {"correct_answer": "B"}
        self.assertTrue(check_answer(soru, "b"))
        self.assertTrue(check_answer(soru, " B "))
        self.assertFalse(check_answer(soru, "C"))
        self.assertFalse(check_answer(soru, None))
        self.assertFalse(check_answer({}, "A"))


class TestAyiklama(unittest.TestCase):
    def test_public_gorev_cevap_anahtari_tasimaz(self):
        t = _public_reading_task(GOREVLER[0])
        for sq in t["questions"]:
            for alan in ("correct_answer", "accepted_answers", "explanation_tr", "explanation_en"):
                self.assertNotIn(alan, sq, f"{sq['id']} içinde {alan} sızıyor")

    def test_public_gorev_ekrandakileri_korur(self):
        for ham in GOREVLER:
            t = _public_reading_task(ham)
            self.assertIn("passage", t)
            self.assertIn("instruction", t)
            if ham["task_type"] == "matching":
                self.assertIn("choices", t)
            self.assertEqual(len(t["questions"]), len(ham["questions"]))
            for sq in t["questions"]:
                self.assertIn("question", sq)

    def test_public_gorev_kaynagi_bozmaz(self):
        """Yerinde silme yapılsaydı sunucu kendi puanlamasını kaybederdi."""
        _public_reading_task(GOREVLER[0])
        self.assertIn("correct_answer", GOREVLER[0]["questions"][0])


class TestUclar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.client = TestClient(app)

    def setUp(self):
        sec.rate_limiter.reset()

    def _kayit(self, ad, erisim_ver=None):
        ad = f"{ad}_{uuid.uuid4().hex[:8]}"
        res = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "email": f"{ad}@example.com", "username": ad,
            "password": "Parola123!", "full_name": "Test Ogrenci", "university_id": "general",
        })
        self.assertEqual(res.status_code, 200, res.text)
        uid = res.json()["user"]["id"]
        if erisim_ver:
            db.unlock_university_membership(uid, erisim_ver)
        return {"Authorization": f"Bearer {res.json()['token']}"}

    def test_liste_kilitli_universiteyi_gizler(self):
        auth = self._kayit("rt_kilitli")
        d = self.client.get("/api/reading-tasks", headers=auth).json()
        self.assertEqual(d, [], "boun kilitliyken görev listelenmemeli")

    def test_liste_erisimi_olana_acik_ve_anahtarsiz(self):
        auth = self._kayit("rt_acik", erisim_ver="boun")
        d = self.client.get("/api/reading-tasks", headers=auth).json()
        self.assertEqual(len(d), len(GOREVLER))
        for t in d:
            self.assertIn("passage", t)
            for sq in t["questions"]:
                self.assertNotIn("correct_answer", sq)
                self.assertNotIn("accepted_answers", sq)

    def test_detay_ve_404(self):
        auth = self._kayit("rt_detay", erisim_ver="boun")
        r = self.client.get(f"/api/reading-tasks/{GOREVLER[0]['id']}", headers=auth)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn("correct_answer", r.json()["questions"][0])
        self.assertEqual(self.client.get("/api/reading-tasks/yok-boyle", headers=auth).status_code, 404)

    def test_cevap_giris_istiyor(self):
        sid = GOREVLER[0]["questions"][0]["id"]
        r = self.client.post("/api/reading-task/answer",
                             json={"question_id": sid, "chosen_answer": "x"})
        self.assertEqual(r.status_code, 401)

    def test_dogru_kisa_cevap(self):
        auth = self._kayit("rt_dogru", erisim_ver="boun")
        gorev = next(t for t in GOREVLER if t["task_type"] == "short_answer")
        sq = gorev["questions"][0]
        r = self.client.post("/api/reading-task/answer",
                             json={"question_id": sq["id"], "chosen_answer": sq["correct_answer"]},
                             headers=auth)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["is_correct"])
        self.assertEqual(self.client.get("/api/mistakes", headers=auth).json(), [])

    def test_yanlis_cevap_hata_kasasina_dusuyor(self):
        auth = self._kayit("rt_yanlis", erisim_ver="boun")
        gorev = next(t for t in GOREVLER if t["task_type"] == "short_answer")
        sq = gorev["questions"][0]
        r = self.client.post("/api/reading-task/answer",
                             json={"question_id": sq["id"], "chosen_answer": "zzz"}, headers=auth)
        self.assertFalse(r.json()["is_correct"])
        self.assertTrue(any(m["question_id"] == sq["id"]
                            for m in self.client.get("/api/mistakes", headers=auth).json()))

    def test_kelime_siniri_asiminda_422_sessiz_kirpma_yok(self):
        auth = self._kayit("rt_uzun", erisim_ver="boun")
        gorev = next(t for t in GOREVLER if t["task_type"] == "short_answer")
        sq = next(s for s in gorev["questions"] if s.get("max_words"))
        uzun = " ".join(["kelime"] * (int(sq["max_words"]) + 3))
        r = self.client.post("/api/reading-task/answer",
                             json={"question_id": sq["id"], "chosen_answer": uzun}, headers=auth)
        self.assertEqual(r.status_code, 422, r.text)

    def test_bilinmeyen_soru_404(self):
        auth = self._kayit("rt_yok", erisim_ver="boun")
        r = self.client.post("/api/reading-task/answer",
                             json={"question_id": "rt-yok-01", "chosen_answer": "x"}, headers=auth)
        self.assertEqual(r.status_code, 404)

    def test_eslestirmede_kismi_puan_dogal_olarak_olusuyor(self):
        """Her çift ayrı alt soru olduğu için 4'te 2 doğru = 2 doğru kayıt."""
        auth = self._kayit("rt_kismi", erisim_ver="boun")
        gorev = next(t for t in GOREVLER if t["task_type"] == "matching")
        sorular = gorev["questions"]
        yanlis_anahtar = next(c["key"] for c in gorev["choices"]
                              if c["key"] != sorular[0]["correct_answer"])
        sonuclar = []
        for i, sq in enumerate(sorular):
            cevap = sq["correct_answer"] if i < 2 else yanlis_anahtar
            r = self.client.post("/api/reading-task/answer",
                                 json={"question_id": sq["id"], "chosen_answer": cevap}, headers=auth)
            self.assertEqual(r.status_code, 200, r.text)
            sonuclar.append(r.json()["is_correct"])
        self.assertEqual(sonuclar[:2], [True, True])
        self.assertIn(False, sonuclar[2:], "Yanlış eşleştirmeler doğru sayılmamalı")

    def test_sinav_gonderimi_options_olmayan_soruda_cokmuyor(self):
        """Ön koşul: submit_exam'deki köşeli parantezli okumalar .get()'e çevrildi."""
        auth = self._kayit("rt_sinav", erisim_ver="boun")
        gorev = next(t for t in GOREVLER if t["task_type"] == "matching")
        sq = gorev["questions"][0]
        r = self.client.post("/api/exam/submit", json={
            "university_id": "boun", "level": "B2", "duration_seconds": 30,
            "answers": {sq["id"]: sq["correct_answer"]},
        }, headers=auth)
        self.assertEqual(r.status_code, 200, r.text)
        detay = r.json()["details"][0]
        self.assertNotIn("options", detay, "options olmayan soruda anahtar hiç konmamalı")
        self.assertTrue(detay["is_correct"])


if __name__ == "__main__":
    unittest.main()
