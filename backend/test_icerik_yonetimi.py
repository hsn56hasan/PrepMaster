"""
Panelden içerik ekleme (soru ve BUEPT okuma görevi):
- Eklenen içerik VERİTABANINDA durur, data/*.json'a dokunulmaz (Railway'de dosya sistemi kalıcı değil).
- Eklenen soru öğrenciye giden listeye katılır ve sunucu puanlaması onu tanır.
- Doğrulamalar dosyadaki değişmezlerin aynısı: şık harfi tekrarı yok, doğru cevap şıklardan biri,
  okuma görevinde options alanı HİÇ yok, eşleştirmede aynı seçenek iki kez doğru olamaz,
  kısa cevapta gösterim kopyası accepted_answers[0] ile aynı.
- Gizleme yayından kaldırır (silmez), silme kalıcıdır.
- Yetkisiz erişim reddedilir.
"""
import json
import os
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

TEST_DB_PATH = BASE_DIR / "backend" / "test_icerik_yonetimi.db"
os.environ.setdefault("PREPMASTER_DB_PATH", str(TEST_DB_PATH))
os.environ.setdefault("SECRET_KEY", "icerik_suite_secret_key_2026_abcdef")

from fastapi.testclient import TestClient  # noqa: E402

import backend.app as app_module  # noqa: E402
import backend.database as db  # noqa: E402
import backend.security as sec  # noqa: E402

SORU = {
    "university_id": "boun",
    "level": "B2",
    "category": "Reading",
    "question": "The committee postponed the decision ____ further evidence became available.",
    "options": [
        {"key": "A", "text": "until"},
        {"key": "B", "text": "despite"},
        {"key": "C", "text": "whereas"},
        {"key": "D", "text": "unless"},
    ],
    "correct_answer": "A",
    "explanation_tr": "Zaman bildiren yan cümle: kanıt gelene kadar erteleme sürüyor.",
    "note": "panelden eklendi",
}

KISA_CEVAP = {
    "university_id": "boun",
    "level": "B2",
    "task_type": "short_answer",
    "title": "Careful Reading: Deneme",
    "instruction": "Metni okuyun ve soruları en fazla belirtilen kelime sayısıyla yanıtlayın.",
    "passage": "The harbour was rebuilt in 1894 after a storm destroyed the original wooden pier. "
               "Local fishermen funded most of the work themselves, and the stone structure still stands.",
    "questions": [
        {
            "question": "In which year was the harbour rebuilt?",
            "max_words": 2,  # varyant "in 1894" iki kelime: azami bunu kapsamalı
            "accepted_answers": [{"text": "1894", "variants": ["in 1894"]}],
            "explanation_tr": "Birinci cümlede geçiyor.",
        },
        {
            "question": "Who funded most of the work?",
            "max_words": 3,
            "accepted_answers": [{"text": "local fishermen"}],
            "explanation_tr": "İkinci cümlede geçiyor.",
        },
    ],
    "note": "",
}

ESLESTIRME = {
    "university_id": "boun",
    "level": "C1",
    "task_type": "matching",
    "title": "Matching: Deneme",
    "instruction": "Her paragraf için en uygun başlığı seçin; her başlık yalnızca bir kez kullanılır.",
    "passage": "A. The first attempts were made in small workshops.\n\n"
               "B. Later the method spread to larger factories and the cost fell sharply.",
    "choices": [
        {"key": "i", "text": "Early small-scale attempts"},
        {"key": "ii", "text": "Wider adoption and falling cost"},
        {"key": "iii", "text": "The role of government funding"},
    ],
    "questions": [
        {"question": "Paragraph A", "correct_answer": "i", "explanation_tr": "Küçük atölyeler."},
        {"question": "Paragraph B", "correct_answer": "ii", "explanation_tr": "Yaygınlaşma ve maliyet."},
    ],
    "note": "",
}


