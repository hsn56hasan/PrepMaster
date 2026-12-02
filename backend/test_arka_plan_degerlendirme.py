"""
ARKA PLAN YAZMA DEĞERLENDİRMESİ.

EVREN çağrısı 38-60 saniye sürüyor (ölçüm notu: backend/evren.py). Bu süre isteğin içinde
bekleniyordu ve iki somut zarar veriyordu:
  1. Webde öğrenci bir dakika donmuş ekrana bakıyordu.
  2. Mobil istemci isteği 5 saniyede kesiyordu, yani EVREN sonucuna ASLA ulaşamıyordu; sunucu işi
     tamamladığı için günlük hak da harcanmış oluyordu.

Artık kural tabanlı puan hemen dönüyor, EVREN işi arka planda sürüyor ve sonuç
/api/writing/evaluation/{id} ile soruluyor. Bu dosya o akışın BUGÜN KORUMASIZ olan taraflarını
kilitler. EVREN'in kendi sözleşmesi (puanlar, CEFR, yanıt alanları) backend/test_evren.py'de.

Hiçbir test zamanlamaya bağlı değildir: `app.EVREN_ARKA_PLAN = False` ile iş isteğin İÇİNDE
sırayla koşar. Gerçek iş parçacığı yalnızca üretimde devreye girer.

DOSYA ADI: alfabetik olarak test_adversarial_3ds.py'den SONRA gelmeli, çünkü o dosya
PREPMASTER_DB_PATH'i sert atıyor ve tüm paket onun veritabanını paylaşıyor. Bu yüzden burada
.db dosyası SİLİNMEZ; setUp tabloları DELETE ile boşaltır.
"""
import json
import os
import sys
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

TEST_DB_PATH = BASE_DIR / "backend" / "test_arka_plan_degerlendirme.db"
os.environ.setdefault("PREPMASTER_DB_PATH", str(TEST_DB_PATH))
os.environ.setdefault("SECRET_KEY", "arka_plan_suite_secret_key_2026_abcdef")

from fastapi.testclient import TestClient  # noqa: E402

import backend.admin_db as admin_db  # noqa: E402
import backend.app as app_module  # noqa: E402
import backend.database as db  # noqa: E402
import backend.monitoring as mon  # noqa: E402
import backend.security as sec  # noqa: E402
import evren  # noqa: E402

GECERLI = {
    "task_achievement_score": 20, "coherence_cohesion_score": 18,
    "lexical_resource_score": 17, "grammatical_range_score": 19,
    "estimated_cefr": "C1", "strengths_tr": ["Tez cümlesi açık."],
    "improvements_tr": ["Örnekleri çeşitlendir.", "Sonucu genişlet."],
}
ESSAY = ("Online education has reshaped the way students approach academic learning. " * 10).strip()
SORGULAYAN = {"X-Client-Features": "writing-poll"}


class _Temel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        mon.init_monitoring_tables()
        cls.client = TestClient(app_module.app)

    def setUp(self):
        sec.rate_limiter.reset()
        conn = db.get_db()
        with conn:
            conn.execute("DELETE FROM writing_evaluations")
        conn.close()
        self._eski_sohbet = evren.sohbet
        self._eski_anahtar = os.environ.get("EVREN_API_KEY")
        self._eski_arka = app_module.EVREN_ARKA_PLAN
        self._eski_aktif = app_module._evren_aktif
        app_module.EVREN_ARKA_PLAN = False
        os.environ["EVREN_API_KEY"] = "test_anahtari"
        evren.sohbet = lambda *a, **k: json.dumps(GECERLI)
        # Testler HİÇBİR koşulda yönetici e-postası tetiklemesin: e-posta yapılandırılmış bir
        # makinede gerçekten gönderilir ve monitoring'in günlük uyarı sayacını da kirletir.
        self._eski_uyari = app_module._alert_admin
        app_module._alert_admin = lambda *a, **k: None

    def tearDown(self):
        evren.sohbet = self._eski_sohbet
        app_module.EVREN_ARKA_PLAN = self._eski_arka
        app_module._evren_aktif = self._eski_aktif
        app_module._alert_admin = self._eski_uyari
        if self._eski_anahtar is None:
            os.environ.pop("EVREN_API_KEY", None)
        else:
            os.environ["EVREN_API_KEY"] = self._eski_anahtar

    def _kayit(self):
        ad = f"ap_{uuid.uuid4().hex[:8]}"
        r = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "email": f"{ad}@example.com", "username": ad,
            "password": "Parola123!", "full_name": "Test", "university_id": "general"})
        self.assertEqual(r.status_code, 200, r.text)
        return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]["id"]

    def _degerlendir(self, auth, essay=ESSAY, sorgulayan=True):
        h = dict(auth)
        if sorgulayan:
            h.update(SORGULAYAN)
        r = self.client.post("/api/writing/evaluate", headers=h,
                             json={"essay": essay, "level": "B2", "university_id": "general"})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def _satir_sayisi(self, uid=None):
        conn = db.get_db()
        if uid is None:
            n = conn.execute("SELECT COUNT(*) FROM writing_evaluations").fetchone()[0]
        else:
            n = conn.execute("SELECT COUNT(*) FROM writing_evaluations WHERE user_id = ?",
                             (uid,)).fetchone()[0]
        conn.close()
        return n


