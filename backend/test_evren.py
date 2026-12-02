"""
EVREN ile yazma değerlendirmesi.

EVREN, sunucuları Türkiye'de olan OpenAI uyumlu bir dil modeli geçidi. Yazma puanlamasında
modelin işi YALNIZCA dört ölçüt puanı, CEFR ve Türkçe geri bildirim; kelime/paragraf sayısı
gibi ölçülebilir alanlar yerelde hesaplanmaya devam eder.

Bu testler iki güvenceyi kilitler:
1. Yanıt sözleşmesi (15 alan) her iki yolda da aynı kalır.
2. EVREN'e ulaşılamaz ya da bozuk yanıt dönerse öğrenci YİNE puan alır (kural tabanlıya düşer),
   yarım ya da uydurma bir sonuç görmez.

Hiçbir test ağa çıkmaz: `evren.sohbet` sahte yanıtla değiştirilir.
"""
import json
import os
import sys
import unittest
import uuid
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

TEST_DB_PATH = BASE_DIR / "backend" / "test_evren.db"
os.environ.setdefault("PREPMASTER_DB_PATH", str(TEST_DB_PATH))
os.environ.setdefault("SECRET_KEY", "evren_suite_secret_key_2026_abcdef")

from fastapi.testclient import TestClient  # noqa: E402

import backend.app as app_module  # noqa: E402
import backend.database as db  # noqa: E402
import backend.security as sec  # noqa: E402
import evren  # noqa: E402

GECERLI = {
    "task_achievement_score": 20,
    "coherence_cohesion_score": 18,
    "lexical_resource_score": 17,
    "grammatical_range_score": 19,
    "estimated_cefr": "C1",
    "strengths_tr": ["Tez cümlesi açık."],
    "improvements_tr": ["Örnekleri çeşitlendir.", "Sonuç paragrafını genişlet."],
}

# 250+ kelimelik gerçekçi bir metin: kota eşiğini (30 kelime) aşsın.
ESSAY = ("Online education has reshaped the way students approach learning. " * 12).strip()


class TestJsonAyiklama(unittest.TestCase):
    def test_duz_json(self):
        self.assertEqual(evren._json_ayikla('{"a": 1}'), {"a": 1})

    def test_kod_blogu_icinde(self):
        self.assertEqual(evren._json_ayikla('```json\n{"a": 1}\n```'), {"a": 1})

    def test_etrafinda_laf_varken(self):
        """Model 'İşte sonuç:' diye başlayabilir; JSON yine çıkarılmalı."""
        d = evren._json_ayikla('İşte değerlendirme:\n{"a": 1}\nUmarım yardımcı olur.')
        self.assertEqual(d, {"a": 1})

    def test_bozuk_girdi_none(self):
        for x in ("", "sadece metin", "{bozuk", "[1,2]", None):
            self.assertIsNone(evren._json_ayikla(x), repr(x))


class TestSohbetIstegi(unittest.TestCase):
    """`sohbet()` HTTP katmanı: doğru adres, başlık ve gövde gidiyor mu.

    Gerçek ağa ÇIKMAZ: httpx.MockTransport ile isteği yakalayıp inceliyoruz.
    """

    def setUp(self):
        self._eski = os.environ.get("EVREN_API_KEY")
        os.environ["EVREN_API_KEY"] = "test_anahtari"
        self._eski_client = evren.httpx.Client

    def tearDown(self):
        evren.httpx.Client = self._eski_client
        if self._eski is None:
            os.environ.pop("EVREN_API_KEY", None)
        else:
            os.environ["EVREN_API_KEY"] = self._eski

    def _yakala(self, yanit_govde, durum=200):
        yakalanan = {}

        def isleyici(request):
            yakalanan["url"] = str(request.url)
            yakalanan["auth"] = request.headers.get("authorization")
            yakalanan["govde"] = json.loads(request.content.decode())
            return evren.httpx.Response(durum, json=yanit_govde)

        taşıyıcı = evren.httpx.MockTransport(isleyici)
        gercek = self._eski_client
        evren.httpx.Client = lambda **kw: gercek(transport=taşıyıcı, **kw)
        return yakalanan

    def test_istek_bicimi(self):
        yakalanan = self._yakala({"choices": [{"message": {"content": "merhaba"}}]})
        metin = evren.sohbet([{"role": "user", "content": "selam"}], max_tokens=123)
        self.assertEqual(metin, "merhaba")
        self.assertTrue(yakalanan["url"].endswith("/v1/chat/completions"), yakalanan["url"])
        self.assertEqual(yakalanan["auth"], "Bearer test_anahtari")
        g = yakalanan["govde"]
        self.assertEqual(g["model"], evren.model_adi())
        self.assertEqual(g["max_tokens"], 123)
        self.assertIs(g["stream"], False, "puanlamada akış kullanılmıyor")
        self.assertEqual(g["messages"][0]["content"], "selam")

    def test_sunucu_hatasi_istisna(self):
        self._yakala({"error": "kapali"}, durum=503)
        with self.assertRaises(Exception):
            evren.sohbet([{"role": "user", "content": "selam"}])

    def test_beklenmeyen_yanit_bicimi_istisna(self):
        self._yakala({"choices": []})
        with self.assertRaises(RuntimeError):
            evren.sohbet([{"role": "user", "content": "selam"}])

    def test_anahtar_istisna_metnine_girmez(self):
        self._yakala({"choices": []})
        try:
            evren.sohbet([{"role": "user", "content": "selam"}])
        except Exception as e:
            self.assertNotIn("test_anahtari", str(e), "anahtar hata metnine sızmamalı")


