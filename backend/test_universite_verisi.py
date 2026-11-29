"""data/universities.json tutarlılık kuralları.

29.11.2026: Yedi üniversitede `total_questions`, bölüm kırılımının toplamıyla
uyuşmuyordu (ör. boun 50 diyordu ama bölümler 35 ediyordu). Toplam, daha ayrıntılı
olan bölüm listesine eşitlendi. Bu testler kuralı kilitler; yeni bir üniversite
eklenirken ya da bölümler değişirken sessizce kayması engellenir.
"""

import json
import re
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.seo_pages import (  # noqa: E402
    _ad_sozcukleri, render_university_seo_html, sinav_etiketi,
)

UNIS = json.loads((BASE_DIR / "data" / "universities.json").read_text(encoding="utf-8"))
# Yazma ve konuşma bölümleri "soru" değil görev taşır; toplam soru sayısına girmezler.
GOREV_BOLUMU = re.compile(r"writing|speaking|essay|kompozisyon", re.I)


def _coktan_secmeli_toplami(uni):
    return sum(b.get("questions_count", 0) for b in uni.get("sections", [])
               if not GOREV_BOLUMU.search(b.get("name", "")))


class TestUniversiteVerisi(unittest.TestCase):
    def test_hepsinde_zorunlu_alanlar(self):
        for u in UNIS:
            for alan in ("id", "name", "short_name", "exam_name", "passing_score",
                         "duration_minutes", "total_questions", "sections"):
                self.assertIn(alan, u, f"{u.get('id')} içinde {alan} yok")

    def test_toplam_soru_bolum_kirilimiyla_uyusuyor(self):
        uyusmayan = []
        for u in UNIS:
            if not u.get("sections"):
                continue
            mc = _coktan_secmeli_toplami(u)
            if mc and mc != u["total_questions"]:
                uyusmayan.append((u["id"], u["total_questions"], mc))
        self.assertEqual(uyusmayan, [],
                         f"total_questions bölüm toplamıyla uyuşmuyor: {uyusmayan}")

    def test_agirliklar_yuze_tamamlaniyor(self):
        for u in UNIS:
            s = u.get("sections") or []
            if not s:
                continue
            toplam = sum(b.get("weight_percent", 0) for b in s)
            self.assertEqual(toplam, 100, f"{u['id']} ağırlık toplamı {toplam}")

    def test_gecme_notu_makul(self):
        for u in UNIS:
            self.assertGreaterEqual(u["passing_score"], 40)
            self.assertLessEqual(u["passing_score"], 100)

    def test_kisa_sinav_adi_resmi_addan_turetilmis(self):
        """exam_short'taki her sözcük exam_name içinde geçmeli.

        Başlıkta kurumun resmi sınav adında bulunmayan bir terim uydurulmasın diye.
        """
        for u in UNIS:
            self.assertIn("exam_short", u, f"{u['id']} içinde exam_short yok")
            resmi = set(_ad_sozcukleri(u["exam_name"]))
            for s in _ad_sozcukleri(u["exam_short"]):
                self.assertIn(s, resmi,
                              f"{u['id']}: '{s}' exam_name içinde geçmiyor ({u['exam_name']})")

    def test_kisa_sinav_adi_kisaltmayi_tekrarlamiyor(self):
        for u in UNIS:
            self.assertNotEqual(_ad_sozcukleri(u["exam_short"])[:1],
                                _ad_sozcukleri(u["short_name"])[:1],
                                f"{u['id']}: exam_short kurum kısaltmasıyla başlıyor")