class TestSatirAcilmasi(_Temel):
    def test_kisa_metinde_satir_acilmaz(self):
        """30 kelimenin altında EVREN hiç çağrılmıyor; satır da açılmamalı.
        Ayrıca kısa metin yolu farklı alanlar döndürüyor (feedback_summary_tr var,
        avg_sentence_length yok); satır açmamak durum ucunu TEK BİÇİMLİ tutuyor."""
        auth, uid = self._kayit()
        d = self._degerlendir(auth, essay="Short essay here.")
        self.assertIsNone(d["evaluation_id"])
        self.assertFalse(d["evren_pending"])
        self.assertEqual(self._satir_sayisi(uid), 0)

    def test_anahtar_yokken_satir_yine_acilir_ama_is_baslamaz(self):
        """Satır, EVREN işi başlamasa bile açılır: tam deneme sınavı yazma puanını BU KAYITTAN
        okuyor (bkz. /api/exam/full/submit). Kimlik verilmezse o bölüm hiç puanlanmazdı."""
        os.environ.pop("EVREN_API_KEY", None)
        auth, uid = self._kayit()
        d = self._degerlendir(auth)
        self.assertTrue(d["evaluation_id"])
        self.assertFalse(d["evren_pending"])
        self.assertEqual(self._satir_sayisi(uid), 1)
        kayit = db.get_writing_evaluation(d["evaluation_id"], uid)
        self.assertEqual(kayit["status"], "done", "beklemeyecek satır 'pending' kalmamalı")
        self.assertEqual(kayit["scorer"], "rules")

    def test_sorgulamayan_istemci_icin_is_baslamaz_satir_acilir(self):
        auth, uid = self._kayit()
        d = self._degerlendir(auth, sorgulayan=False)
        self.assertTrue(d["evaluation_id"])
        self.assertFalse(d["evren_pending"])
        kayit = db.get_writing_evaluation(d["evaluation_id"], uid)
        self.assertEqual(kayit["status"], "done")

    def test_metin_satirda_saklanmiyor(self):
        """KVKK: static/kvkk.html kompozisyonun sunucuda saklanmadığını taahhüt ediyor.
        Tabloda metin sütunu olmamalı ve metnin kendisi satıra yazılmamalı."""
        auth, uid = self._kayit()
        d = self._degerlendir(auth)
        conn = db.get_db()
        sutunlar = [r[1] for r in conn.execute("PRAGMA table_info(writing_evaluations)").fetchall()]
        satir = conn.execute("SELECT * FROM writing_evaluations WHERE id = ?",
                             (d["evaluation_id"],)).fetchone()
        conn.close()
        for yasak in ("essay", "text", "metin", "content", "prompt"):
            self.assertNotIn(yasak, sutunlar, f"{yasak} sütunu olmamalı")
        ham = " ".join(str(v) for v in tuple(satir))
        self.assertNotIn("Online education has reshaped", ham, "kompozisyon metni satıra yazılmış")