class TestEssayPuanla(unittest.TestCase):
    def setUp(self):
        self._eski_sohbet = evren.sohbet
        self._eski_anahtar = os.environ.get("EVREN_API_KEY")
        os.environ["EVREN_API_KEY"] = "test_anahtari"

    def tearDown(self):
        evren.sohbet = self._eski_sohbet
        if self._eski_anahtar is None:
            os.environ.pop("EVREN_API_KEY", None)
        else:
            os.environ["EVREN_API_KEY"] = self._eski_anahtar

    def _yanitla(self, govde):
        evren.sohbet = lambda *a, **k: govde if isinstance(govde, str) else json.dumps(govde)

    def test_anahtar_yoksa_none(self):
        os.environ.pop("EVREN_API_KEY", None)
        self.assertFalse(evren.yapilandirildi())
        self.assertIsNone(evren.essay_puanla("deneme"))

    def test_gecerli_yanit(self):
        self._yanitla(GECERLI)
        d = evren.essay_puanla(ESSAY, level="C1")
        self.assertEqual(d["task_achievement_score"], 20)
        self.assertEqual(d["overall_score"], 74, "overall dört ölçütün toplamı olmalı")
        self.assertTrue(d["is_passing"], "74 >= 65")
        self.assertEqual(d["estimated_cefr"], "C1 (Mastery)", "istemciler açıklamalı etiketi gösteriyor")

    def test_modelin_kendi_overall_degeri_yok_sayilir(self):
        """overall = dört ölçütün toplamı; bu ilişki sözleşmenin parçası."""
        self._yanitla({**GECERLI, "overall_score": 99, "is_passing": True})
        d = evren.essay_puanla(ESSAY)
        self.assertEqual(d["overall_score"], 74)

    def test_gecme_esigi(self):
        self._yanitla({**GECERLI, "task_achievement_score": 10, "coherence_cohesion_score": 10,
                       "lexical_resource_score": 10, "grammatical_range_score": 10})
        d = evren.essay_puanla(ESSAY)
        self.assertEqual(d["overall_score"], 40)
        self.assertFalse(d["is_passing"])

    def test_aralik_disi_puan_kirpiliyor(self):
        self._yanitla({**GECERLI, "task_achievement_score": 99, "grammatical_range_score": -5})
        d = evren.essay_puanla(ESSAY)
        self.assertEqual(d["task_achievement_score"], 25)
        self.assertEqual(d["grammatical_range_score"], 0)

    def test_eksik_olcut_none(self):
        bozuk = {k: v for k, v in GECERLI.items() if k != "lexical_resource_score"}
        self._yanitla(bozuk)
        self.assertIsNone(evren.essay_puanla(ESSAY), "yarım sonuç yerine kural tabanlıya düşmeli")

    def test_gecersiz_cefr_none(self):
        self._yanitla({**GECERLI, "estimated_cefr": "D9"})
        self.assertIsNone(evren.essay_puanla(ESSAY))

    def test_bos_geri_bildirim_none(self):
        self._yanitla({**GECERLI, "improvements_tr": []})
        self.assertIsNone(evren.essay_puanla(ESSAY))

    def test_bozuk_yanit_none(self):
        self._yanitla("model bugün konuşmak istemiyor")
        self.assertIsNone(evren.essay_puanla(ESSAY))

    def test_ag_hatasi_none(self):
        def patla(*a, **k):
            raise RuntimeError("bağlantı yok")
        evren.sohbet = patla
        self.assertIsNone(evren.essay_puanla(ESSAY), "ağ hatası istisna sızdırmamalı")

    def test_inceltme_isareti_sadelestiriliyor(self):
        """Kullanıcı şapkalı harf istemiyor; model yollarsa temizlenir."""
        self._yanitla({**GECERLI, "strengths_tr": ["Hâlâ iyi bir kârı var."]})
        d = evren.essay_puanla(ESSAY)
        # Yalnızca şapka kalkar; `ı` ayrı bir harf ve dokunulmaz ("kârı" -> "karı").
        self.assertEqual(d["strengths_tr"][0], "Hala iyi bir karı var.")

    def test_geri_bildirim_sayisi_sinirli(self):
        self._yanitla({**GECERLI, "improvements_tr": [f"madde {i}" for i in range(20)]})
        d = evren.essay_puanla(ESSAY)
        self.assertLessEqual(len(d["improvements_tr"]), 4)