class TestSinavEtiketi(unittest.TestCase):
    """Başlıklar "{ad} {sınav adı}" kalıbını kullanıyor; ad iki kez yazılmamalı."""

    def test_kisaltma_tekrari_atiliyor(self):
        self.assertEqual(sinav_etiketi("İTÜ", "İTÜ Proficiency Sınavı"), "Proficiency Sınavı")
        self.assertEqual(sinav_etiketi("TOBB ETÜ", "TOBB ETÜ İYS (İngilizce Yeterlik Sınavı)"),
                         "İYS (İngilizce Yeterlik Sınavı)")
        self.assertEqual(sinav_etiketi("BAU", "BAU English Proficiency Exam"),
                         "English Proficiency Exam")

    def test_kisaltilmis_kurum_adi_acilarak_eslesiyor(self):
        """"Ankara Üni" ile "Ankara Üniversitesi" aynı addır; sözcük ortasından kesilmemeli."""
        self.assertEqual(sinav_etiketi("Ankara Üni", "Ankara Üniversitesi Hazırlık Muafiyet Sınavı"),
                         "Hazırlık Muafiyet Sınavı")
        self.assertEqual(sinav_etiketi("Ege Üni", "Ege Üniversitesi YDYO Yeterlik Sınavı"),
                         "YDYO Yeterlik Sınavı")
        self.assertEqual(sinav_etiketi("Gazi Üni", "Gazi YDYO Yabancı Dil Yeterlik Sınavı"),
                         "YDYO Yabancı Dil Yeterlik Sınavı")

    def test_tam_ada_gore_de_calisiyor(self):
        """Kart başlığı kısaltmayı değil tam adı yazıyor; tekrar ona göre atılmalı."""
        self.assertEqual(
            sinav_etiketi("Hacettepe Üniversitesi", "Hacettepe YDYO Muafiyet ve Düzey Belirleme Sınavı"),
            "YDYO Muafiyet ve Düzey Belirleme Sınavı")
        self.assertEqual(sinav_etiketi("İstanbul Teknik Üniversitesi", "İTÜ Proficiency Sınavı"),
                         "İTÜ Proficiency Sınavı")

    def test_yarim_kalan_kisaltma_tamamlaniyor(self):
        """"TOBB Ekonomi ve Teknoloji Üniversitesi" + "TOBB ETÜ İYS ..." -> "ETÜ" sahipsiz kalmamalı."""
        self.assertEqual(
            sinav_etiketi("TOBB Ekonomi ve Teknoloji Üniversitesi",
                          "TOBB ETÜ İYS (İngilizce Yeterlik Sınavı)", "TOBB ETÜ"),
            "İYS (İngilizce Yeterlik Sınavı)")

    def test_tam_adla_eslesme_yoksa_kisaltma_korunuyor(self):
        """Kısaltma orada yeni bilgi: "İstanbul Teknik Üniversitesi — İTÜ Proficiency"."""
        self.assertEqual(
            sinav_etiketi("İstanbul Teknik Üniversitesi", "İTÜ Proficiency Sınavı", "İTÜ"),
            "İTÜ Proficiency Sınavı")
        self.assertEqual(
            sinav_etiketi("Dokuz Eylül Üniversitesi", "DEÜ YDYO Hazırlık Muafiyet Sınavı", "DEÜ"),
            "DEÜ YDYO Hazırlık Muafiyet Sınavı")

    def test_hicbir_kartta_yarim_kisaltma_kalmiyor(self):
        """Etiketin başında kurum kısaltmasının yalnızca bir parçası durmamalı."""
        for u in UNIS:
            etiket = sinav_etiketi(u["name"], u["exam_name"], u["short_name"])
            kisaltma = _ad_sozcukleri(u["short_name"])
            bas = _ad_sozcukleri(etiket)[:len(kisaltma)]
            if len(kisaltma) > 1 and bas and bas[0] in kisaltma:
                self.assertEqual(bas, kisaltma,
                                 f"{u['id']}: kısaltma ortadan bölünmüş -> {etiket}")

    def test_sozcugun_yarisi_eslesmez(self):
        """"Ege" ile başlayan başka bir sözcük tekrar sayılmamalı."""
        self.assertEqual(sinav_etiketi("Ege Üni", "Egemen Dil Sınavı"), "Egemen Dil Sınavı")
        self.assertEqual(sinav_etiketi("Boğaziçi", "Boğaziçili Öğrenciler Sınavı"),
                         "Boğaziçili Öğrenciler Sınavı")

    def test_tekrar_yoksa_dokunmuyor(self):
        self.assertEqual(sinav_etiketi("ODTÜ", "İYS / EPE (İngilizce Yeterlik Sınavı)"),
                         "İYS / EPE (İngilizce Yeterlik Sınavı)")
        self.assertEqual(sinav_etiketi("Sabancı", "ELAE (English Language Assessment Exam)"),
                         "ELAE (English Language Assessment Exam)")
        self.assertEqual(sinav_etiketi("Koç Üni", "KUEPE (Koç University English Proficiency Exam)"),
                         "KUEPE (Koç University English Proficiency Exam)")

    def test_bos_ve_bire_bir_ayni_degerler(self):
        self.assertEqual(sinav_etiketi("", "PAE"), "PAE")
        self.assertEqual(sinav_etiketi("PAE", "PAE"), "PAE")  # tamamı silinmemeli
        self.assertEqual(sinav_etiketi("Ankara Üni", "Ankara Üniversitesi"), "Ankara Üniversitesi")
        self.assertEqual(sinav_etiketi("İTÜ", ""), "")
        self.assertEqual(sinav_etiketi(None, None), "")

    def test_ayirici_isaretler_temizleniyor(self):
        self.assertEqual(sinav_etiketi("YTÜ", "YTÜ - İYS"), "İYS")
        self.assertEqual(sinav_etiketi("YTÜ", "YTÜ: İYS"), "İYS")

    def test_hicbir_universitede_ad_tekrarlanmiyor(self):
        """Hem kısaltmanın hem tam adın yanında, ilk sözcük iki kez geçmemeli."""
        for u in UNIS:
            for solda in (u["short_name"], u["name"]):
                etiket = sinav_etiketi(solda, u["exam_name"])
                ilk_ad = _ad_sozcukleri(solda)[:1]
                self.assertNotEqual(ilk_ad, _ad_sozcukleri(etiket)[:1],
                                    f"{u['id']}: '{solda} {etiket}' adı iki kez yazıyor")