class TestEszamanliSinir(_Temel):
    def test_yer_yoksa_is_baslatilmaz(self):
        """Geri basınç kuyrukta değil KABULDE: yer yoksa iş hiç başlamaz, öğrenci kural tabanlı
        puanını yine alır. (ThreadPoolExecutor kuyruğu sınırsız olduğu için o yol seçilmedi.)"""
        cagrildi = {"n": 0}

        def say(*a, **k):
            cagrildi["n"] += 1
            return json.dumps(GECERLI)
        evren.sohbet = say
        app_module._evren_aktif = app_module.EVREN_AZAMI_ESZAMANLI

        auth, uid = self._kayit()
        d = self._degerlendir(auth)
        self.assertFalse(d["evren_pending"])
        self.assertEqual(cagrildi["n"], 0, "sınır dolu iken EVREN'e gidilmemeli")
        self.assertEqual(d["scorer"], "rules")
        self.assertIn("overall_score", d, "öğrenci yine puan almalı")
        # Satır yine açılır ve 'done' olur: sınav puanı buradan okunuyor.
        self.assertTrue(d["evaluation_id"])
        self.assertEqual(db.get_writing_evaluation(d["evaluation_id"], uid)["status"], "done")

    def test_is_bitince_yer_birakiliyor(self):
        auth, _ = self._kayit()
        onceki = app_module.evren_aktif_is_sayisi()
        self._degerlendir(auth)
        self.assertEqual(app_module.evren_aktif_is_sayisi(), onceki,
                         "iş bittiğinde sayaç başlangıç değerine dönmeli")

    def test_isci_patlasa_bile_yer_birakiliyor(self):
        auth, _ = self._kayit()
        onceki = app_module.evren_aktif_is_sayisi()
        eski = app_module.finish_writing_evaluation
        app_module.finish_writing_evaluation = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk"))
        try:
            self._degerlendir(auth)
        finally:
            app_module.finish_writing_evaluation = eski
        self.assertEqual(app_module.evren_aktif_is_sayisi(), onceki,
                         "istisna halinde de sayaç sızdırmamalı")


class TestGunlukHak(_Temel):
    def test_hak_her_istekte_tam_bir_kez_harcanir(self):
        """Bekleyen bir değerlendirmenin varlığı hakkı ATLAMAZ. Bu bilinçli: harcanan hak
        karşılığında en az bir EVREN denemesi olsun diye idempotent koruma koymuyoruz ve
        başarısızlıkta iade yapmıyoruz (test_ai_quota.py de bu sözleşmeyi kilitliyor)."""
        auth, uid = self._kayit()
        # Elle bekleyen bir satır: iş sürüyormuş gibi.
        db.create_writing_evaluation("f" * 32, uid, {"overall_score": 50})
        d1 = self._degerlendir(auth)
        d2 = self._degerlendir(auth)
        self.assertEqual(d2["daily_quota"]["used"], d1["daily_quota"]["used"] + 1)

    def test_basarisiz_degerlendirmede_iade_yok(self):
        evren.sohbet = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("ag yok"))
        auth, _ = self._kayit()
        d = self._degerlendir(auth)
        self.assertEqual(d["daily_quota"]["used"], 1, "iade yapılmıyor: davranış bilinçli")
        s = self.client.get(f"/api/writing/evaluation/{d['evaluation_id']}", headers=auth).json()
        self.assertEqual(s["status"], "failed")
        self.assertEqual(s["daily_quota"]["used"], 1)

    def test_durum_ucu_hak_harcamaz(self):
        auth, _ = self._kayit()
        d = self._degerlendir(auth)
        once = d["daily_quota"]["used"]
        for _ in range(3):
            self.client.get(f"/api/writing/evaluation/{d['evaluation_id']}", headers=auth)
        sonra = self.client.get("/api/ai/quota", headers=auth).json()["writing"]["used"]
        self.assertEqual(sonra, once, "durum sorgusu hak harcamamalı")

    def test_durum_ucu_kalan_hakki_tazeliyor(self):
        """daily_quota result_json içinde taşınsaydı öğrenci saatler önceki sayıyı görürdü."""
        auth, _ = self._kayit()
        d = self._degerlendir(auth)
        self._degerlendir(auth)  # ikinci kompozisyon: hak arttı
        s = self.client.get(f"/api/writing/evaluation/{d['evaluation_id']}", headers=auth).json()
        self.assertEqual(s["daily_quota"]["used"], 2)


