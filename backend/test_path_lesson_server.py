"""Konu Yolu alıştırmaları SUNUCUDA üretilir ve puanlanır.

Eskiden alıştırmalar yalnızca tarayıcıda üretiliyordu (static/js/path.js
buildExercises); sunucu hiç görmediği bir alıştırmayı puanlayamadığı için
/api/path/result istemcinin bildirdiği doğru sayısını sorgusuz kabul ediyordu.
Bu testler yeni akışı ve "istemci sonucu uyduramaz" güvencesini kilitler.

Mobil 2.3.1 kendi üreticisini kullanmaya devam eder ve eski /api/path/result
yolundan gönderir; o yol bilerek korunuyor.
"""

import json
import os
import random
import sys
import unittest
import uuid
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

TEST_DB_PATH = BASE_DIR / "backend" / "test_path_lesson_server.db"
os.environ.setdefault("PREPMASTER_DB_PATH", str(TEST_DB_PATH))
os.environ.setdefault("SECRET_KEY", "path_lesson_suite_secret_key_2026")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app import app  # noqa: E402
import backend.database as db  # noqa: E402
import backend.security as sec  # noqa: E402
import backend.lesson_exercises as lx  # noqa: E402

PATH_JS = (BASE_DIR / "static" / "js" / "path.js").read_text(encoding="utf-8")


def _ilk_konu():
    d = json.loads((BASE_DIR / "data" / "lessons.json").read_text(encoding="utf-8"))

    def gez(o):
        if isinstance(o, dict):
            if "vocab" in o and "quiz" in o:
                return o
            for v in o.values():
                r = gez(v)
                if r:
                    return r
        if isinstance(o, list):
            for v in o:
                r = gez(v)
                if r:
                    return r
        return None
    return gez(d)


KONU = _ilk_konu()


class TestUretici(unittest.TestCase):
    """Python üreticisi path.js'teki sırayı birebir vermeli."""

    def setUp(self):
        self.bundle = {"kind": "topic", "level": "A1", "topics": [KONU]}

    def test_tek_konu_sirasi(self):
        ex = lx.build_exercises(self.bundle, tts=True, rnd=random.Random(1))
        self.assertEqual(
            [e["type"] for e in ex],
            ["choice", "choice", "choice", "match", "listen", "order", "quiz", "quiz",
             "choice", "dialogue", "type", "order", "quiz", "quiz"])

    def test_tts_yoksa_listen_yerine_choice(self):
        ex = lx.build_exercises(self.bundle, tts=False, rnd=random.Random(1))
        self.assertNotIn("listen", [e["type"] for e in ex])

    def test_anahtarlar_sirali_ve_tekil(self):
        ex = lx.build_exercises(self.bundle, rnd=random.Random(2))
        self.assertEqual([e["key"] for e in ex], list(range(len(ex))))

    def test_public_kopyada_cevap_yok(self):
        for e in lx.build_exercises(self.bundle, rnd=random.Random(3)):
            p = lx.public_exercise(e)
            for alan in lx.ANSWER_FIELDS:
                self.assertNotIn(alan, p, f"{e['type']} içinde {alan} sızıyor")
            self.assertIn("key", p)
            self.assertIn("type", p)

    def test_public_kopya_kaynagi_bozmaz(self):
        ex = lx.build_exercises(self.bundle, rnd=random.Random(4))
        [lx.public_exercise(e) for e in ex]
        self.assertIn("answer", next(e for e in ex if e["type"] == "choice"))