class IcerikYonetimiTestleri(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        app_module.init_admin_tables()
        cls.client = TestClient(app_module.app)
        cls._saved_pw = app_module.ADMIN_PASSWORD
        app_module.ADMIN_PASSWORD = "IcerikTestAdminPass2026!x"

    @classmethod
    def tearDownClass(cls):
        app_module.ADMIN_PASSWORD = cls._saved_pw
        if Path(db.DB_PATH) == TEST_DB_PATH:
            for p in BASE_DIR.joinpath("backend").glob("test_icerik_yonetimi.db*"):
                try:
                    p.unlink()
                except Exception:
                    pass

    def setUp(self):
        sec.rate_limiter.reset()
        conn = db.get_db()
        with conn:
            conn.execute("DELETE FROM content_items")
        conn.close()
        app_module.rebuild_questions_data()
        app_module.rebuild_reading_tasks_data()

    def admin(self):
        r = self.client.post("/api/admin/login", json={
            "username": app_module.ADMIN_USERNAME, "password": app_module.ADMIN_PASSWORD})
        return {"Authorization": f"Bearer {r.json()['token']}"}

    def soru_ekle(self, **degisiklik):
        govde = {**SORU, **degisiklik}
        return self.client.post("/api/admin/content/questions", json=govde, headers=self.admin())

    def gorev_ekle(self, taban=None, **degisiklik):
        govde = {**(taban or KISA_CEVAP), **degisiklik}
        return self.client.post("/api/admin/content/reading-tasks", json=govde, headers=self.admin())

    # ---------------- yetki ----------------

    def test_yetkisiz_erisim_reddediliyor(self):
        istekler = [
            self.client.get("/api/admin/content/items"),
            self.client.post("/api/admin/content/questions", json=SORU),
            self.client.post("/api/admin/content/reading-tasks", json=KISA_CEVAP),
            self.client.put("/api/admin/content/questions/q-adm-yok", json=SORU),
            self.client.post("/api/admin/content/items/q-adm-yok/hidden"),
            self.client.delete("/api/admin/content/items/q-adm-yok"),
        ]
        for r in istekler:
            self.assertIn(r.status_code, (401, 403), f"{r.request.method} {r.request.url.path} korumasız")

    # ---------------- soru ----------------

    def test_soru_ekleniyor_ve_ogrenciye_gidiyor(self):
        r = self.soru_ekle()
        self.assertEqual(r.status_code, 200, r.text)
        sid = r.json()["id"]
        self.assertTrue(sid.startswith("q-adm-"), sid)
        self.assertIn(sid, {q["id"] for q in app_module.questions_data})
        self.assertNotIn(sid, {q["id"] for q in app_module.questions_raw}, "ham banka değişmemeli")

    def test_eklenen_soru_sunucuda_puanlaniyor(self):
        sid = self.soru_ekle().json()["id"]
        soru = app_module._all_question_map()[sid]
        self.assertTrue(app_module.check_answer(soru, "A"))
        self.assertFalse(app_module.check_answer(soru, "B"))

    def test_dosyaya_yazilmiyor(self):
        """Railway'de dosya sistemi kalıcı değil: veri dosyası ASLA değişmemeli."""
        yol = BASE_DIR / "data" / "questions.json"
        once = yol.read_bytes()
        self.soru_ekle()
        self.assertEqual(yol.read_bytes(), once)

    def test_sik_harfi_tekrari_reddediliyor(self):
        r = self.soru_ekle(options=[{"key": "A", "text": "bir"}, {"key": "A", "text": "iki"}])
        self.assertEqual(r.status_code, 422, r.text)

    def test_dogru_cevap_siklar_arasinda_olmali(self):
        r = self.soru_ekle(correct_answer="D", options=[{"key": "A", "text": "bir"}, {"key": "B", "text": "iki"}])
        self.assertEqual(r.status_code, 422, r.text)

    def test_bilinmeyen_universite_reddediliyor(self):
        self.assertEqual(self.soru_ekle(university_id="yokboyleuni").status_code, 422)

    def test_gecersiz_kur_reddediliyor(self):
        self.assertEqual(self.soru_ekle(level="D1").status_code, 422)

    def test_soru_guncelleniyor(self):
        sid = self.soru_ekle().json()["id"]
        r = self.client.put(f"/api/admin/content/questions/{sid}",
                            json={**SORU, "question": "Yeni soru metni burada duruyor."},
                            headers=self.admin())
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(app_module._all_question_map()[sid]["question"], "Yeni soru metni burada duruyor.")

    def test_bankadaki_soru_bu_uctan_guncellenemez(self):
        banka_id = app_module.questions_raw[0]["id"]
        r = self.client.put(f"/api/admin/content/questions/{banka_id}", json=SORU, headers=self.admin())
        self.assertEqual(r.status_code, 404, "banka sorusu için ayrı uç var (/api/admin/questions)")

    # ---------------- okuma görevi ----------------

    def test_kisa_cevap_gorevi_ekleniyor(self):
        r = self.gorev_ekle()
        self.assertEqual(r.status_code, 200, r.text)
        gid = r.json()["id"]
        self.assertTrue(gid.startswith("rt-adm-"), gid)
        gorev = next(t for t in app_module.reading_tasks_data if t["id"] == gid)
        self.assertEqual(len(gorev["questions"]), 2)
        self.assertEqual(gorev["questions"][0]["id"], f"{gid}__q1")
        # gösterim kopyası ilk kabul edilen cevapla aynı olmalı
        self.assertEqual(gorev["questions"][0]["correct_answer"],
                         gorev["questions"][0]["accepted_answers"][0]["text"])

    def test_eslestirme_gorevi_ekleniyor(self):
        gid = self.gorev_ekle(ESLESTIRME).json()["id"]
        gorev = next(t for t in app_module.reading_tasks_data if t["id"] == gid)
        self.assertIs(gorev["allow_reuse"], False)
        self.assertEqual([c["key"] for c in gorev["choices"]], ["i", "ii", "iii"])
        self.assertEqual(gorev["questions"][0]["id"], f"{gid}__1")

    def test_hicbir_yerde_options_yok(self):
        """options bulunursa istemcideki 'desteklenmiyor' koruması yanlış dalda çalışır."""
        for taban in (KISA_CEVAP, ESLESTIRME):
            gid = self.gorev_ekle(taban).json()["id"]
            gorev = next(t for t in app_module.reading_tasks_data if t["id"] == gid)
            self.assertNotIn("options", gorev)
            for sq in gorev["questions"]:
                self.assertNotIn("options", sq, sq["id"])

    def test_eklenen_gorev_sunucuda_puanlaniyor(self):
        gid = self.gorev_ekle().json()["id"]
        harita = app_module._reading_task_question_map()
        sq = harita[f"{gid}__q1"]
        self.assertTrue(app_module.check_answer(sq, "1894"))
        self.assertTrue(app_module.check_answer(sq, "in 1894"))
        self.assertFalse(app_module.check_answer(sq, "1895"))

    def test_azamiden_uzun_kabul_edilen_cevap_reddediliyor(self):
        """Uç, azami kelimeyi aşan cevabı 422 ile reddediyor: eşleşemeyecek varyant kaydedilmemeli."""
        bozuk = {**KISA_CEVAP, "questions": [{
            "question": "In which year was the harbour rebuilt?",
            "max_words": 1,
            "accepted_answers": [{"text": "1894", "variants": ["in 1894"]}],  # varyant 2 kelime
        }]}
        r = self.gorev_ekle(bozuk)
        self.assertEqual(r.status_code, 422, r.text)
        self.assertIn("azami", r.json()["detail"].lower())

        # azami 2 olunca aynı varyant kabul ediliyor
        duzgun = json.loads(json.dumps(bozuk))
        duzgun["questions"][0]["max_words"] = 2
        self.assertEqual(self.gorev_ekle(duzgun).status_code, 200)

    def test_eslestirmede_ayni_secenek_iki_kez_dogru_olamaz(self):
        bozuk = {**ESLESTIRME, "questions": [
            {"question": "Paragraph A", "correct_answer": "i"},
            {"question": "Paragraph B", "correct_answer": "i"},
        ]}
        self.assertEqual(self.gorev_ekle(bozuk).status_code, 422)

    def test_eslestirmede_dogru_cevap_seceneklerden_biri_olmali(self):
        bozuk = {**ESLESTIRME, "questions": [{"question": "Paragraph A", "correct_answer": "zz"}]}
        self.assertEqual(self.gorev_ekle(bozuk).status_code, 422)

    def test_eslestirmede_secenek_listesi_zorunlu(self):
        bozuk = {k: v for k, v in ESLESTIRME.items() if k != "choices"}
        self.assertEqual(self.gorev_ekle(bozuk).status_code, 422)

    def test_secenek_anahtari_tekrar_edemez(self):
        bozuk = {**ESLESTIRME, "choices": [{"key": "i", "text": "bir"}, {"key": "i", "text": "iki"}]}
        self.assertEqual(self.gorev_ekle(bozuk).status_code, 422)

    def test_bilinmeyen_gorev_tipi_reddediliyor(self):
        self.assertEqual(self.gorev_ekle(task_type="drag_drop").status_code, 422)

    def test_gorev_guncelleniyor(self):
        gid = self.gorev_ekle().json()["id"]
        r = self.client.put(f"/api/admin/content/reading-tasks/{gid}",
                            json={**KISA_CEVAP, "title": "Güncellenmiş başlık"}, headers=self.admin())
        self.assertEqual(r.status_code, 200, r.text)
        gorev = next(t for t in app_module.reading_tasks_data if t["id"] == gid)
        self.assertEqual(gorev["title"], "Güncellenmiş başlık")

    # ---------------- gizleme ve silme ----------------

    def test_gizlenen_icerik_ogrenciye_gitmiyor_ama_duruyor(self):
        sid = self.soru_ekle().json()["id"]
        r = self.client.post(f"/api/admin/content/items/{sid}/hidden?hidden=true", headers=self.admin())
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn(sid, {q["id"] for q in app_module.questions_data})
        liste = self.client.get("/api/admin/content/items", headers=self.admin()).json()["items"]
        self.assertEqual([k["item_id"] for k in liste], [sid], "gizlenen kayıt panelde durmalı")

        self.client.post(f"/api/admin/content/items/{sid}/hidden?hidden=false", headers=self.admin())
        self.assertIn(sid, {q["id"] for q in app_module.questions_data})

    def test_silinen_icerik_tamamen_gidiyor(self):
        gid = self.gorev_ekle().json()["id"]
        r = self.client.delete(f"/api/admin/content/items/{gid}", headers=self.admin())
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn(gid, {t["id"] for t in app_module.reading_tasks_data})
        self.assertEqual(self.client.get("/api/admin/content/items", headers=self.admin()).json()["items"], [])
        self.assertEqual(self.client.delete(f"/api/admin/content/items/{gid}", headers=self.admin()).status_code, 404)

    def test_liste_turune_gore_suzuluyor(self):
        self.soru_ekle()
        self.gorev_ekle()
        auth = self.admin()
        hepsi = self.client.get("/api/admin/content/items", headers=auth).json()
        self.assertEqual(len(hepsi["items"]), 2)
        self.assertEqual(hepsi["counts"], {"question": 1, "reading_task": 1})
        yalniz = self.client.get("/api/admin/content/items?kind=reading_task", headers=auth).json()
        self.assertEqual([k["kind"] for k in yalniz["items"]], ["reading_task"])
        self.assertEqual(self.client.get("/api/admin/content/items?kind=sarki", headers=auth).status_code, 422)

    def test_banka_sayilari_bildiriliyor(self):
        d = self.client.get("/api/admin/content/items", headers=self.admin()).json()
        self.assertEqual(d["bank"]["questions"], len(app_module.questions_raw))
        self.assertEqual(d["bank"]["reading_tasks"], len(app_module.reading_tasks_raw))

    def test_kimlik_cakismasi_olmuyor(self):
        kimlikler = {self.soru_ekle().json()["id"] for _ in range(5)}
        self.assertEqual(len(kimlikler), 5)
        banka = {q["id"] for q in app_module.questions_raw}
        self.assertFalse(kimlikler & banka)


if __name__ == "__main__":
    unittest.main()