class TestHataGorunurlugu(_Temel):
    def test_isci_istisnasi_hata_kaydina_dusuyor(self):
        """Arka planda fırlatılan istisna @app.exception_handler(Exception) yolundan GEÇMEZ.
        Kaydedilmezse hiçbir yerde görünmez: ne hata kaydı, ne yönetici bildirimi, ne Railway logu."""
        conn = db.get_db()
        with conn:
            conn.execute("DELETE FROM error_events WHERE location = 'evren_isci'")
        conn.close()

        eski = app_module.finish_writing_evaluation
        app_module.finish_writing_evaluation = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk dolu"))
        try:
            auth, _ = self._kayit()
            d = self._degerlendir(auth)
        finally:
            app_module.finish_writing_evaluation = eski

        conn = db.get_db()
        satir = conn.execute(
            "SELECT kind, message FROM error_events WHERE location = 'evren_isci'").fetchone()
        conn.close()
        self.assertIsNotNone(satir, "işçi hatası error_events'e düşmeli")
        # kind 'server' olmalı: monitoring.ERROR_KINDS ('server','web','mobile') dışında bir değer
        # sessizce 'web'e çevrilir ve yönetici panelinde istemci hatası gibi görünürdü.
        self.assertEqual(satir[0], "server")

        # Öğrenci tarafı: puan yine duruyor, durum 'failed'.
        s = self.client.get(f"/api/writing/evaluation/{d['evaluation_id']}", headers=auth).json()
        self.assertEqual(s["status"], "failed")
        self.assertIn("overall_score", s)

    def test_yonetici_sayaclari_geliyor(self):
        auth, _ = self._kayit()
        self._degerlendir(auth)
        eski_pw = app_module.ADMIN_PASSWORD
        app_module.ADMIN_PASSWORD = "ArkaPlanTestPass2026!x"
        try:
            t = self.client.post("/api/admin/login", json={
                "username": app_module.ADMIN_USERNAME, "password": app_module.ADMIN_PASSWORD})
            self.assertEqual(t.status_code, 200, t.text)
            h = {"Authorization": f"Bearer {t.json()['token']}"}
            s = self.client.get("/api/admin/overview", headers=h).json()["system"]
        finally:
            app_module.ADMIN_PASSWORD = eski_pw
        for alan in ("evren_pending", "evren_failed_24h", "evren_done_24h"):
            self.assertIn(alan, s, alan)
        self.assertGreaterEqual(s["evren_done_24h"], 1)


class TestDayaniklilik(_Temel):
    def test_acilista_yarim_isler_kapatiliyor(self):
        """Kompozisyon metni saklanmadığı için yarım kalan iş kurtarılamaz; sonsuza kadar
        'pending' kalmasın diye açılışta süpürülüyor."""
        auth, uid = self._kayit()
        db.create_writing_evaluation("a" * 32, uid, {"overall_score": 61})
        n = app_module.fail_pending_writing_evaluations()
        self.assertGreaterEqual(n, 1)
        kayit = db.get_writing_evaluation("a" * 32, uid)
        self.assertEqual(kayit["status"], "failed")
        # Satırdaki kural tabanlı puan DEĞİŞMEMELİ: öğrencinin puanı duruyor.
        self.assertEqual(kayit["result"]["overall_score"], 61)

    def _started_at_yaz(self, eval_id, saniye_once):
        """started_at'i "şu andan N saniye önce" olarak yazar. Sabit tarih KULLANILMAZ: 2020
        gibi bir tarihle eşik ne 150 ne 15000 ne de saat dilimi hatası yakalanır."""
        an = (datetime.now(timezone.utc) - timedelta(seconds=saniye_once)).strftime("%Y-%m-%d %H:%M:%S")
        conn = db.get_db()
        with conn:
            conn.execute("UPDATE writing_evaluations SET started_at = ? WHERE id = ?", (an, eval_id))
        conn.close()

    def test_bayatlik_esiginin_altinda_pending_kaliyor(self):
        """Eşiğin ALTI: iş hâlâ sürüyor sayılmalı. Bu test olmadan birim/işaret/saat dilimi
        hatası (örneğin UTC yerine yerel saat) her bekleyen satırı anında 'failed' yapar ve
        hiçbir test bunu görmez."""
        auth, uid = self._kayit()
        db.create_writing_evaluation("2" * 32, uid, {"overall_score": 70})
        self._started_at_yaz("2" * 32, app_module.EVREN_BAYATLIK_SN - 30)
        s = self.client.get(f"/api/writing/evaluation/{'2' * 32}", headers=auth).json()
        self.assertEqual(s["status"], "pending", "eşiğin altındaki iş sürüyor sayılmalı")

    def test_bayatlik_esiginin_ustunde_failed_oluyor(self):
        auth, uid = self._kayit()
        db.create_writing_evaluation("3" * 32, uid, {"overall_score": 70})
        self._started_at_yaz("3" * 32, app_module.EVREN_BAYATLIK_SN + 30)
        s = self.client.get(f"/api/writing/evaluation/{'3' * 32}", headers=auth).json()
        self.assertEqual(s["status"], "failed")
        self.assertEqual(s["overall_score"], 70, "kural tabanlı puan korunmalı")

    def test_acilis_supurmesi_uca_bagli(self):
        """fail_pending_writing_evaluations'ı DOĞRUDAN çağırmak yeterli değil: startup_event
        içindeki çağrı silinirse hiçbir test fark etmezdi. TestClient bağlam yöneticisiyle
        açılınca lifespan (ve dolayısıyla startup_event) gerçekten koşuyor."""
        auth, uid = self._kayit()
        db.create_writing_evaluation("4" * 32, uid, {"overall_score": 64})
        self.assertEqual(db.get_writing_evaluation("4" * 32, uid)["status"], "pending")
        with TestClient(app_module.app):
            pass
        kayit = db.get_writing_evaluation("4" * 32, uid)
        self.assertEqual(kayit["status"], "failed", "startup_event yarım işleri kapatmalı")
        self.assertEqual(kayit["result"]["overall_score"], 64, "puan değişmemeli")

    def test_bayat_pending_durum_ucunda_failed_olur(self):
        """Süreç çökerse süpürme çalışmaz; okuma anında yaş denetimi ikinci savunma hattı."""
        auth, uid = self._kayit()
        db.create_writing_evaluation("b" * 32, uid, {"overall_score": 55})
        conn = db.get_db()
        with conn:
            conn.execute("UPDATE writing_evaluations SET started_at = '2020-01-01 00:00:00' "
                         "WHERE id = ?", ("b" * 32,))
        conn.close()
        s = self.client.get(f"/api/writing/evaluation/{'b' * 32}", headers=auth).json()
        self.assertEqual(s["status"], "failed")
        self.assertEqual(s["overall_score"], 55)

    def test_satirlar_budaniyor(self):
        auth, uid = self._kayit()
        for i in range(14):
            db.create_writing_evaluation(f"{i:032x}", uid, {"overall_score": 60})
        db.prune_writing_evaluations(uid, keep=10)
        self.assertLessEqual(self._satir_sayisi(uid), 10)

    def test_hesap_silinince_degerlendirmeler_gidiyor(self):
        auth, uid = self._kayit()
        d = self._degerlendir(auth)
        self.assertEqual(self._satir_sayisi(uid), 1)
        admin_db.admin_delete_user_everywhere(uid)
        self.assertEqual(self._satir_sayisi(uid), 0)


