"""Dinleme sesi boru hattı: ses alan adı DÖRT yerde de aynı olmalı.

Gerçek bir hatadan doğdu (26.11.2026): MP3'ler Cloudflare R2'ye taşındıktan sonra ses
çalmadı, çünkü backend'in CSP başlığındaki `media-src` yalnızca 'self' idi. Tarayıcı
sesi sessizce engelledi; sunucu tarafında hiçbir hata görünmedi.

Alan adı şu dört yerde geçiyor ve biri değişip diğeri unutulursa ses yine sessizce
kesilir - bu testler o dördünü birbirine bağlar:
  1. backend/security.py           -> CSP media-src (tarayıcı izni)
  2. data/listening.json           -> audio_url alanları (sesin adresi)
  3. static/js/listening.js        -> AUDIO_IZINLI_URL kalıbı (istemci beyaz listesi)
  4. nginx/conf.d/default.conf     -> ters vekil sunucunun CSP'si (kendi sunucuya kurulumda)
"""

import json
import os
import re
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

TEST_DB_PATH = BASE_DIR / "backend" / "test_listening_audio.db"
os.environ.setdefault("PREPMASTER_DB_PATH", str(TEST_DB_PATH))
os.environ.setdefault("SECRET_KEY", "listening_audio_suite_secret_key_2026")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app import app  # noqa: E402
from backend.security import AUDIO_HOST  # noqa: E402
import backend.database as db  # noqa: E402

LISTENING = json.loads((BASE_DIR / "data" / "listening.json").read_text(encoding="utf-8"))
LISTENING_JS = (BASE_DIR / "static" / "js" / "listening.js").read_text(encoding="utf-8")
NGINX_CONF = (BASE_DIR / "nginx" / "conf.d" / "default.conf").read_text(encoding="utf-8")


class TestSesAlanAdiTutarliligi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.client = TestClient(app)

    def test_csp_ses_alan_adina_izin_veriyor(self):
        """Asıl hata buydu: media-src yalnızca 'self' olunca ses sessizce engellenir."""
        res = self.client.get("/api/universities")
        csp = res.headers.get("Content-Security-Policy", "")
        media = next((p.strip() for p in csp.split(";") if p.strip().startswith("media-src")), "")
        self.assertTrue(media, "CSP'de media-src direktifi yok.")
        self.assertIn(AUDIO_HOST, media,
                      f"media-src ses alan adını ({AUDIO_HOST}) içermiyor: {media}")

    def test_audio_urller_izinli_alan_adini_kullaniyor(self):
        """Veri ile CSP aynı alan adını göstermeli."""
        yabanci = []
        for t in LISTENING:
            u = (t.get("audio_url") or "").strip()
            if not u or u.startswith("/static/audio/"):
                continue
            if not u.startswith(AUDIO_HOST + "/"):
                yabanci.append((t["id"], u))
        self.assertEqual(yabanci, [], f"CSP'nin izin vermediği alan adından ses: {yabanci[:5]}")

    def test_istemci_beyaz_listesi_ayni_alan_adini_tasiyor(self):
        """listening.js içindeki AUDIO_IZINLI_URL kalıbı CSP ile aynı alan adını kullanmalı."""
        self.assertIn("AUDIO_IZINLI_URL", LISTENING_JS,
                      "listening.js içinde beyaz liste kalıbı bulunamadı.")
        alan = AUDIO_HOST.replace("https://", "").replace(".", r"\.")
        self.assertIn(alan, LISTENING_JS,
                      f"listening.js beyaz listesi {AUDIO_HOST} alan adını içermiyor.")

    def test_nginx_csp_de_ayni_alan_adina_izin_veriyor(self):
        """Kendi sunucusuna kurulumda nginx'in CSP'si de sesi engellememeli."""
        satirlar = [s for s in NGINX_CONF.splitlines() if "media-src" in s]
        self.assertTrue(satirlar, "nginx yapılandırmasında media-src bulunamadı.")
        for s in satirlar:
            self.assertIn(AUDIO_HOST, s, f"nginx media-src ses alan adını içermiyor: {s.strip()}")

    def test_audio_urller_icerik_ozetli_ve_mp3(self):
        """Dosya adı <id>.<hash8>.mp3 kalıbında olmalı; nginx 90 gün immutable önbellek veriyor,
        özetsiz ad aynı adla yeniden üretimde aylarca eski sesi servis ettirir."""
        kalip = re.compile(r"^[A-Za-z0-9_-]+\.[0-9a-f]{8}\.mp3$")
        bozuk = []
        for t in LISTENING:
            u = (t.get("audio_url") or "").strip()
            if not u:
                continue
            ad = u.rsplit("/", 1)[-1]
            if not kalip.match(ad):
                bozuk.append((t["id"], ad))
        self.assertEqual(bozuk, [], f"İçerik özetli olmayan ses dosyası adları: {bozuk[:5]}")

    def test_api_audio_url_alanini_gonderiyor(self):
        """Ayıklama (_public_listening_track) audio_url'i düşürmemeli."""
        res = self.client.get("/api/listening?university_id=general")
        self.assertEqual(res.status_code, 200, res.text)
        parcalar = res.json()
        self.assertTrue(parcalar, "Genel havuzda dinleme parçası dönmedi.")
        urlsuz = [t["id"] for t in parcalar if not t.get("audio_url")]
        self.assertEqual(urlsuz, [], f"audio_url'i düşen parçalar: {urlsuz[:5]}")