class TestPuanlama(unittest.TestCase):
    """path.js:587 checkAnswer ile aynı kurallar."""

    @classmethod
    def setUpClass(cls):
        cls.ex = lx.build_exercises({"kind": "topic", "level": "A1", "topics": [KONU]},
                                    rnd=random.Random(7))

    def _tip(self, t):
        return next(e for e in self.ex if e["type"] == t)

    def test_choice(self):
        e = self._tip("choice")
        self.assertTrue(lx.grade(e, e["answer"])["is_correct"])
        self.assertFalse(lx.grade(e, "yanlış")["is_correct"])

    def test_quiz_indeks(self):
        e = self._tip("quiz")
        self.assertTrue(lx.grade(e, e["answer"])["is_correct"])
        self.assertTrue(lx.grade(e, str(e["answer"]))["is_correct"], "metin indeks de kabul edilmeli")
        self.assertFalse(lx.grade(e, (e["answer"] + 1) % 4)["is_correct"])

    def test_order_token_sirasi(self):
        e = self._tip("order")
        kalan = {t["id"]: t["w"] for t in e["tokens"]}
        dogru = []
        for w in e["answer"].split():
            for k, v in list(kalan.items()):
                if v == w:
                    dogru.append(k)
                    del kalan[k]
                    break
        self.assertTrue(lx.grade(e, dogru)["is_correct"])
        self.assertFalse(lx.grade(e, list(reversed(dogru)))["is_correct"])
        self.assertFalse(lx.grade(e, [])["is_correct"])

    def test_type_yazim_toleransi(self):
        e = self._tip("type")
        dogru = e["answer"]
        self.assertTrue(lx.grade(e, dogru)["is_correct"])
        self.assertTrue(lx.grade(e, "  " + dogru.upper() + " ")["is_correct"])
        if len(lx.normalize(dogru)) >= 5:
            bir_harf = dogru[:-1] + "x"
            s = lx.grade(e, bir_harf)
            self.assertTrue(s["is_correct"] and s["typo"], "1 harf hatası yazım hatası sayılmalı")
        self.assertFalse(lx.grade(e, "tamamen baska")["is_correct"])

    def test_match_iska_sayisi(self):
        e = self._tip("match")
        self.assertTrue(lx.grade(e, 0)["is_correct"])
        self.assertTrue(lx.grade(e, 1)["is_correct"])
        self.assertFalse(lx.grade(e, 2)["is_correct"])

    def test_bos_cevap_yanlis(self):
        for t in ("choice", "type", "order"):
            self.assertFalse(lx.grade(self._tip(t), None)["is_correct"])