class TestKullaniciBasinaSinir(_Temel):
    def test_kullanici_basina_eszamanli_bir_is(self):
        """Bir kullanıcı dört yuvanın hepsini tutup diğer öğrencileri açlıkta bırakmasın:
        onların hakkı harcanır ama EVREN işi hiç başlamazdı."""
        auth, uid = self._kayit()
        d1 = self._degerlendir(auth)
        self.assertTrue(d1["evren_pending"])
        # Bu satır elle 'pending' bırakılıyor: iş sürüyormuş gibi.
        db.create_writing_evaluation("5" * 32, uid, {"overall_score": 60})
        d2 = self._degerlendir(auth)
        self.assertFalse(d2["evren_pending"], "aynı kullanıcı için ikinci iş başlamamalı")
        self.assertTrue(d2["evaluation_id"], "satır yine açılmalı (sınav puanı buradan okunuyor)")

    def test_gunluk_tavan_dolunca_evren_cagrilmaz(self):
        cagrildi = {"n": 0}

        def say(*a, **k):
            cagrildi["n"] += 1
            return json.dumps(GECERLI)
        evren.sohbet = say
        eski = app_module.EVREN_GUNLUK_AZAMI
        app_module.EVREN_GUNLUK_AZAMI = 1
        try:
            auth1, _ = self._kayit()
            self._degerlendir(auth1)                   # tavanı doldurur (1 iş başladı)
            auth2, _ = self._kayit()
            d = self._degerlendir(auth2)
        finally:
            app_module.EVREN_GUNLUK_AZAMI = eski
            app_module._evren_tavan_uyarisi["gun"] = ""
        self.assertEqual(cagrildi["n"], 1, "tavan dolduktan sonra EVREN'e gidilmemeli")
        self.assertFalse(d["evren_pending"])
        self.assertEqual(d["scorer"], "rules")
        self.assertIn("overall_score", d, "öğrenci yine puan almalı")

    def test_tavan_sifirsa_kapali(self):
        eski = app_module.EVREN_GUNLUK_AZAMI
        app_module.EVREN_GUNLUK_AZAMI = 0
        try:
            auth, _ = self._kayit()
            d = self._degerlendir(auth)
        finally:
            app_module.EVREN_GUNLUK_AZAMI = eski
        self.assertTrue(d["evren_pending"], "0 tavanı kapatır, iş başlamalı")