class TestDinlemeNotlari(unittest.TestCase):
    """Not tutarak dinlemede alınan notlar kullanıcıya özel ve kalıcı olmalı."""

    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.client = TestClient(app)

    def setUp(self):
        import backend.security as sec
        sec.rate_limiter.reset()

    def _kayit(self, kullanici):
        # Test veritabanı diskte kalabildiği için her koşuda benzersiz kullanıcı üret.
        import uuid
        kullanici = f"{kullanici}_{uuid.uuid4().hex[:8]}"
        res = self.client.post("/api/auth/register", json={
            "terms_accepted": True,
            "email": f"{kullanici}@example.com",
            "username": kullanici,
            "password": "Parola123!",
            "full_name": "Test Ogrenci",
            "university_id": "general",
        })
        self.assertEqual(res.status_code, 200, res.text)
        return {"Authorization": f"Bearer {res.json()['token']}"}

    def test_notlar_giris_istiyor(self):
        self.assertEqual(
            self.client.post("/api/listening/notes",
                             json={"track_id": "lis_general_a1_01", "notes": "x"}).status_code, 401)
        self.assertEqual(self.client.get("/api/listening/notes/lis_general_a1_01").status_code, 401)

    def test_not_kaydedilir_ve_geri_okunur(self):
        auth = self._kayit("notalan")
        metin = "- Confirmation bias: Wason 1960\n- Framing: Kahneman & Tversky"
        r = self.client.post("/api/listening/notes",
                             json={"track_id": "lis_general_b1_01", "notes": metin}, headers=auth)
        self.assertEqual(r.status_code, 200, r.text)
        g = self.client.get("/api/listening/notes/lis_general_b1_01", headers=auth)
        self.assertEqual(g.status_code, 200, g.text)
        self.assertEqual(g.json()["notes"], metin)

    def test_ayni_parcaya_tekrar_yazmak_uzerine_yazar(self):
        auth = self._kayit("notguncelle")
        for metin in ("ilk hali", "ikinci hali"):
            self.client.post("/api/listening/notes",
                             json={"track_id": "lis_general_b1_02", "notes": metin}, headers=auth)
        g = self.client.get("/api/listening/notes/lis_general_b1_02", headers=auth)
        self.assertEqual(g.json()["notes"], "ikinci hali")

    def test_notlar_kullaniciya_ozel(self):
        a = self._kayit("notlar_a")
        b = self._kayit("notlar_b")
        self.client.post("/api/listening/notes",
                         json={"track_id": "lis_general_c1_01", "notes": "A'nin notu"}, headers=a)
        self.assertEqual(
            self.client.get("/api/listening/notes/lis_general_c1_01", headers=b).json()["notes"], "")
        self.assertEqual(
            self.client.get("/api/listening/notes/lis_general_c1_01", headers=a).json()["notes"], "A'nin notu")

    def test_kaydedilmemis_parca_bos_doner(self):
        auth = self._kayit("notyok")
        g = self.client.get("/api/listening/notes/lis_general_c2_04", headers=auth)
        self.assertEqual(g.status_code, 200)
        self.assertEqual(g.json()["notes"], "")

    def test_html_temizlenir(self):
        auth = self._kayit("nothtml")
        self.client.post("/api/listening/notes",
                         json={"track_id": "lis_general_a2_01",
                               "notes": "<script>alert(1)</script>onemli not"}, headers=auth)
        notlar = self.client.get("/api/listening/notes/lis_general_a2_01", headers=auth).json()["notes"]
        self.assertNotIn("<script", notlar.lower())
        self.assertIn("onemli not", notlar)

    def test_gecersiz_parca_kimligi_reddedilir(self):
        auth = self._kayit("notgecersiz")
        # Tek parçalık ama desene uymayan kimlik uca ulaşır ve 400 alır
        self.assertEqual(self.client.get("/api/listening/notes/abc.def", headers=auth).status_code, 400)
        # Yol kaçışı denemesi hiç uca ulaşmadan reddedilir (404/400 fark etmez, 200 OLMAMALI)
        self.assertNotEqual(self.client.get("/api/listening/notes/..%2Fetc", headers=auth).status_code, 200)
        r = self.client.post("/api/listening/notes",
                             json={"track_id": "kotu/kimlik", "notes": "x"}, headers=auth)
        self.assertEqual(r.status_code, 422)


