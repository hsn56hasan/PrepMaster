"""
TAM DENEME SINAVI: üniversitenin gerçek bölüm yapısında kurulur ve AĞIRLIKLI puanlanır.

Eski `/api/exam/mock` nereye bakarsa baksın düz 30 çoktan seçmeli soru veriyordu; dinleme,
yazma ve konuşma yanıta konup arayüzde çöpe gidiyordu, puan da ağırlıksızdı. Bu testler
yeni akışı ve "istemci puanı uyduramaz" güvencesini kilitler. Eski uç mobil için duruyor.
"""
import os
import random
import sys
import unittest
import uuid
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

TEST_DB_PATH = BASE_DIR / "backend" / "test_tam_deneme.db"
os.environ.setdefault("PREPMASTER_DB_PATH", str(TEST_DB_PATH))
os.environ.setdefault("SECRET_KEY", "tam_deneme_suite_secret_key_2026_abc")

from fastapi.testclient import TestClient  # noqa: E402

import backend.app as app_module  # noqa: E402
import backend.database as db  # noqa: E402
import backend.security as sec  # noqa: E402
import full_exam  # noqa: E402

UNIS = app_module.universities_data
LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")


def kur(uni, level="B2", seed=5):
    return full_exam.build_exam(
        uni, level, questions=app_module.questions_data, listening=app_module.listening_data,
        reading_tasks=app_module.reading_tasks_data, writing=app_module.writing_guides_data,
        speaking=app_module.speaking_data, rnd=random.Random(seed))


class TestBolumVerisi(unittest.TestCase):
    """universities.json'daki bölüm tanımları sınav kurmaya yeter mi."""

    def test_her_bolumun_gecerli_turu_var(self):
        for u in UNIS:
            for s in u["sections"]:
                self.assertIn(s.get("kind"), full_exam.ALL_KINDS, f"{u['id']} / {s['name']}")
                ikincil = s.get("secondary_kind")
                if ikincil:
                    self.assertIn(ikincil, full_exam.ALL_KINDS, f"{u['id']} / {s['name']} ikincil")
                    self.assertNotEqual(ikincil, s["kind"], "ikincil tür ana türle aynı olmamalı")

    def test_bolum_sureleri_sinav_suresine_esit(self):
        for u in UNIS:
            toplam = sum(int(s.get("duration_minutes") or 0) for s in u["sections"])
            self.assertEqual(toplam, u["duration_minutes"], f"{u['id']} süre toplamı")

    def test_her_bolumun_suresi_pozitif(self):
        for u in UNIS:
            for s in u["sections"]:
                self.assertGreater(int(s.get("duration_minutes") or 0), 0, f"{u['id']} / {s['name']}")

    def test_reading_task_yalnizca_boun(self):
        """Okuma görevi içeriği yalnızca Boğaziçi için var; başka üniversitede bölüm boş kalırdı."""
        for u in UNIS:
            for s in u["sections"]:
                if "reading_task" in (s.get("kind"), s.get("secondary_kind")):
                    self.assertEqual(u["id"], "boun", f"{u['id']} / {s['name']}")