class TestKisiselVeriListesi(_Temel):
    # Hesap silinirken kasten TUTULAN tablolar. Her biri hukuki ya da mali kayıt, ya da
    # e-posta/telefon anahtarıyla ayrı silinen geçici kayıt.
    # Hesap silinirken kasten TUTULAN tablolar ve gerçek gerekçeleri. Her gerekçe KODDA
    # doğrulanabilir olmalı; "siliniyor" diye yazıp silinmeyen bir tablo, denetimi yeşil
    # gösterip kişisel veriyi veritabanında bırakıyordu.
    MUAF = {
        "consent_log": "onay kanıtı: KVKK ispat yükümlülüğü",
        "paytr_orders": "mali kayıt (vergi/tüketici mevzuatı)",
        "university_purchases": "mali kayıt",
        "support_tickets": "destek yazışması kaydı",
        "student_otps": "e-posta anahtarıyla ayrıca siliniyor (admin_db.py içindeki demet)",
        # error_events SİLİNMEZ ama kişisel bağ koparılır: last_user_id NULL'a çekilir.
        "error_events": "arıza teşhisi için tutulur, last_user_id NULL'a çekilir",
    }
    # E-posta anahtarıyla silindiği söylenen tablolar GERÇEKTEN o demette olmalı.
    EPOSTA_ILE_SILINEN = ("student_otps",)

    def _user_id_tasiyan_tablolar(self):
        """Sütun adını birebir aramıyoruz: last_user_id, student_id gibi adlar elekten geçip
        tabloyu denetimden kaçırıyordu."""
        conn = db.get_db()
        tablolar = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]
        bulunan = set()
        for t in tablolar:
            sutunlar = [c[1] for c in conn.execute(f"PRAGMA table_info({t})").fetchall()]
            if any(s == "user_id" or s.endswith("_user_id") or s in ("uid", "student_id", "owner_id")
                   for s in sutunlar):
                bulunan.add(t)
        conn.close()
        return bulunan

    def test_user_id_tasiyan_her_tablo_bilincli_karara_bagli(self):
        """Yeni bir tablo eklendiğinde 'hesap silinince gitsin mi' sorusunu ZORLAR.
        admin_db.py'deki silme döngüsü listede olmayan tabloyu sessizce atlıyor; bu test o
        sessizliği bozuyor."""
        kararsiz = self._user_id_tasiyan_tablolar() - set(admin_db.USER_DATA_TABLES) - set(self.MUAF)
        self.assertEqual(kararsiz, set(),
                         "bu tablolar ya USER_DATA_TABLES'a ya da MUAF sözlüğüne girmeli")
        self.assertIn("writing_evaluations", admin_db.USER_DATA_TABLES)

    def test_muaf_gerekceleri_kodla_uyumlu(self):
        """MUAF'taki "e-posta anahtarıyla siliniyor" gerekçesi kodda gerçekten uygulanmalı.
        Bu gerekçe iki tablo için YANLIŞ yazılmıştı ve denetim onları onaylıyordu."""
        kaynak = (BASE_DIR / "backend" / "admin_db.py").read_text(encoding="utf-8")
        for tablo in self.EPOSTA_ILE_SILINEN:
            self.assertIn(f'"{tablo}"', kaynak, f"{tablo} admin_db.py'de hiç anılmıyor")
        # error_events'in kişisel bağı gerçekten koparılıyor mu: uçtan uca ölç.
        auth, uid = self._kayit()
        conn = db.get_db()
        with conn:
            conn.execute("INSERT INTO error_events (kind, message, fingerprint, last_user_id) "
                         "VALUES ('server', 'deneme', ?, ?)", (f"fp_{uid}", uid))
        conn.close()
        admin_db.admin_delete_user_everywhere(uid)
        conn = db.get_db()
        kalan = conn.execute("SELECT COUNT(*) FROM error_events WHERE last_user_id = ?",
                             (uid,)).fetchone()[0]
        conn.close()
        self.assertEqual(kalan, 0, "silinen öğrencinin kimliği hata kayıtlarında kalmamalı")

    def test_eposta_ve_odeme_oturumu_hesapla_birlikte_siliniyor(self):
        """İkisi de user_id taşıyor ve hiçbir yerde silinmiyordu: email_verifications e-posta
        adresini, payment_3ds_sessions kart sahibinin adını ve maskeli kart numarasını tutuyor."""
        auth, uid = self._kayit()
        conn = db.get_db()
        with conn:
            conn.execute("INSERT INTO email_verifications (user_id, email, token_hash, expires_at) "
                         "VALUES (?, ?, ?, ?)", (uid, f"u{uid}@example.com", "h", "2030-01-01"))
        conn.close()
        admin_db.admin_delete_user_everywhere(uid)
        conn = db.get_db()
        n = conn.execute("SELECT COUNT(*) FROM email_verifications WHERE user_id = ?",
                         (uid,)).fetchone()[0]
        conn.close()
        self.assertEqual(n, 0)
        self.assertIn("email_verifications", admin_db.USER_DATA_TABLES)
        self.assertIn("payment_3ds_sessions", admin_db.USER_DATA_TABLES)