class TestDinlemePuanlamasiSunucuda(unittest.TestCase):
    """Dinleme puanı SUNUCUDA hesaplanmalı ve KAYDEDİLMELİ.

    Eskiden puan tarayıcıda hesaplanıyordu, sunucuya yalnızca YANLIŞ cevaplar
    bildiriliyordu ve skor hiçbir yere yazılmıyordu.
    """

    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.client = TestClient(app)
        cls.track = next(t for t in LISTENING if t.get("university_id") == "general")
        cls.kilitli = next((t for t in LISTENING if t.get("university_id") == "boun"), None)

    def setUp(self):
        import backend.security as sec
        sec.rate_limiter.reset()

    def _kayit(self, ad):
        import uuid
        ad = f"{ad}_{uuid.uuid4().hex[:8]}"
        res = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "email": f"{ad}@example.com", "username": ad,
            "password": "Parola123!", "full_name": "Test Ogrenci", "university_id": "general",
        })
        self.assertEqual(res.status_code, 200, res.text)
        return {"Authorization": f"Bearer {res.json()['token']}"}

    def test_giris_istiyor(self):
        r = self.client.post("/api/listening/submit",
                             json={"track_id": self.track["id"], "answers": {}})
        self.assertEqual(r.status_code, 401)

    def test_bilinmeyen_parca_404(self):
        auth = self._kayit("dp_404")
        r = self.client.post("/api/listening/submit",
                             json={"track_id": "yokboyle", "answers": {}}, headers=auth)
        self.assertEqual(r.status_code, 404)

    def test_kilitli_universite_reddedilir(self):
        if not self.kilitli:
            self.skipTest("boun dinleme parçası yok")
        auth = self._kayit("dp_kilit")
        r = self.client.post("/api/listening/submit",
                             json={"track_id": self.kilitli["id"], "answers": {}}, headers=auth)
        self.assertIn(r.status_code, (402, 403), f"Kilitli içerik puanlanmamalı: {r.status_code}")

    def test_hepsi_dogru(self):
        auth = self._kayit("dp_tam")
        cevaplar = {q["id"]: q["correct_answer"] for q in self.track["questions"]}
        r = self.client.post("/api/listening/submit",
                             json={"track_id": self.track["id"], "answers": cevaplar,
                                   "duration_seconds": 90}, headers=auth)
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertEqual(d["correct_count"], len(self.track["questions"]))
        self.assertEqual(d["score"], 100.0)
        self.assertEqual(d["wrong_count"], 0)
        self.assertEqual(self.client.get("/api/mistakes", headers=auth).json(), [])

    def test_yanlislar_kasaya_dusuyor_bos_birakilan_dusmuyor(self):
        auth = self._kayit("dp_karisik")
        sorular = self.track["questions"]
        yanlis = next(o["key"] for o in sorular[0]["options"]
                      if o["key"] != sorular[0]["correct_answer"])
        cevaplar = {sorular[0]["id"]: yanlis}          # biri yanlış
        if len(sorular) > 1:
            cevaplar[sorular[1]["id"]] = sorular[1]["correct_answer"]  # biri doğru
        # kalanlar boş
        r = self.client.post("/api/listening/submit",
                             json={"track_id": self.track["id"], "answers": cevaplar}, headers=auth)
        d = r.json()
        self.assertEqual(d["total_questions"], len(sorular))
        self.assertLess(d["score"], 100.0, "Boş bırakılanlar doğru sayılmamalı")
        kasa = {m["question_id"] for m in self.client.get("/api/mistakes", headers=auth).json()}
        self.assertIn(sorular[0]["id"], kasa, "Yanlış cevap Hata Kasası'na girmeli")
        for q in sorular[2:]:
            self.assertNotIn(q["id"], kasa, "Boş bırakılan soru Hata Kasası'na girmemeli")

    def test_sonuc_kaydediliyor(self):
        """Eskiden dinleme skoru HİÇBİR YERE yazılmıyordu."""
        auth = self._kayit("dp_kayit")
        cevaplar = {q["id"]: q["correct_answer"] for q in self.track["questions"]}
        self.client.post("/api/listening/submit",
                         json={"track_id": self.track["id"], "answers": cevaplar}, headers=auth)
        gecmis = self.client.get("/api/exam/history", headers=auth).json()
        self.assertTrue(gecmis, "Dinleme sonucu sınav geçmişine yazılmalı")
        self.assertEqual(gecmis[0]["score"], 100.0)

    def test_her_soru_icin_cozum_donuyor(self):
        auth = self._kayit("dp_cozum")
        r = self.client.post("/api/listening/submit",
                             json={"track_id": self.track["id"], "answers": {}}, headers=auth)
        d = r.json()
        self.assertEqual(len(d["per_question"]), len(self.track["questions"]))
        for pq in d["per_question"]:
            self.assertIn("correct_answer", pq)
            self.assertIn("explanation_tr", pq)
            self.assertFalse(pq["is_correct"], "Boş cevap doğru sayılmamalı")

    def test_istemci_puan_uyduramaz(self):
        """Gövdeye score konsa bile sunucu kendi hesabını kullanır."""
        auth = self._kayit("dp_sahte")
        r = self.client.post("/api/listening/submit",
                             json={"track_id": self.track["id"], "answers": {},
                                   "score": 100, "correct_count": 99}, headers=auth)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["score"], 0.0)
        self.assertEqual(r.json()["correct_count"], 0)

    def test_alistirma_yaniti_aciklama_tasiyor(self):
        """Alıştırma kartı çözümü artık sunucu yanıtından besleniyor."""
        import json as _json
        auth = self._kayit("dp_alistirma")
        sorular = _json.loads((BASE_DIR / "data" / "questions.json").read_text(encoding="utf-8"))
        q = next(x for x in sorular if x["university_id"] == "general")
        r = self.client.post("/api/practice/answer",
                             json={"question_id": q["id"], "chosen_answer": q["correct_answer"]},
                             headers=auth)
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertTrue(d["is_correct"])
        self.assertIn("explanation_tr", d)


