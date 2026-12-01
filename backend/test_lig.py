"""
XP defteri ve haftalık lig (01.12.2026).
Ödüllü bir yarışma olduğu için: XP iki kez yazılamaz, günlük tavan var, telefonun bildirdiği sonuç
XP kazandırmaz, sıralama kurasız (eşitlikte önce ulaşan), ödül yönetici onayıyla açılır.
"""
import json
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

TEST_DB_PATH = BASE_DIR / "backend" / "test_lig.db"
os.environ.setdefault("PREPMASTER_DB_PATH", str(TEST_DB_PATH))
os.environ.setdefault("SECRET_KEY", "lig_suite_secret_key_2026_abcdefgh")

from fastapi.testclient import TestClient  # noqa: E402

import league  # noqa: E402
import backend.app as app_module  # noqa: E402
import backend.database as db  # noqa: E402
import backend.security as sec  # noqa: E402
from backend.admin_db import admin_delete_user_everywhere  # noqa: E402

TR = timezone(timedelta(hours=3))
# 2026-11-23 Pazartesi ... 2026-11-29 Pazar = 2026-W48
GECEN_HAFTA = datetime(2026, 11, 25, 12, 0, tzinfo=TR)
BU_HAFTA = datetime(2026, 12, 2, 12, 0, tzinfo=TR)


class LigTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        league.init_league_tables()
        cls.client = TestClient(app_module.app)
        cls.u = []
        for i in range(7):
            sec.rate_limiter.reset()
            name = f"lig{i}_{os.getpid()}"
            res = cls.client.post("/api/auth/register", json={
                "terms_accepted": True, "email": f"{name}@example.com", "username": name,
                "password": "Parola123!", "full_name": f"Lig Öğrenci {i}", "university_id": "itu",
            })
            assert res.status_code == 200, res.text
            cls.u.append({"id": res.json()["user"]["id"], "h": {"Authorization": f"Bearer {res.json()['token']}"}})
        token = sec.create_admin_token("admin")[0] if hasattr(sec, "create_admin_token") else None
        cls.admin_h = {"Authorization": f"Bearer {token}"} if token else None

    @classmethod
    def tearDownClass(cls):
        if Path(db.DB_PATH) == TEST_DB_PATH:
            for p in BASE_DIR.joinpath("backend").glob("test_lig.db*"):
                try:
                    p.unlink()
                except Exception:
                    pass

    def setUp(self):
        sec.rate_limiter.reset()
        conn = db.get_db()
        with conn:
            for t in ("xp_events", "league_members", "league_results", "league_weeks_settled"):
                conn.execute(f"DELETE FROM {t}")
            conn.execute("UPDATE users SET unlocked_universities = '[\"general\"]' WHERE id IN (%s)"
                         % ",".join(str(x["id"]) for x in self.u))
        conn.close()

    def katil(self, i, nick=None):
        r = self.client.post("/api/league/join", headers=self.u[i]["h"],
                             json={"nickname": nick or f"oyuncu{i}", "accept_terms": True})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    # ------------------------------------------------------------ XP defteri
    def test_ayni_kazanc_iki_kez_yazilmaz(self):
        uid = self.u[0]["id"]
        self.assertEqual(league.award_xp(uid, "task", "2026-12-02:vocab", 10, BU_HAFTA), 10)
        self.assertEqual(league.award_xp(uid, "task", "2026-12-02:vocab", 10, BU_HAFTA), 0)
        self.assertEqual(league.xp_summary(uid, BU_HAFTA)["week"], 10)

    def test_gunluk_tavan(self):
        uid = self.u[0]["id"]
        toplam = sum(league.award_xp(uid, "lesson", f"ders-{i}", 15, BU_HAFTA) for i in range(30))
        self.assertEqual(toplam, league.DAILY_XP_CAP)
        ertesi = BU_HAFTA + timedelta(days=1)
        self.assertEqual(league.award_xp(uid, "lesson", "ders-yarin", 15, ertesi), 15)

    def test_ders_tekrari_gunde_bir_kez_az_xp(self):
        uid = self.u[0]["id"]
        self.assertEqual(league.award_lesson_xp(uid, "a1-selam", 15, True, 3, BU_HAFTA), 15)
        self.assertEqual(league.award_lesson_xp(uid, "a1-selam", 15, False, 3, BU_HAFTA), league.REPEAT_LESSON_XP)
        self.assertEqual(league.award_lesson_xp(uid, "a1-selam", 15, False, 3, BU_HAFTA), 0)
        self.assertEqual(league.award_lesson_xp(uid, "a1-selam", 15, False, 3, BU_HAFTA + timedelta(days=1)),
                         league.REPEAT_LESSON_XP)
        # Yıldızsız (başarısız) deneme XP kazandırmaz.
        self.assertEqual(league.award_lesson_xp(uid, "a1-veda", 10, True, 0, BU_HAFTA), 0)

    def test_telefonun_bildirdigi_sonuc_lig_xp_kazandirmaz(self):
        node = app_module.lesson_path.topic_order["A1"][0]  # yeni öğrenci için açık ilk ders
        r = self.client.post("/api/path/result", headers=self.u[1]["h"], json={"node_id": node, "correct": 10, "total": 10})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertGreater(r.json()["xp_gained"], 0)  # ders ilerlemesi kaydedilir...
        self.assertEqual(league.xp_summary(self.u[1]["id"])["total"], 0)  # ...ama lig XP'si yazılmaz

    def _mobil_cevap(self, ex, dogru=True):
        """Mobil uygulamanın (lesson_screen.dart _chosenFor/_skipChosen) gönderdiği biçim."""
        t = ex["type"]
        if not dogru:
            return {"quiz": -1, "order": [], "match": 99}.get(t, "")
        if t == "quiz":
            return ex["answer"]
        if t == "order":
            kalan, ids = list(ex["tokens"]), []
            for w in ex["answer"].split():
                tok = next(k for k in kalan if k["w"] == w)
                kalan.remove(tok)
                ids.append(tok["id"])
            return ids
        if t == "match":
            return 0
        return ex["answer"]

    def test_mobil_biciminde_cozulen_ders_lig_xp_kazandirir(self):
        h = self.u[3]["h"]
        node = app_module.lesson_path.topic_order["A1"][0]
        bas = self.client.post("/api/path/lesson/start", headers=h, json={"node_id": node, "tts": True})
        self.assertEqual(bas.status_code, 200, bas.text)
        sid = bas.json()["session_id"]
        gizli = db.get_path_session(sid, self.u[3]["id"])["exercises"]
        for i, ex in enumerate(gizli):
            # İlk alıştırma mobilde "Atla"nır: sunucuya yanlış bildirilir, sonra yeniden doğru çözülür.
            if i == 0:
                r = self.client.post("/api/path/lesson/answer", headers=h,
                                     json={"session_id": sid, "key": ex["key"], "chosen": self._mobil_cevap(ex, False)})
                self.assertFalse(r.json()["is_correct"], ex["type"])
            r = self.client.post("/api/path/lesson/answer", headers=h,
                                 json={"session_id": sid, "key": ex["key"], "chosen": self._mobil_cevap(ex)})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertTrue(r.json()["is_correct"], ex["type"])
        son = self.client.post("/api/path/lesson/finish", headers=h, json={"session_id": sid}).json()
        self.assertEqual(son["correct"], len(gizli) - 1)  # atlanan alıştırma ilk denemede yanlış sayılır
        self.assertGreater(son["league_xp"], 0)
        self.assertEqual(league.xp_summary(self.u[3]["id"])["total"], son["league_xp"])

    # ------------------------------------------------------------ katılım
    def test_katilim_kosul_kabulu_ister(self):
        r = self.client.post("/api/league/join", headers=self.u[0]["h"], json={"nickname": "deneme", "accept_terms": False})
        self.assertEqual(r.status_code, 400)
        self.assertIn("koşullarını", r.json()["detail"])

    def test_girissiz_lig_yok(self):
        self.assertEqual(TestClient(app_module.app).get("/api/league").status_code, 401)

    def test_takma_ad_kurallari(self):
        for kotu in ("ab", "x" * 21, "ad soyad", "a@b.com", "tel5551234567", "<script>"):
            r = self.client.post("/api/league/join", headers=self.u[0]["h"], json={"nickname": kotu, "accept_terms": True})
            self.assertEqual(r.status_code, 400, kotu)
        self.katil(0, "Şampiyon_1")
        r = self.client.post("/api/league/join", headers=self.u[1]["h"], json={"nickname": "şampiyon_1", "accept_terms": True})
        self.assertEqual(r.status_code, 400)
        self.assertIn("kullanılıyor", r.json()["detail"])

    def test_katilim_onayi_kaydedilir(self):
        self.katil(2, "onayli")
        conn = db.get_db()
        row = conn.execute("SELECT doc_version, action FROM consent_log WHERE user_id = ? AND doc_key = 'lig_kosullari'",
                           (self.u[2]["id"],)).fetchone()
        conn.close()
        self.assertEqual((row["doc_version"], row["action"]), (league.TERMS_VERSION, "accepted"))

    def test_lig_ekrani_takma_ad_gosterir_kimlik_gostermez(self):
        self.katil(0)
        league.award_xp(self.u[0]["id"], "task", "x", 30)
        d = self.client.get("/api/league", headers=self.u[0]["h"]).json()
        self.assertTrue(d["joined"])
        self.assertEqual(d["league"], "itu")
        self.assertEqual(d["my_rank"], 1)
        self.assertEqual(d["leaderboard"][0], {"rank": 1, "nickname": "oyuncu0", "xp": 30, "me": True})
        metin = json.dumps(d, ensure_ascii=False)
        self.assertNotIn("example.com", metin)
        self.assertNotIn("Lig Öğrenci", metin)

    def test_ayrilan_siralamada_gorunmez(self):
        self.katil(0)
        league.award_xp(self.u[0]["id"], "task", "x", 30)
        self.client.post("/api/league/leave", headers=self.u[0]["h"])
        self.assertEqual(league.standings("itu", league.week_id(league.now_tr().date())), [])

    # ------------------------------------------------------------ sıralama ve kapanış
    def test_esitlikte_once_ulasan_onde(self):
        self.katil(0)
        self.katil(1)
        league.award_xp(self.u[1]["id"], "task", "a", 50, GECEN_HAFTA)
        league.award_xp(self.u[0]["id"], "task", "a", 50, GECEN_HAFTA + timedelta(hours=2))
        t = league.standings("itu", "2026-W48")
        self.assertEqual([r["user_id"] for r in t], [self.u[1]["id"], self.u[0]["id"]])

    def _gecen_hafta_ligi(self, oyuncu_sayisi):
        # Önce herkes katılır (katılım isteği kapanışı gerçek tarihle tetikler), sonra geçen haftaya XP yazılır.
        for i in range(oyuncu_sayisi):
            self.katil(i)
        for i in range(oyuncu_sayisi):
            league.award_xp(self.u[i]["id"], "task", "g", 10 * (i + 1), GECEN_HAFTA)

    def test_hafta_kapaninca_ilk_uc_onay_bekler(self):
        self._gecen_hafta_ligi(6)
        self.assertEqual(league.settle_due_weeks(BU_HAFTA), 3)
        self.assertEqual(league.settle_due_weeks(BU_HAFTA), 0)  # ikinci kez yazılmaz
        res = league.list_results("pending")
        self.assertEqual([(r["rank"], r["user_id"]) for r in res],
                         [(1, self.u[5]["id"]), (2, self.u[4]["id"]), (3, self.u[3]["id"])])

    def test_az_katilimli_ligde_odul_yok(self):
        self._gecen_hafta_ligi(league.LEAGUE_MIN_PLAYERS - 1)
        self.assertEqual(league.settle_due_weeks(BU_HAFTA), 0)

    def test_suren_hafta_kapanmaz(self):
        for i in range(6):
            self.katil(i)
            league.award_xp(self.u[i]["id"], "task", "b", 10, BU_HAFTA)
        self.assertEqual(league.settle_due_weeks(BU_HAFTA), 0)

    # ------------------------------------------------------------ ödül
    def _kazanan(self):
        self._gecen_hafta_ligi(6)
        league.settle_due_weeks(BU_HAFTA)
        return next(r for r in league.list_results("pending") if r["rank"] == 1)

    def test_onaysiz_odul_kullanilamaz(self):
        r = self._kazanan()
        res = self.client.post(f"/api/league/rewards/{r['id']}/redeem", headers=self.u[5]["h"], json={"university_id": "boun"})
        self.assertEqual(res.status_code, 409)

    def test_onayli_odul_paketi_acar_ve_bir_kez_kullanilir(self):
        r = self._kazanan()
        league.decide_result(r["id"], True)
        d = self.client.get("/api/league", headers=self.u[5]["h"]).json()
        self.assertEqual([x["id"] for x in d["rewards"]], [r["id"]])
        self.assertFalse(db.check_university_access(self.u[5]["id"], "boun"))

        # Başkası kullanamaz.
        self.assertEqual(self.client.post(f"/api/league/rewards/{r['id']}/redeem", headers=self.u[0]["h"],
                                          json={"university_id": "boun"}).status_code, 404)
        # Geçersiz üniversite.
        self.assertEqual(self.client.post(f"/api/league/rewards/{r['id']}/redeem", headers=self.u[5]["h"],
                                          json={"university_id": "yokboyle"}).status_code, 400)
        ok = self.client.post(f"/api/league/rewards/{r['id']}/redeem", headers=self.u[5]["h"], json={"university_id": "boun"})
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertTrue(db.check_university_access(self.u[5]["id"], "boun"))
        tekrar = self.client.post(f"/api/league/rewards/{r['id']}/redeem", headers=self.u[5]["h"], json={"university_id": "metu"})
        self.assertEqual(tekrar.status_code, 409)

        # Ücretsiz ödül satış/fatura kaydı oluşturmaz.
        conn = db.get_db()
        n = conn.execute("SELECT COUNT(*) FROM university_purchases WHERE user_id = ?", (self.u[5]["id"],)).fetchone()[0]
        conn.close()
        self.assertEqual(n, 0)

    def test_acik_paket_odul_olarak_secilemez(self):
        r = self._kazanan()
        league.decide_result(r["id"], True)
        res = self.client.post(f"/api/league/rewards/{r['id']}/redeem", headers=self.u[5]["h"], json={"university_id": "general"})
        self.assertEqual(res.status_code, 400)

    def test_reddedilen_odul_gorunmez(self):
        r = self._kazanan()
        league.decide_result(r["id"], False, "hile şüphesi")
        d = self.client.get("/api/league", headers=self.u[5]["h"]).json()
        self.assertEqual(d["rewards"], [])

    def test_hesap_silinince_lig_kayitlari_silinir(self):
        sec.rate_limiter.reset()
        name = f"ligsil_{os.getpid()}"
        res = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "email": f"{name}@example.com", "username": name,
            "password": "Parola123!", "full_name": "Lig Sil", "university_id": "itu",
        })
        uid = res.json()["user"]["id"]
        h = {"Authorization": f"Bearer {res.json()['token']}"}
        self.client.post("/api/league/join", headers=h, json={"nickname": "silinecek", "accept_terms": True})
        league.award_xp(uid, "task", "s", 10)
        self.assertTrue(admin_delete_user_everywhere(uid)["success"])
        conn = db.get_db()
        kalan = sum(conn.execute(f"SELECT COUNT(*) FROM {t} WHERE user_id = ?", (uid,)).fetchone()[0]
                    for t in ("xp_events", "league_members", "league_results"))
        conn.close()
        self.assertEqual(kalan, 0)

    def test_yonetici_ucu_yetki_ister(self):
        self.assertIn(self.client.get("/api/admin/league", headers=self.u[0]["h"]).status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