class TestUc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.client = TestClient(app_module.app)

    def setUp(self):
        sec.rate_limiter.reset()
        self._eski_sohbet = evren.sohbet
        self._eski_anahtar = os.environ.get("EVREN_API_KEY")
        # EVREN çağrısı artık arka planda; testte isteğin İÇİNDE sırayla koşsun. Yoksa tearDown
        # gerçek `evren.sohbet`i geri koyarken iş parçacığı uyanıp GERÇEK ağa çıkabilir ve
        # test bittikten sonra test veritabanına yazabilir.
        self._eski_arka = app_module.EVREN_ARKA_PLAN
        app_module.EVREN_ARKA_PLAN = False

    def tearDown(self):
        evren.sohbet = self._eski_sohbet
        app_module.EVREN_ARKA_PLAN = self._eski_arka
        if self._eski_anahtar is None:
            os.environ.pop("EVREN_API_KEY", None)
        else:
            os.environ["EVREN_API_KEY"] = self._eski_anahtar

    def _kayit(self):
        ad = f"ev_{uuid.uuid4().hex[:8]}"
        r = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "email": f"{ad}@example.com", "username": ad,
            "password": "Parola123!", "full_name": "Test", "university_id": "general"})
        self.assertEqual(r.status_code, 200, r.text)
        return {"Authorization": f"Bearer {r.json()['token']}"}

    def _degerlendir(self, auth, essay=ESSAY, sorgulayabilir=True):
        """sorgulayabilir=True: istemci sonucu soracağını bildiriyor, yani EVREN işi başlatılır."""
        h = dict(auth)
        if sorgulayabilir:
            h["X-Client-Features"] = "writing-poll"
        r = self.client.post("/api/writing/evaluate", headers=h,
                             json={"essay": essay, "level": "B2", "university_id": "general"})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def _durum(self, auth, eval_id):
        r = self.client.get(f"/api/writing/evaluation/{eval_id}", headers=auth)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_evren_kapaliyken_kural_tabanli(self):
        os.environ.pop("EVREN_API_KEY", None)
        auth = self._kayit()
        d = self._degerlendir(auth)
        self.assertEqual(d["scorer"], "rules")
        self.assertIn("overall_score", d)
        self.assertGreater(d["word_count"], 30)
        # Anahtar yoksa EVREN işi başlamaz, ama satır YİNE açılır: tam deneme sınavı yazma
        # puanını bu kayıttan okuyor, kimlik verilmezse o bölüm hiç puanlanmazdı.
        self.assertTrue(d["evaluation_id"])
        self.assertFalse(d["evren_pending"])
        s = self._durum(auth, d["evaluation_id"])
        self.assertEqual(s["status"], "done")
        self.assertEqual(s["scorer"], "rules")

    def test_evren_acikken_puanlar_ondan_gelir(self):
        """POST artık BEKLEMİYOR: kural tabanlı puan hemen döner, EVREN puanı durum ucundan gelir."""
        os.environ["EVREN_API_KEY"] = "test_anahtari"
        evren.sohbet = lambda *a, **k: json.dumps(GECERLI)
        auth = self._kayit()
        d = self._degerlendir(auth)
        self.assertEqual(d["scorer"], "rules", "POST EVREN'i beklemiyor")
        self.assertTrue(d["evren_pending"])
        self.assertTrue(d["evaluation_id"])

        s = self._durum(auth, d["evaluation_id"])
        self.assertEqual(s["status"], "done")
        self.assertEqual(s["scorer"], "evren")
        self.assertEqual(s["overall_score"], 74)
        self.assertEqual(s["task_achievement_score"], 20)
        self.assertFalse(s["evren_pending"])

    def test_olculebilir_alanlar_yerelde_kaliyor(self):
        """Kelime/paragraf sayısını modele saydırmıyoruz; kod kesin biliyor.
        Artık durum ucunda denetleniyor: EVREN sonucu oraya yazılıyor."""
        os.environ["EVREN_API_KEY"] = "test_anahtari"
        evren.sohbet = lambda *a, **k: json.dumps({**GECERLI, "word_count": 9999})
        auth = self._kayit()
        d = self._degerlendir(auth)
        s = self._durum(auth, d["evaluation_id"])
        self.assertEqual(s["scorer"], "evren", "EVREN gerçekten çalışmış olmalı")
        self.assertNotEqual(s["word_count"], 9999)
        self.assertGreater(s["word_count"], 30)
        for alan in ("paragraph_count", "avg_sentence_length", "detected_transitions",
                     "detected_academic_words", "informal_words_found"):
            self.assertIn(alan, s, alan)

    def test_evren_patlayinca_ogrenci_yine_puan_alir(self):
        os.environ["EVREN_API_KEY"] = "test_anahtari"

        def patla(*a, **k):
            raise RuntimeError("EVREN kapalı")
        evren.sohbet = patla
        auth = self._kayit()
        d = self._degerlendir(auth)
        self.assertEqual(d["scorer"], "rules")
        self.assertIn("overall_score", d)
        # Durum 'failed' olsa bile kural tabanlı 15 alan EKSİKSİZ gelmeli: web o yanıtı
        # korumasız okuyor ve eksik alan ekrandaki puanı yok ederdi.
        s = self._durum(auth, d["evaluation_id"])
        self.assertEqual(s["status"], "failed")
        self.assertEqual(s["scorer"], "rules")
        self.assertEqual(s["overall_score"], d["overall_score"])

    def test_yanit_sozlesmesi_iki_yolda_da_ayni(self):
        """POST ile durum ucu AYNI alanları döndürür; durum ucunda yalnızca 'status' fazladır.
        Eskiden iki POST karşılaştırılıyordu; asenkron akışta o karşılaştırma kendiliğinden
        geçeceği için hiçbir şeyi korumuyordu."""
        os.environ["EVREN_API_KEY"] = "test_anahtari"
        evren.sohbet = lambda *a, **k: json.dumps(GECERLI)
        auth = self._kayit()
        d = self._degerlendir(auth)
        s = self._durum(auth, d["evaluation_id"])
        self.assertEqual(set(s.keys()) - set(d.keys()), {"status"})
        self.assertEqual(set(d.keys()) - set(s.keys()), set(), "istemciler aynı alanları okuyor")

    def test_sorgulamayan_istemci_icin_is_baslatilmaz(self):
        """Yayındaki 2.3 mobil sürümü sonucu sormuyor: onun için ücretli çağrı çöpe gider."""
        os.environ["EVREN_API_KEY"] = "test_anahtari"
        cagrildi = {"n": 0}

        def say(*a, **k):
            cagrildi["n"] += 1
            return json.dumps(GECERLI)
        evren.sohbet = say
        d = self._degerlendir(self._kayit(), sorgulayabilir=False)
        self.assertEqual(cagrildi["n"], 0, "sorgulamayan istemci için token harcanmamalı")
        self.assertFalse(d["evren_pending"])
        self.assertEqual(d["scorer"], "rules")
        # Satır yine açılır (sınav puanı buradan okunuyor), ama EVREN'e gidilmez.
        self.assertTrue(d["evaluation_id"])

    def test_baskasinin_degerlendirmesi_okunamaz(self):
        os.environ["EVREN_API_KEY"] = "test_anahtari"
        evren.sohbet = lambda *a, **k: json.dumps(GECERLI)
        sahip = self._kayit()
        d = self._degerlendir(sahip)
        yabanci = self._kayit()
        r = self.client.get(f"/api/writing/evaluation/{d['evaluation_id']}", headers=yabanci)
        self.assertEqual(r.status_code, 404)
        # Olmayan kimlik de AYNI 404'ü vermeli: aksi halde varlık bilgisi sızar.
        yok = self.client.get(f"/api/writing/evaluation/{'a' * 32}", headers=sahip)
        self.assertEqual(yok.status_code, 404)
        self.assertEqual(r.json()["detail"], yok.json()["detail"])

    def test_durum_ucu_giris_ister(self):
        r = self.client.get(f"/api/writing/evaluation/{'a' * 32}")
        self.assertEqual(r.status_code, 401)

    def test_kisa_metinde_evren_cagrilmaz(self):
        """30 kelimenin altı kota harcamıyor; dolayısıyla modele de gitmemeli."""
        os.environ["EVREN_API_KEY"] = "test_anahtari"
        cagrildi = {"n": 0}

        def say(*a, **k):
            cagrildi["n"] += 1
            return json.dumps(GECERLI)
        evren.sohbet = say
        d = self._degerlendir(self._kayit(), essay="Short essay here.")
        self.assertEqual(cagrildi["n"], 0, "kısa metin için token harcanmamalı")
        self.assertEqual(d["scorer"], "rules")

    def test_giris_zorunlu(self):
        r = self.client.post("/api/writing/evaluate", json={"essay": ESSAY})
        self.assertEqual(r.status_code, 401)