class TestSurumKapisi(unittest.TestCase):
    """Cevap anahtarı yalnızca puanı sunucudan alan istemcilerden saklanır.

    Mobil 2.3.1 sınav ve dinleme puanını KENDİ hesaplıyor; başlıksız gelen bu sürümden
    anahtar kesilirse her cevabı yanlış sayar ve bu hiçbir testte görünmez.
    """

    WEB = {"X-Client": "web"}
    YENI_MOBIL = {"X-Client-Version": "2.4.0"}
    ESKI_MOBIL = {"X-Client-Version": "2.3.1"}

    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.client = TestClient(app)

    def setUp(self):
        import backend.security as sec
        sec.rate_limiter.reset()

    def _sorular(self, headers=None):
        r = self.client.get("/api/questions?university_id=general&level=B2",
                            headers=headers or {})
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertTrue(d, "Soru dönmedi, test anlamsız olur")
        return d

    def test_web_anahtari_almaz(self):
        for q in self._sorular(self.WEB):
            self.assertNotIn("correct_answer", q)
            self.assertNotIn("explanation_tr", q)
            self.assertTrue(q.get("options"), "Şıklar düşmemeli")

    def test_eski_mobil_anahtari_almaya_devam_eder(self):
        """2.3.1 çevrimdışı puanlaması buna bağlı; kesilirse her cevap yanlış sayılır."""
        for q in self._sorular(self.ESKI_MOBIL)[:5]:
            self.assertIn("correct_answer", q)

    def test_basliksiz_istek_eski_davranisi_alir(self):
        for q in self._sorular()[:5]:
            self.assertIn("correct_answer", q)

    def test_yeni_mobil_surumu_anahtari_almaz(self):
        for q in self._sorular(self.YENI_MOBIL)[:5]:
            self.assertNotIn("correct_answer", q)

    def test_yayindaki_mobil_surumu_anahtari_almaya_devam_eder(self):
        """Mobil 2.3.7 artık `X-Client-Version` GÖNDERİYOR (eskiden hiç başlık yoktu).

        Başlığın gelmeye başlaması tek başına davranışı değiştirmemeli: 2.3.7 çevrimdışı
        sınav ve dinleme puanını hala kendi hesaplıyor. Eşiğin altındaki her sürüm
        anahtarı almaya devam eder; 2.4.0'a çıkmadan önce o bağımlılıklar kaldırılacak.
        """
        for surum in ("2.3.6", "2.3.7", "2.3.99"):
            d = self._sorular({"X-Client": "mobile", "X-Client-Version": surum})
            self.assertIn("correct_answer", d[0], f"{surum} anahtarı almalı")

    def test_mobil_etiketi_web_gibi_davranmaz(self):
        """`X-Client: web` ayıklamayı açıyor; mobil etiketi bunu YAPMAMALI."""
        d = self._sorular({"X-Client": "mobile"})
        self.assertIn("correct_answer", d[0], "sürümsüz mobil etiketi eski davranışı almalı")

    def test_dinleme_listesi_web_icin_ayiklanir_ses_metni_kalir(self):
        r = self.client.get("/api/listening?university_id=general", headers=self.WEB)
        self.assertEqual(r.status_code, 200, r.text)
        parcalar = r.json()
        self.assertTrue(parcalar)
        for t in parcalar:
            self.assertIn("audio_script", t, "Ses metni düşerse parçaların çoğu sessiz kalır")
            for q in t.get("questions", []):
                self.assertNotIn("correct_answer", q)

    def test_dinleme_listesi_eski_mobile_eski_yaniti_verir(self):
        r = self.client.get("/api/listening?university_id=general", headers=self.ESKI_MOBIL)
        parcalar = r.json()
        self.assertTrue(parcalar)
        self.assertIn("correct_answer", parcalar[0]["questions"][0])

    def test_bozuk_surum_basligi_eski_davranisa_duser(self):
        """Güvenli taraf: tanınmayan sürüm anahtarı almaya devam eder."""
        for deger in ("", "abc", "v2", "2.x.1"):
            d = self._sorular({"X-Client-Version": deger})
            self.assertIn("correct_answer", d[0],
                          f"'{deger}' sürümünde eski davranış korunmalı")

    def test_sunucu_puanlamasi_ayiklamadan_etkilenmiyor(self):
        """Ayıklama kopya üzerinde: sunucu kendi anahtarını kaybetmemeli."""
        import json as _json
        import uuid
        ad = f"sk_{uuid.uuid4().hex[:8]}"
        reg = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "email": f"{ad}@example.com", "username": ad,
            "password": "Parola123!", "full_name": "Test", "university_id": "general"})
        auth = {"Authorization": f"Bearer {reg.json()['token']}", "X-Client": "web"}
        sorular = _json.loads((BASE_DIR / "data" / "questions.json").read_text(encoding="utf-8"))
        q = next(x for x in sorular if x["university_id"] == "general")
        self.client.get("/api/questions?university_id=general", headers=auth)  # ayıklama çalışsın
        r = self.client.post("/api/exam/submit", json={
            "university_id": "general", "level": q["level"], "duration_seconds": 10,
            "answers": {q["id"]: q["correct_answer"]}}, headers=auth)
        self.assertEqual(r.json()["correct_count"], 1,
                         "Ayıklama global veriyi bozmuş olabilir")