class TestSayfaBasliklari(unittest.TestCase):
    """render_university_seo_html'in <title> etiketi."""

    def _baslik(self, uni):
        html = render_university_seo_html("https://prepkampus.com", uni, UNIS,
                                          {"questions": 10, "listening": 2, "speaking": 1})
        bas = html.index("<title>") + len("<title>")
        return html[bas:html.index("</title>", bas)]

    def test_hicbir_baslikta_ad_tekrari_yok(self):
        """Düzeltilen kusur başta ard arda yazılan addı ("Hacettepe Hacettepe YDYO ...").

        Sınav adının resmi açılımı içinde geçen kurum adı (BUEPT'teki "Boğaziçi
        University" gibi) tekrar değildir; bu yüzden yalnızca baştaki sözcükler
        karşılaştırılır, başlığın tamamında sayım yapılmaz.
        """
        for u in UNIS:
            sozcukler = _ad_sozcukleri(self._baslik(u))
            kurum = _ad_sozcukleri(u["short_name"])
            n = len(kurum)
            self.assertNotEqual(sozcukler[:n], sozcukler[n:2 * n],
                                f"{u['id']}: başlık adı iki kez yazıyor -> {self._baslik(u)}")
            self.assertNotEqual(sozcukler[:1], sozcukler[1:2],
                                f"{u['id']}: başlık aynı sözcükle iki kez başlıyor")

    def test_hazirlik_kelimesi_basliklarda_iki_kez_gecmiyor(self):
        """Sınav adı zaten "Hazırlık" içeriyorsa kalıp ikincisini eklememeli."""
        for u in UNIS:
            b = self._baslik(u)
            self.assertLessEqual(b.lower().count("hazırlık"), 1,
                                 f"{u['id']}: başlıkta 'Hazırlık' iki kez geçiyor -> {b}")

    def test_baslik_altmis_karakteri_asmiyor(self):
        """Google ~60 karakter/580px sonrasını kırpar; aranan terim kırpılmadan görünmeli."""
        for u in UNIS:
            b = self._baslik(u).replace("&amp;", "&")
            self.assertLessEqual(len(b), 60, f"{u['id']}: başlık {len(b)} karakter -> {b}")

    def test_baslikta_kisa_sinav_adi_kullaniliyor(self):
        """Uzun parantezli açılım başlığa girmemeli; o h1 ve meta açıklamada duruyor."""
        for u in UNIS:
            b = self._baslik(u).replace("&amp;", "&")
            self.assertIn(u["exam_short"], b, f"{u['id']}: exam_short başlıkta yok -> {b}")
            self.assertNotIn("(", b, f"{u['id']}: başlıkta parantezli açılım var -> {b}")

    def test_baslik_sinav_adini_ve_marka_adini_tasiyor(self):
        for u in UNIS:
            b = self._baslik(u)
            self.assertIn("PrepKampüs", b)
            self.assertIn("Deneme", b)
            self.assertIn("Hazırlık", b)


if __name__ == "__main__":
    unittest.main()