class TestYoneticiGostergesi(unittest.TestCase):
    """EVREN devrede mi? Bu bilgi YALNIZCA yönetici ucunda görünür.

    Neden ayrı bir test: Railway'de anahtar düşerse ya da hiç eklenmezse öğrenci bunu
    fark etmez (kural tabanlı puan gelir, hata yok). Yönetici panelindeki gösterge bu
    sessiz düşüşü görünür kılıyor. Aynı testin ikinci işi, bilginin HERKESE AÇIK uca
    (/api/config) sızmamasını kilitlemek: orası girişsiz okunuyor.
    """

    @classmethod
    def setUpClass(cls):
        db.init_db()
        app_module.init_admin_tables()
        cls.client = TestClient(app_module.app)
        cls._eski_pw = app_module.ADMIN_PASSWORD
        app_module.ADMIN_PASSWORD = "EvrenGostergeTestPass2026!x"

    @classmethod
    def tearDownClass(cls):
        app_module.ADMIN_PASSWORD = cls._eski_pw

    def setUp(self):
        sec.rate_limiter.reset()
        self._eski_anahtar = os.environ.get("EVREN_API_KEY")

    def tearDown(self):
        if self._eski_anahtar is None:
            os.environ.pop("EVREN_API_KEY", None)
        else:
            os.environ["EVREN_API_KEY"] = self._eski_anahtar

    def _yonetici(self):
        r = self.client.post("/api/admin/login", json={
            "username": app_module.ADMIN_USERNAME, "password": app_module.ADMIN_PASSWORD})
        self.assertEqual(r.status_code, 200, r.text)
        return {"Authorization": f"Bearer {r.json()['token']}"}

    def _sistem(self):
        r = self.client.get("/api/admin/overview", headers=self._yonetici())
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["system"]

    def test_anahtar_varken_bagli_gorunur(self):
        os.environ["EVREN_API_KEY"] = "gosterge_testi_anahtari"
        s = self._sistem()
        self.assertTrue(s["evren_configured"])
        self.assertEqual(s["evren_model"], evren.model_adi())
        self.assertTrue(s["evren_base_url"].startswith("https://"), s["evren_base_url"])

    def test_anahtar_yokken_bagli_degil(self):
        os.environ.pop("EVREN_API_KEY", None)
        self.assertFalse(self._sistem()["evren_configured"])

    def test_anahtar_hicbir_yanita_girmez(self):
        gizli = "gosterge_testi_cok_gizli_anahtar_42"
        os.environ["EVREN_API_KEY"] = gizli
        r = self.client.get("/api/admin/overview", headers=self._yonetici())
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn(gizli, r.text, "anahtarın kendisi yanıta girmemeli")

    def test_herkese_acik_uc_evren_sizdirmaz(self):
        gizli = "gosterge_testi_cok_gizli_anahtar_42"
        os.environ["EVREN_API_KEY"] = gizli
        r = self.client.get("/api/config")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn(gizli, r.text)
        self.assertNotIn("evren", r.text.lower(), "altyapı bilgisi açık uca konmaz")


if __name__ == "__main__":
    unittest.main()