class TestSeviyeTespitiSunucuda(unittest.TestCase):
    """Önerilen kur SUNUCUDA belirlenir; istemci istediği kuru dayatamaz."""

    WEB = {"X-Client": "web"}

    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.client = TestClient(app)
        import json as _json
        cls.sorular = _json.loads(
            (BASE_DIR / "data" / "questions.json").read_text(encoding="utf-8"))
        cls.kur_sorulari = {}
        for lvl in ("A1", "A2", "B1", "B2", "C1", "C2"):
            cls.kur_sorulari[lvl] = [
                q for q in cls.sorular
                if q["id"].startswith("q-orj-") and (q.get("level") or "").upper() == lvl
                and not q.get("passage") and len(q.get("options", [])) == 4
            ][:4]

    def setUp(self):
        import backend.security as sec
        sec.rate_limiter.reset()

    def _yanlis(self, q):
        return next(o["key"] for o in q["options"] if o["key"] != q["correct_answer"])

    def test_sorular_web_icin_anahtarsiz(self):
        r = self.client.get("/api/placement/questions", headers=self.WEB)
        self.assertEqual(r.status_code, 200, r.text)
        for lvl, liste in r.json()["questions"].items():
            for q in liste:
                self.assertNotIn("correct_answer", q, f"{lvl} kurunda anahtar sızıyor")
                self.assertEqual(len(q["options"]), 4)

    def test_sorular_basliksiz_istemciye_eski_yaniti_verir(self):
        r = self.client.get("/api/placement/questions")
        ilk = next(iter(r.json()["questions"].values()))
        self.assertIn("correct_answer", ilk[0])

    def test_tek_cevap_ucu_dogruluk_soyluyor(self):
        q = self.kur_sorulari["A1"][0]
        r = self.client.post("/api/placement/answer",
                             json={"question_id": q["id"], "chosen_answer": q["correct_answer"]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["is_correct"])
        r2 = self.client.post("/api/placement/answer",
                              json={"question_id": q["id"], "chosen_answer": self._yanlis(q)})
        self.assertFalse(r2.json()["is_correct"])

    def test_tek_cevap_ucu_giris_istemiyor(self):
        """Seviye tespiti girişten ÖNCE çözülüyor; uç anonim kalmalı."""
        q = self.kur_sorulari["A1"][0]
        r = self.client.post("/api/placement/answer",
                             json={"question_id": q["id"], "chosen_answer": "A"})
        self.assertEqual(r.status_code, 200)

    def test_hepsi_yanlis_A1_onerir(self):
        cevaplar = {q["id"]: self._yanlis(q) for q in self.kur_sorulari["A1"]}
        r = self.client.post("/api/placement/submit", json={"answers": cevaplar})
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertEqual(d["level"], "A1")
        self.assertIsNone(d["mastered"])

    def test_A1_gecilirse_A2_onerilir(self):
        cevaplar = {q["id"]: q["correct_answer"] for q in self.kur_sorulari["A1"][:3]}
        cevaplar[self.kur_sorulari["A1"][3]["id"]] = self._yanlis(self.kur_sorulari["A1"][3])
        r = self.client.post("/api/placement/submit", json={"answers": cevaplar})
        d = r.json()
        self.assertEqual(d["mastered"], "A1")
        self.assertEqual(d["level"], "A2")

    def test_hepsi_dogru_C2_onerilir(self):
        cevaplar = {}
        for lvl in ("A1", "A2", "B1", "B2", "C1", "C2"):
            for q in self.kur_sorulari[lvl]:
                cevaplar[q["id"]] = q["correct_answer"]
        d = self.client.post("/api/placement/submit", json={"answers": cevaplar}).json()
        self.assertEqual(d["mastered"], "C2")
        self.assertEqual(d["level"], "C2", "C2 geçilince öneri yine C2 olmalı")

    def test_iki_dogru_gecmez(self):
        """Geçme eşiği 3; 2 doğru kuru geçirmemeli."""
        sorular = self.kur_sorulari["A1"]
        cevaplar = {sorular[0]["id"]: sorular[0]["correct_answer"],
                    sorular[1]["id"]: sorular[1]["correct_answer"],
                    sorular[2]["id"]: self._yanlis(sorular[2]),
                    sorular[3]["id"]: self._yanlis(sorular[3])}
        d = self.client.post("/api/placement/submit", json={"answers": cevaplar}).json()
        self.assertIsNone(d["mastered"])
        self.assertEqual(d["level"], "A1")

    def test_istemci_kur_dayatamaz(self):
        """Gövdeye level konsa bile sunucu kendi hesabını kullanır."""
        cevaplar = {q["id"]: self._yanlis(q) for q in self.kur_sorulari["A1"]}
        d = self.client.post("/api/placement/submit",
                             json={"answers": cevaplar, "level": "C2", "mastered": "C1"}).json()
        self.assertEqual(d["level"], "A1")
        self.assertIsNone(d["mastered"])

    def test_taninmayan_cevaplar_reddedilir(self):
        r = self.client.post("/api/placement/submit", json={"answers": {"uydurma-id": "A"}})
        self.assertEqual(r.status_code, 400)

    def test_giris_varsa_hesaba_yaziliyor(self):
        import uuid
        ad = f"sv_{uuid.uuid4().hex[:8]}"
        reg = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "email": f"{ad}@example.com", "username": ad,
            "password": "Parola123!", "full_name": "Test", "university_id": "general"})
        auth = {"Authorization": f"Bearer {reg.json()['token']}"}
        cevaplar = {q["id"]: q["correct_answer"] for q in self.kur_sorulari["A1"][:3]}
        d = self.client.post("/api/placement/submit", json={"answers": cevaplar}, headers=auth).json()
        self.assertTrue(d["saved"], "Oturum varsa sonuç hesaba yazılmalı")
        self.assertEqual(d["level"], "A2")