class TestSatirDavranisi(_Temel):
    def test_gec_kalan_isci_failed_satiri_done_yapamaz(self):
        """Bayatlık ya da açılış süpürmesi bir satırı 'failed' yaptıktan SONRA işçi dönerse,
        öğrenciye bir kez "ulaşılamadı" dedikten sonra puanı sessizce değiştirmemeli."""
        auth, uid = self._kayit()
        db.create_writing_evaluation("c" * 32, uid, {"overall_score": 60})
        db.fail_writing_evaluation("c" * 32, "zaman asimi")
        yazildi = db.finish_writing_evaluation("c" * 32, {"overall_score": 90}, scorer="evren")
        self.assertFalse(yazildi, "'failed' satır 'done'a dönmemeli")
        kayit = db.get_writing_evaluation("c" * 32, uid)
        self.assertEqual(kayit["status"], "failed")
        self.assertEqual(kayit["result"]["overall_score"], 60)

    def test_budama_en_yeni_satiri_korur(self):
        """created_at saniye duyarlı: aynı saniyede açılan satırlarda rowid ikinci sıralama
        anahtarı olmazsa EN YENİ satır silinebilir."""
        auth, uid = self._kayit()
        kimlikler = [f"{i:032x}" for i in range(6)]
        for k in kimlikler:
            db.create_writing_evaluation(k, uid, {"overall_score": 60})
        db.prune_writing_evaluations(uid, keep=2)
        kalan = {k for k in kimlikler if db.get_writing_evaluation(k, uid)}
        self.assertEqual(self._satir_sayisi(uid), 2)
        self.assertIn(kimlikler[-1], kalan, "en son açılan satır silinmemeli")

    def test_degerlendirme_tek_kullanimlik(self):
        """Aynı yüksek puanlı değerlendirme her sınav denemesinde yeniden gönderilememeli."""
        auth, uid = self._kayit()
        db.create_writing_evaluation("d" * 32, uid, {"overall_score": 88}, status="done")
        ilk = db.consume_writing_evaluation("d" * 32, uid)
        self.assertIsNotNone(ilk)
        self.assertEqual(ilk["result"]["overall_score"], 88)
        self.assertIsNone(db.consume_writing_evaluation("d" * 32, uid), "ikinci kullanım olmamalı")
        # Durum ucundan okumaya devam edilebilir: tek kullanımlık olan SINAV puanlaması.
        s = self.client.get(f"/api/writing/evaluation/{'d' * 32}", headers=auth).json()
        self.assertEqual(s["overall_score"], 88)

    def test_baskasinin_degerlendirmesi_tuketilemez(self):
        _, uid1 = self._kayit()
        _, uid2 = self._kayit()
        db.create_writing_evaluation("e" * 32, uid1, {"overall_score": 70}, status="done")
        self.assertIsNone(db.consume_writing_evaluation("e" * 32, uid2))
        self.assertIsNotNone(db.consume_writing_evaluation("e" * 32, uid1))

    def test_bekleyen_satirin_durum_yaniti(self):
        """İki aşamalı sözleşmenin 'pending' hali: puan geliyor, durum pending, scorer rules."""
        auth, uid = self._kayit()
        db.create_writing_evaluation("1" * 32, uid, {
            "overall_score": 68, "task_achievement_score": 18, "coherence_cohesion_score": 17,
            "lexical_resource_score": 16, "grammatical_range_score": 17,
            "strengths_tr": ["a"], "improvements_tr": ["b"]})
        s = self.client.get(f"/api/writing/evaluation/{'1' * 32}", headers=auth).json()
        self.assertEqual(s["status"], "pending")
        self.assertTrue(s["evren_pending"])
        self.assertEqual(s["scorer"], "rules")
        self.assertEqual(s["overall_score"], 68)
        self.assertEqual(s["evaluation_id"], "1" * 32)
        self.assertIn("daily_quota", s)