class TestSinavKurulumu(unittest.TestCase):
    def test_hicbir_bolum_bos_kalmiyor(self):
        """En pahalı sessiz hata: bölüm kuruluyor ama içi boş geliyor."""
        bos = []
        for u in UNIS:
            for lvl in LEVELS:
                e = kur(u, lvl)
                for b in e["sections"]:
                    if b["kind"] in full_exam.OPEN_KINDS and not full_exam.section_items(b):
                        if not b["prompts"]:
                            bos.append((u["id"], lvl, b["name"], "promptsuz"))
                    elif not full_exam.section_items(b):
                        bos.append((u["id"], lvl, b["name"], b["kind"]))
        self.assertEqual(bos, [], f"boş bölüm: {bos[:5]}")

    def test_bolum_sayisi_ve_sirasi_veriyle_ayni(self):
        for u in UNIS:
            e = kur(u)
            self.assertEqual([b["name"] for b in e["sections"]], [s["name"] for s in u["sections"]])

    def test_ayni_soru_iki_bolumde_cikmiyor(self):
        for u in UNIS:
            for lvl in ("A2", "B2", "C1"):
                e = kur(u, lvl)
                kimlikler = [q["id"] for b in e["sections"] for q in full_exam.section_items(b)]
                self.assertEqual(len(kimlikler), len(set(kimlikler)), f"{u['id']}/{lvl} tekrar eden soru")

    def test_not_tutma_bolumu_not_tutma_parcasi_aliyor(self):
        """Gerçek hata: listening.json'daki alan `type`, `lecture_type` değil.

        Yanlış alan okununca her parça while_listening sayılıyor ve ODTÜ'nün Note-Taking
        bölümü her kurda SESSİZCE boş kalıyordu.
        """
        metu = next(u for u in UNIS if u["id"] == "metu")
        e = kur(metu, "B2")
        nt = next(b for b in e["sections"] if b["kind"] == "note_taking")
        self.assertTrue(nt["tracks"], "not tutma bölümü parça almalı")
        for t in nt["tracks"]:
            self.assertEqual(t.get("type"), "note_taking", t.get("id"))
        wl = next(b for b in e["sections"] if b["kind"] == "listening")
        for t in wl["tracks"]:
            self.assertEqual(t.get("type"), "while_listening", t.get("id"))

    def test_bolum_turleri_dogru_icerikten_besleniyor(self):
        for u in UNIS:
            e = kur(u, "B2")
            for b in e["sections"]:
                for q in b["questions"]:
                    uygun = set(full_exam.KIND_CATEGORIES.get(b["kind"], ())) | \
                            set(full_exam.KIND_CATEGORIES.get(b.get("secondary_kind") or "", ()))
                    self.assertIn(q.get("category"), uygun, f"{u['id']} / {b['name']}")

    def test_hedef_kur_oncelikli(self):
        """Hedef kurda yeterli soru varsa bölüm o kurdan dolmalı."""
        genel = next(u for u in UNIS if u["id"] == "general")
        e = kur(genel, "A2")
        okuma = next(b for b in e["sections"] if b["kind"] == "reading")
        a2 = sum(1 for q in okuma["questions"] if (q.get("level") or "").upper() == "A2")
        self.assertGreaterEqual(a2, len(okuma["questions"]) // 2, "çoğunluk hedef kurdan gelmeli")


class TestPuanlama(unittest.TestCase):
    def setUp(self):
        self.uni = next(u for u in UNIS if u["id"] == "general")
        self.exam = kur(self.uni, "B2")

    def _cevaplar(self, dogru=True):
        out = {}
        for b in self.exam["sections"]:
            for q in full_exam.section_items(b):
                d = q.get("correct_answer")
                out[q["id"]] = d if dogru else ("ZZZ" if d != "ZZZ" else "YYY")
        return out

    def test_hepsi_dogru_yuz(self):
        s = full_exam.score_exam(self.exam, self._cevaplar(True), check=app_module.check_answer)
        for b in s["sections"]:
            if b["total"]:
                self.assertEqual(b["percent"], 100.0, b["name"])
        self.assertEqual(s["score"], 100.0)
        self.assertTrue(s["passed"])

    def test_hepsi_yanlis_sifir(self):
        s = full_exam.score_exam(self.exam, self._cevaplar(False), check=app_module.check_answer)
        self.assertEqual(s["score"], 0.0)
        self.assertFalse(s["passed"])

    def test_bos_birakmak_sifir(self):
        s = full_exam.score_exam(self.exam, {}, check=app_module.check_answer)
        self.assertEqual(s["score"], 0.0)

    def test_agirlik_uygulaniyor(self):
        """Ağırlığı yüksek bölümü doğru yapmak toplamı daha çok yükseltmeli."""
        otomatik = [b for b in self.exam["sections"] if full_exam.section_items(b)]
        agir = max(otomatik, key=lambda b: b["weight_percent"])
        hafif = min(otomatik, key=lambda b: b["weight_percent"])
        self.assertNotEqual(agir["weight_percent"], hafif["weight_percent"], "test için farklı ağırlık gerek")

        def yalniz(bolum):
            cev = {q["id"]: q.get("correct_answer") for q in full_exam.section_items(bolum)}
            return full_exam.score_exam(self.exam, cev, check=app_module.check_answer)["score"]

        self.assertGreater(yalniz(agir), yalniz(hafif))

    def test_puanlanmayan_acik_bolumun_agirligi_dusuluyor(self):
        """Essay yazılmadıysa öğrencinin toplamı onun yüzünden sıfıra çekilmemeli."""
        s = full_exam.score_exam(self.exam, self._cevaplar(True), check=app_module.check_answer)
        acik = [b for b in self.exam["sections"]
                if b["kind"] in full_exam.OPEN_KINDS and not full_exam.section_items(b)]
        if acik:
            self.assertLess(s["scored_weight"], 100)
            self.assertEqual(s["score"], 100.0, "kalan ağırlık 100'e ölçeklenmeli")
            for b in s["sections"]:
                if b["name"] == acik[0]["name"]:
                    self.assertFalse(b["scored"])

    def test_acik_bolum_puani_toplama_giriyor(self):
        acik = [b for b in self.exam["sections"]
                if b["kind"] in full_exam.OPEN_KINDS and not full_exam.section_items(b)]
        if not acik:
            self.skipTest("bu üniversitede açık bölüm yok")
        bos = full_exam.score_exam(self.exam, {}, check=app_module.check_answer)
        dolu = full_exam.score_exam(self.exam, {}, open_scores={acik[0]["name"]: 100.0},
                                    check=app_module.check_answer)
        self.assertGreater(dolu["score"], bos["score"])


class TestUclar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.client = TestClient(app_module.app)

    def setUp(self):
        sec.rate_limiter.reset()

    def _kayit(self, erisim=None):
        ad = f"td_{uuid.uuid4().hex[:8]}"
        r = self.client.post("/api/auth/register", json={
            "terms_accepted": True, "email": f"{ad}@example.com", "username": ad,
            "password": "Parola123!", "full_name": "Test", "university_id": "general"})
        self.assertEqual(r.status_code, 200, r.text)
        if erisim:
            db.unlock_university_membership(r.json()["user"]["id"], erisim)
        return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]["id"]

    def test_giris_istiyor(self):
        r = self.client.post("/api/exam/full/start", json={"university_id": "general"})
        self.assertEqual(r.status_code, 401)

    def test_kilitli_universite_reddediliyor(self):
        auth, _ = self._kayit()
        r = self.client.post("/api/exam/full/start", json={"university_id": "boun"}, headers=auth)
        self.assertEqual(r.status_code, 403, r.text)

    def test_bilinmeyen_universite(self):
        auth, _ = self._kayit()
        r = self.client.post("/api/exam/full/start", json={"university_id": "yokboyle"}, headers=auth)
        self.assertEqual(r.status_code, 404)

    def test_sinav_anahtarsiz_geliyor(self):
        auth, _ = self._kayit()
        d = self.client.post("/api/exam/full/start",
                             json={"university_id": "general", "level": "B2"}, headers=auth).json()
        self.assertIn("session_id", d)
        self.assertTrue(d["sections"])
        for b in d["sections"]:
            self.assertIn("weight_percent", b)
            self.assertGreater(b["duration_minutes"], 0)
            for q in b["questions"]:
                for alan in ("correct_answer", "explanation_tr", "accepted_answers"):
                    self.assertNotIn(alan, q, f"{q.get('id')} {alan} sızdırıyor")
            for t in b["tracks"]:
                for sq in t.get("questions", []):
                    self.assertNotIn("correct_answer", sq)

    def test_sunucudaki_kopyayla_puanlaniyor(self):
        auth, uid = self._kayit()
        d = self.client.post("/api/exam/full/start",
                             json={"university_id": "general", "level": "B2"}, headers=auth).json()
        oturum = db.get_exam_session(d["session_id"], uid)
        cevaplar = {q["id"]: q.get("correct_answer")
                    for b in oturum["exam"]["sections"] for q in full_exam.section_items(b)}
        r = self.client.post("/api/exam/full/submit",
                             json={"session_id": d["session_id"], "answers": cevaplar}, headers=auth)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["score"], 100.0)
        self.assertTrue(r.json()["passed"])

    def test_istemci_coktan_secmeli_bolume_puan_yazdiramaz(self):
        auth, uid = self._kayit()
        d = self.client.post("/api/exam/full/start",
                             json={"university_id": "general", "level": "B2"}, headers=auth).json()
        otomatik = next(b["name"] for b in d["sections"] if b["questions"])
        r = self.client.post("/api/exam/full/submit", headers=auth, json={
            "session_id": d["session_id"], "answers": {}, "open_scores": {otomatik: 100.0}})
        self.assertEqual(r.status_code, 200, r.text)
        bolum = next(b for b in r.json()["sections"] if b["name"] == otomatik)
        self.assertEqual(bolum["percent"], 0.0, "çoktan seçmeli bölüme dışarıdan puan geçmemeli")

    def test_yazma_puani_istemciden_degil_sunucudan_geliyor(self):
        """Yazma bölümünün puanı eskiden istemcinin gönderdiği bir sayıydı ve karneye kalıcı
        yazılıyordu. Artık istemci yalnızca değerlendirmenin kimliğini gönderir; puanı sunucu
        kendi kaydından okur ve o bölüm için gelen open_scores değerini YOK SAYAR."""
        import json as _json

        import evren as evren_mod

        auth, uid = self._kayit()
        d = self.client.post("/api/exam/full/start",
                             json={"university_id": "general", "level": "B2"}, headers=auth).json()
        yazma = next((b["name"] for b in d["sections"]
                      if b["kind"] == "writing" and not b["questions"] and not b["tracks"]), None)
        if not yazma:
            self.skipTest("general sınavında öge içermeyen yazma bölümü yok")

        eski_sohbet, eski_anahtar = evren_mod.sohbet, os.environ.get("EVREN_API_KEY")
        eski_arka = app_module.EVREN_ARKA_PLAN
        try:
            os.environ["EVREN_API_KEY"] = "test_anahtari"
            app_module.EVREN_ARKA_PLAN = False  # iş isteğin içinde koşsun: test zamanlamaya bağlı olmasın
            evren_mod.sohbet = lambda *a, **k: _json.dumps({
                "task_achievement_score": 20, "coherence_cohesion_score": 18,
                "lexical_resource_score": 17, "grammatical_range_score": 19,
                "estimated_cefr": "C1", "strengths_tr": ["Tez açık."],
                "improvements_tr": ["Örnek ekle.", "Sonucu genişlet."]})
            essay = ("Universities require a proficiency exam before departmental courses begin. " * 8)
            ev = self.client.post("/api/writing/evaluate", headers={
                **auth, "X-Client-Features": "writing-poll"},
                json={"essay": essay, "level": "B2", "university_id": "general"})
            self.assertEqual(ev.status_code, 200, ev.text)
            eval_id = ev.json()["evaluation_id"]
            self.assertTrue(eval_id, "arka plan değerlendirmesi açılmalıydı")
        finally:
            evren_mod.sohbet = eski_sohbet
            app_module.EVREN_ARKA_PLAN = eski_arka
            if eski_anahtar is None:
                os.environ.pop("EVREN_API_KEY", None)
            else:
                os.environ["EVREN_API_KEY"] = eski_anahtar

        kayit = db.get_writing_evaluation(eval_id, uid)
        self.assertEqual(kayit["status"], "done")
        gercek = kayit["result"]["overall_score"]
        self.assertEqual(gercek, 74)

        r = self.client.post("/api/exam/full/submit", headers=auth, json={
            "session_id": d["session_id"], "answers": {},
            "open_scores": {yazma: 100.0},          # istemcinin uydurduğu puan
            "writing_evaluation_id": eval_id})
        self.assertEqual(r.status_code, 200, r.text)
        gelen = r.json()
        bolum = next(b for b in gelen["sections"] if b["name"] == yazma)
        self.assertEqual(bolum["percent"], float(gercek),
                         "yazma puanı sunucudaki kayıttan gelmeli, istemciden değil")
        self.assertEqual(gelen["writing_scorer"], "evren")

    def test_istemci_yazma_bolumune_puan_yazdiramaz(self):
        """Yazma puanı İSTEMCİDEN HİÇ KABUL EDİLMEZ. Eskiden kimlik gönderilmediğinde
        open_scores'taki sayı aynen geçiyordu: hiç kompozisyon yazmayan biri bölümün bütün
        ağırlığını alıyor ve puan karneye kalıcı yazılıyordu."""
        auth, _ = self._kayit()
        d = self.client.post("/api/exam/full/start",
                             json={"university_id": "general", "level": "B2"}, headers=auth).json()
        yazma = next((b for b in d["sections"]
                      if b["kind"] == "writing" and not b["questions"] and not b["tracks"]), None)
        if not yazma:
            self.skipTest("general sınavında öge içermeyen yazma bölümü yok")
        r = self.client.post("/api/exam/full/submit", headers=auth, json={
            "session_id": d["session_id"], "answers": {}, "open_scores": {yazma["name"]: 100.0}})
        self.assertEqual(r.status_code, 200, r.text)
        gelen = r.json()
        bolum = next(b for b in gelen["sections"] if b["name"] == yazma["name"])
        self.assertFalse(bolum["scored"], "yazma bölümü istemcinin sayısıyla puanlanmamalı")
        self.assertEqual(bolum["percent"], 0.0)
        self.assertEqual(gelen["writing_scorer"], "", "kaynak yoksa etiket de boş olmalı")
        # Ağırlık toplamdan düşmeli, yani istemci bu bölümden puan KAZANMAMALI.
        self.assertLessEqual(gelen["scored_weight"], 100 - yazma["weight_percent"])

    def test_ayni_degerlendirme_ikinci_sinavda_kullanilamaz(self):
        """Tek kullanımlık: yoksa öğrenci yüksek puanlı tek bir değerlendirmeyi her denemede
        yeniden gönderip yazma bölümünü bedavaya alırdı."""
        import json as _json

        import evren as evren_mod

        auth, uid = self._kayit()
        eski_sohbet, eski_anahtar = evren_mod.sohbet, os.environ.get("EVREN_API_KEY")
        eski_arka = app_module.EVREN_ARKA_PLAN
        try:
            os.environ["EVREN_API_KEY"] = "test_anahtari"
            app_module.EVREN_ARKA_PLAN = False
            evren_mod.sohbet = lambda *a, **k: _json.dumps({
                "task_achievement_score": 20, "coherence_cohesion_score": 18,
                "lexical_resource_score": 17, "grammatical_range_score": 19,
                "estimated_cefr": "C1", "strengths_tr": ["Tez açık."],
                "improvements_tr": ["Örnek ekle.", "Sonucu genişlet."]})
            essay = ("Universities require a proficiency exam before departmental courses begin. " * 8)
            ev = self.client.post("/api/writing/evaluate", headers={
                **auth, "X-Client-Features": "writing-poll"},
                json={"essay": essay, "level": "B2", "university_id": "general"})
            eval_id = ev.json()["evaluation_id"]
        finally:
            evren_mod.sohbet = eski_sohbet
            app_module.EVREN_ARKA_PLAN = eski_arka
            if eski_anahtar is None:
                os.environ.pop("EVREN_API_KEY", None)
            else:
                os.environ["EVREN_API_KEY"] = eski_anahtar

        puanlar = []
        for _ in range(2):
            d = self.client.post("/api/exam/full/start",
                                 json={"university_id": "general", "level": "B2"}, headers=auth).json()
            yazma = next((b["name"] for b in d["sections"]
                          if b["kind"] == "writing" and not b["questions"] and not b["tracks"]), None)
            if not yazma:
                self.skipTest("general sınavında öge içermeyen yazma bölümü yok")
            r = self.client.post("/api/exam/full/submit", headers=auth, json={
                "session_id": d["session_id"], "answers": {}, "writing_evaluation_id": eval_id})
            self.assertEqual(r.status_code, 200, r.text)
            gelen = r.json()
            puanlar.append((gelen["writing_scorer"],
                            next(b["scored"] for b in gelen["sections"] if b["name"] == yazma)))
        self.assertEqual(puanlar[0], ("evren", True), "ilk sınavda puan geçmeli")
        self.assertEqual(puanlar[1], ("", False), "ikinci sınavda aynı kimlik kullanılamaz")

    def _yazma_bolumu_ve_oturum(self, auth):
        d = self.client.post("/api/exam/full/start",
                             json={"university_id": "general", "level": "B2"}, headers=auth).json()
        yazma = next((b["name"] for b in d["sections"]
                      if b["kind"] == "writing" and not b["questions"] and not b["tracks"]), None)
        if not yazma:
            self.skipTest("general sınavında öge içermeyen yazma bölümü yok")
        return d["session_id"], yazma

    def test_baskasinin_degerlendirmesi_sinava_yazilamaz(self):
        """Sahiplik yalnızca SQL'in WHERE'inde duruyor. Biri o koşulu düşürürse öğrenci
        arkadaşından aldığı 32 haneli kimliği gönderip onun puanını karnesine yazdırabilirdi."""
        auth1, uid1 = self._kayit()
        auth2, _ = self._kayit()
        eval_id = uuid.uuid4().hex
        db.create_writing_evaluation(eval_id, uid1, {"overall_score": 95}, status="done")
        oturum, yazma = self._yazma_bolumu_ve_oturum(auth2)
        r = self.client.post("/api/exam/full/submit", headers=auth2, json={
            "session_id": oturum, "answers": {}, "writing_evaluation_id": eval_id})
        self.assertEqual(r.status_code, 200, r.text)
        gelen = r.json()
        bolum = next(b for b in gelen["sections"] if b["name"] == yazma)
        self.assertFalse(bolum["scored"], "başkasının değerlendirmesi puan vermemeli")
        self.assertEqual(gelen["writing_scorer"], "")

    def test_bekleyen_degerlendirme_kural_tabanli_puanla_giriyor(self):
        """EVREN hâlâ sürüyorsa sınav süresiz askıya alınmaz: satırdaki kural tabanlı puan
        kullanılır ve etiket 'rules' olur."""
        auth, uid = self._kayit()
        eval_id = uuid.uuid4().hex
        db.create_writing_evaluation(eval_id, uid, {"overall_score": 61})  # pending
        oturum, yazma = self._yazma_bolumu_ve_oturum(auth)
        r = self.client.post("/api/exam/full/submit", headers=auth, json={
            "session_id": oturum, "answers": {}, "writing_evaluation_id": eval_id})
        gelen = r.json()
        bolum = next(b for b in gelen["sections"] if b["name"] == yazma)
        self.assertTrue(bolum["scored"])
        self.assertEqual(bolum["percent"], 61.0)
        self.assertEqual(gelen["writing_scorer"], "rules")

    def test_basarisiz_degerlendirme_de_kural_tabanli_puanla_giriyor(self):
        auth, uid = self._kayit()
        eval_id = uuid.uuid4().hex
        db.create_writing_evaluation(eval_id, uid, {"overall_score": 58})
        db.fail_writing_evaluation(eval_id, "zaman asimi")
        oturum, yazma = self._yazma_bolumu_ve_oturum(auth)
        r = self.client.post("/api/exam/full/submit", headers=auth, json={
            "session_id": oturum, "answers": {}, "writing_evaluation_id": eval_id})
        gelen = r.json()
        bolum = next(b for b in gelen["sections"] if b["name"] == yazma)
        self.assertEqual(bolum["percent"], 58.0)
        self.assertEqual(gelen["writing_scorer"], "rules")

    def test_ayni_sinav_iki_kez_gonderilemez(self):
        auth, _ = self._kayit()
        d = self.client.post("/api/exam/full/start", json={"university_id": "general"}, headers=auth).json()
        g = {"session_id": d["session_id"], "answers": {}}
        self.assertEqual(self.client.post("/api/exam/full/submit", json=g, headers=auth).status_code, 200)
        self.assertEqual(self.client.post("/api/exam/full/submit", json=g, headers=auth).status_code, 409)

    def test_baskasinin_oturumu_puanlanamaz(self):
        auth1, _ = self._kayit()
        auth2, _ = self._kayit()
        d = self.client.post("/api/exam/full/start", json={"university_id": "general"}, headers=auth1).json()
        r = self.client.post("/api/exam/full/submit",
                             json={"session_id": d["session_id"], "answers": {}}, headers=auth2)
        self.assertEqual(r.status_code, 404)

    def test_sonuc_sinav_gecmisine_yaziliyor(self):
        auth, uid = self._kayit()
        d = self.client.post("/api/exam/full/start", json={"university_id": "general"}, headers=auth).json()
        once = len(db.get_exam_history(uid, limit=50))
        self.client.post("/api/exam/full/submit",
                         json={"session_id": d["session_id"], "answers": {}}, headers=auth)
        self.assertEqual(len(db.get_exam_history(uid, limit=50)), once + 1)

    def test_eski_uc_duruyor(self):
        """Mobil 2.3.x /api/exam/mock kullanıyor; bozulmamalı."""
        auth, _ = self._kayit()
        r = self.client.get("/api/exam/mock/general?level=B2", headers=auth)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("multiple_choice", r.json()["sections"])


if __name__ == "__main__":
    unittest.main()