class TestKonuYoluSinirlari(unittest.TestCase):
    """Konu Yolu puanlaması HÂLÂ istemcide; sunucu yalnızca üst sınırı daraltıyor.

    Alıştırmalar tarayıcıda/mobilde üretildiği için (path.js buildExercises,
    lesson_engine.dart) sunucu hiç görmediği bir alıştırmayı puanlayamaz. Tam çözüm
    üretimin sunucuya taşınması. Bu testler şimdilik sınırın yerinde olduğunu kilitler.
    """

    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.client = TestClient(app)

    def setUp(self):
        import backend.security as sec
        sec.rate_limiter.reset()

    def _kayit(self):
        import uuid
        ad = f"ky_{uuid.uuid4().hex[:8]}"
        reg = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "email": f"{ad}@example.com", "username": ad,
            "password": "Parola123!", "full_name": "Test", "university_id": "general"})
        self.assertEqual(reg.status_code, 200, reg.text)
        return {"Authorization": f"Bearer {reg.json()['token']}"}

    def test_gercekci_olmayan_soru_sayisi_reddedilir(self):
        """Eskiden 60'a kadar serbestti; hiçbir üretici bu kadar alıştırma üretmiyor."""
        auth = self._kayit()
        r = self.client.post("/api/path/result",
                             json={"node_id": "a1-u1-t1", "correct": 60, "total": 60},
                             headers=auth)
        self.assertEqual(r.status_code, 422, "60 alıştırmalık ders yok, reddedilmeli")

    def test_ust_sinir_her_iki_uretici_icin_yeterli(self):
        """Web en çok 17, mobil de aynı yapıda; 18 sınırı meşru gönderimi engellememeli."""
        from backend.app import PATH_AZAMI_ALISTIRMA
        self.assertGreaterEqual(PATH_AZAMI_ALISTIRMA, 17)
        self.assertLessEqual(PATH_AZAMI_ALISTIRMA, 20)

    def test_sonuc_ucu_giris_istiyor(self):
        r = self.client.post("/api/path/result",
                             json={"node_id": "a1-u1-t1", "correct": 10, "total": 14})
        self.assertEqual(r.status_code, 401)


if __name__ == "__main__":
    unittest.main()