class TestGercekIsParcacigi(_Temel):
    """Üretimdeki yol: EVREN_ARKA_PLAN=True ile iş AYRI bir daemon parçacığında koşar.
    Diğer testler işi istek içinde koşturuyor; bu sınıf gerçek parçacığı da bir kez sınar."""

    def _isler_bitene_kadar_bekle(self, azami_sn=10.0):
        import time
        son = time.monotonic() + azami_sn
        while time.monotonic() < son:
            if app_module.evren_aktif_is_sayisi() == 0:
                return True
            time.sleep(0.05)
        return False

    def test_gercek_parcacikta_sonuc_yaziliyor(self):
        app_module.EVREN_ARKA_PLAN = True
        auth, uid = self._kayit()
        d = self._degerlendir(auth)
        self.assertTrue(d["evren_pending"])
        self.assertTrue(self._isler_bitene_kadar_bekle(), "iş 10 saniyede bitmedi")
        kayit = db.get_writing_evaluation(d["evaluation_id"], uid)
        self.assertEqual(kayit["status"], "done")
        self.assertEqual(kayit["scorer"], "evren")
        self.assertEqual(kayit["result"]["overall_score"], 74)

    def test_gercek_parcacikta_sayac_sizmiyor(self):
        app_module.EVREN_ARKA_PLAN = True
        auth, _ = self._kayit()
        self._degerlendir(auth)
        self.assertTrue(self._isler_bitene_kadar_bekle())
        self.assertEqual(app_module.evren_aktif_is_sayisi(), 0)


class TestHizSiniri(_Temel):
    def test_durum_sorgusu_yazma_kovasini_tuketmiyor(self):
        """40-60 saniyelik bir işi 3 saniyede bir sormak ai_writing kovasında (10/60 sn) öğrenciyi
        kendi ekranında 429 yapardı; durum ucunun kendi kovası var."""
        auth, _ = self._kayit()
        d = self._degerlendir(auth)
        for i in range(15):
            r = self.client.get(f"/api/writing/evaluation/{d['evaluation_id']}", headers=auth)
            self.assertEqual(r.status_code, 200, f"{i}. sorguda {r.status_code}")

    def test_bozuk_kimlik_404(self):
        auth, _ = self._kayit()
        for bozuk in ("kisa", "../../etc/passwd", "ZZZZ" * 8, "a" * 200):
            r = self.client.get(f"/api/writing/evaluation/{bozuk}", headers=auth)
            self.assertIn(r.status_code, (404, 422), bozuk)


class TestIstemciDosyalari(_Temel):
    """Özellik tamamen istemcinin bildirdiği yeteneğe bağlı: `X-Client-Features: writing-poll`
    başlığı gitmezse sunucu EVREN işini HİÇ başlatmaz. Başlık tek tek iki JS dosyasında
    ekleniyor; biri düzenlerken düşürülürse ücretli EVREN tamamen devre dışı kalır, hata kaydı
    oluşmaz, yönetici sayacı artmaz ve bütün testler geçer. Bu yüzden dosya içeriği denetleniyor
    (projede bu desen var: test_tailwind_css.py, test_site_icons.py)."""

    def _oku(self, yol):
        return (BASE_DIR / yol).read_text(encoding="utf-8")

    def test_web_yazma_ekrani_yetenegi_bildiriyor(self):
        s = self._oku("static/js/writing_ai.js")
        self.assertIn("X-Client-Features", s)
        self.assertIn("writing-poll", s)
        self.assertIn("/api/writing/evaluation/", s, "durum ucu çağrılmıyor")

    def test_tam_deneme_kimligi_gonderiyor(self):
        s = self._oku("static/js/full_exam.js")
        self.assertIn("X-Client-Features", s)
        self.assertIn("writing-poll", s)
        self.assertIn("writing_evaluation_id", s, "sınav yazma puanı kimliği gönderilmiyor")
        self.assertIn("/api/writing/evaluation/", s, "sınav bitişinde durum sorulmuyor")

    def test_mobil_yetenegi_her_istege_ekliyor(self):
        s = self._oku("mobile/lib/services/auth_http.dart")
        self.assertIn("X-Client-Features", s)
        self.assertIn("writing-poll", s)
        self.assertIn("yazmaDegerlendirmeDurumu",
                      self._oku("mobile/lib/services/api_service.dart"))

    def test_surum_etiketleri_yukseltilmis(self):
        """?v= tek önbellek kırıcı: etiket yükselmezse tarayıcı eski dosyayı okur ve değişiklik
        öğrenciye hiç ulaşmaz."""
        s = self._oku("static/index.html")
        self.assertIn("writing_ai.js?v=2.3", s)
        self.assertIn("full_exam.js?v=1.1", s)
        self.assertIn("admin_panel.js?v=1.6", self._oku("static/admin.html"))


if __name__ == "__main__":
    unittest.main()