class TestUclar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.client = TestClient(app)

    def setUp(self):
        sec.rate_limiter.reset()

    def _kayit(self, uid_de=False):
        ad = f"ky_{uuid.uuid4().hex[:8]}"
        r = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "email": f"{ad}@example.com", "username": ad,
            "password": "Parola123!", "full_name": "Test", "university_id": "general"})
        self.assertEqual(r.status_code, 200, r.text)
        auth = {"Authorization": f"Bearer {r.json()['token']}"}
        return (auth, r.json()["user"]["id"]) if uid_de else auth

    def _ilk_ders(self, auth):
        genel = self.client.get("/api/path/overview", headers=auth).json()
        gecerli = genel.get("current_topic")
        if isinstance(gecerli, dict):
            gecerli = gecerli.get("id")
        if gecerli:
            return gecerli
        for u in genel.get("units", []):
            for t in u.get("topics", []):
                if t.get("status") != "locked" and t.get("unlocked") is not False:
                    return t["id"]
        self.fail("Açık ders bulunamadı; overview biçimi değişmiş olabilir.")

    def _basla(self, auth, node_id):
        r = self.client.post("/api/path/lesson/start",
                             json={"node_id": node_id, "tts": True}, headers=auth)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_giris_istiyor(self):
        r = self.client.post("/api/path/lesson/start", json={"node_id": "a1-u1-t1"})
        self.assertEqual(r.status_code, 401)

    def test_kilitli_ders_reddedilir(self):
        auth = self._kayit()
        r = self.client.post("/api/path/lesson/start",
                             json={"node_id": "c2-u1-t1"}, headers=auth)
        self.assertIn(r.status_code, (403, 404))

    def test_baslatinca_cevapsiz_alistirma_doner(self):
        auth = self._kayit()
        d = self._basla(auth, self._ilk_ders(auth))
        self.assertTrue(d["session_id"])
        self.assertGreaterEqual(d["total"], 10)
        for e in d["exercises"]:
            for alan in lx.ANSWER_FIELDS:
                self.assertNotIn(alan, e, f"{e['type']} içinde {alan} sızıyor")

    def _dogru_cevap(self, ham_ex):
        """Saklanan (cevaplı) alıştırmadan doğru cevabı üretir.

        Şıkları tek tek denemek İLK YANLIŞ işaretlerdi; bu yüzden test cevabı
        veritabanındaki oturumdan okuyor.
        """
        t = ham_ex["type"]
        if t == "match":
            return 0
        if t == "order":
            kalan = {tok["id"]: tok["w"] for tok in ham_ex["tokens"]}
            sira = []
            for w in ham_ex["answer"].split():
                for k, v in list(kalan.items()):
                    if v == w:
                        sira.append(k)
                        del kalan[k]
                        break
            return sira
        return ham_ex["answer"]

    def _hepsini_dogru_cevapla(self, auth, uid, oturum):
        ham = db.get_path_session(oturum, uid)["exercises"]
        for e in ham:
            self.client.post("/api/path/lesson/answer",
                             json={"session_id": oturum, "key": e["key"],
                                   "chosen": self._dogru_cevap(e)}, headers=auth)
        return len(ham)

    def test_hepsi_dogru_tam_puan(self):
        auth, uid = self._kayit(uid_de=True)
        d = self._basla(auth, self._ilk_ders(auth))
        toplam = self._hepsini_dogru_cevapla(auth, uid, d["session_id"])
        b = self.client.post("/api/path/lesson/finish",
                             json={"session_id": d["session_id"]}, headers=auth).json()
        self.assertEqual(b["total"], toplam)
        self.assertEqual(b["correct"], toplam, "Hepsi doğruysa tam puan olmalı")
        self.assertEqual(b["percent"], 100)

    def _dersi_bitir(self, auth, uid, node_id):
        d = self._basla(auth, node_id)
        self._hepsini_dogru_cevapla(auth, uid, d["session_id"])
        return self.client.post("/api/path/lesson/finish",
                                json={"session_id": d["session_id"]}, headers=auth).json()

    def test_overview_lig_xp_ozetini_tasiyor(self):
        """Konu Yolu ekranı iki XP sayısını yan yana gösteriyor; ikincisi için ayrı istek atmasın."""
        auth = self._kayit()
        ov = self.client.get("/api/path/overview", headers=auth).json()
        self.assertIn("xp", ov)
        for alan in ("total", "week", "today", "daily_cap"):
            self.assertIn(alan, ov["xp"], alan)
        self.assertEqual(ov["xp"]["week"], 0, "yeni kullanıcıda lig XP'si sıfır")

    def test_ders_xp_si_ile_lig_xp_si_tekrarda_ayrisiyor(self):
        """Aynı ders tekrar çözülünce yola TAM XP yazılır, lige az XP.

        Ekrandaki iki sayının neden farklılaştığı buradan geliyor; biri değişirse
        bu test neyin kaydığını söyler. Kural `award_lesson_xp` içinde.
        """
        auth, uid = self._kayit(uid_de=True)
        node = self._ilk_ders(auth)

        ilk = self._dersi_bitir(auth, uid, node)
        self.assertEqual(ilk["league_xp"], ilk["xp_gained"],
                         "İlk bitirişte iki sayı aynı olmalı")
        yol_ilk = ilk["xp_total"]
        lig_ilk = self.client.get("/api/path/overview", headers=auth).json()["xp"]["week"]
        self.assertEqual(lig_ilk, ilk["league_xp"])

        tekrar = self._dersi_bitir(auth, uid, node)
        self.assertGreater(tekrar["xp_total"], yol_ilk, "Yol XP'si tekrarda da artar")
        self.assertLess(tekrar["league_xp"], tekrar["xp_gained"],
                        "Lige yazılan XP tekrarda daha az olmalı")
        lig_tekrar = self.client.get("/api/path/overview", headers=auth).json()["xp"]["week"]
        self.assertEqual(lig_tekrar - lig_ilk, tekrar["league_xp"])

        # Asıl kusur buydu: iki sayı artık AYNI değil ve fark ekranda açıklanıyor.
        self.assertNotEqual(tekrar["xp_total"], lig_tekrar)

    def test_ilk_yanlis_sayilir_ikinci_deneme_kurtarmaz(self):
        auth, uid = self._kayit(uid_de=True)
        d = self._basla(auth, self._ilk_ders(auth))
        oturum = d["session_id"]
        hedef = next(x for x in d["exercises"] if x["type"] == "choice")
        self.client.post("/api/path/lesson/answer",
                         json={"session_id": oturum, "key": hedef["key"],
                               "chosen": "kesinlikle yanlış"}, headers=auth)
        toplam = self._hepsini_dogru_cevapla(auth, uid, oturum)
        b = self.client.post("/api/path/lesson/finish",
                             json={"session_id": oturum}, headers=auth).json()
        self.assertEqual(b["correct"], toplam - 1,
                         "İlk yanlış kalıcı olmalı; ikinci deneme puanı kurtarmamalı")

    def test_hic_cevaplamadan_bitirmek_sifir_verir(self):
        """İstemci artık sonucu uyduramıyor: hiç cevap yoksa hepsi yanlış."""
        auth = self._kayit()
        d = self._basla(auth, self._ilk_ders(auth))
        bitir = self.client.post("/api/path/lesson/finish",
                                 json={"session_id": d["session_id"]}, headers=auth).json()
        self.assertEqual(bitir["correct"], 0)
        self.assertEqual(bitir["percent"], 0)

    def test_oturum_baskasina_ait_degil(self):
        a = self._kayit()
        b = self._kayit()
        d = self._basla(a, self._ilk_ders(a))
        r = self.client.post("/api/path/lesson/finish",
                             json={"session_id": d["session_id"]}, headers=b)
        self.assertEqual(r.status_code, 404, "Başkasının oturumu görülmemeli")

    def test_ayni_oturum_iki_kez_bitirilemez(self):
        auth = self._kayit()
        d = self._basla(auth, self._ilk_ders(auth))
        self.client.post("/api/path/lesson/finish", json={"session_id": d["session_id"]}, headers=auth)
        r = self.client.post("/api/path/lesson/finish", json={"session_id": d["session_id"]}, headers=auth)
        self.assertEqual(r.status_code, 409)

    def test_bilinmeyen_oturum_404(self):
        auth = self._kayit()
        r = self.client.post("/api/path/lesson/finish",
                             json={"session_id": str(uuid.uuid4())}, headers=auth)
        self.assertEqual(r.status_code, 404)

    def test_eski_result_ucu_mobil_icin_duruyor(self):
        """Mobil 2.3.1 kendi üreticisini kullanıyor; eski yol kapatılmamalı."""
        auth = self._kayit()
        node = self._ilk_ders(auth)
        r = self.client.post("/api/path/result",
                             json={"node_id": node, "correct": 10, "total": 14}, headers=auth)
        self.assertEqual(r.status_code, 200, r.text)


class TestIstemciArtikPuanlamiyor(unittest.TestCase):
    """path.js'te yerel puanlama kalmamalı."""

    def test_checkanswer_sunucuya_soruyor(self):
        self.assertIn("/api/path/lesson/answer", PATH_JS)
        self.assertIn("/api/path/lesson/finish", PATH_JS)

    def test_yerel_karsilastirmalar_kalkti(self):
        for kalip in ("L.selection === ex.answer", "Number(L.selection) === ex.answer",
                      "norm(built) === norm(ex.answer)"):
            self.assertNotIn(kalip, PATH_JS, f"İstemcide hâlâ yerel puanlama var: {kalip}")

    def test_alistirmalar_sunucudan_aliniyor(self):
        self.assertIn("/api/path/lesson/start", PATH_JS)
        self.assertNotIn("const queue = buildExercises(bundle);", PATH_JS)


if __name__ == "__main__":
    unittest.main()
