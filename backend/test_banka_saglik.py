"""
SORU BANKASI SAGLIK TESTI (kademeli sikilastirma / ratchet).

tools/soru_denetle.py bankayi makine olarak denetliyor: cozulemeyen soru, iki dogru cevabi olan
soru, kopya soru, eksik Turkce aciklama, sapka harf. 02.12.2026'da ilk kez kosturuldugunda
banka BU KUSURLARLA birlikte vardi:
    176 kopya soru        (hepsi 'general' havuzunda; ayni soru A1 ve A2 diye iki kez)
     31 eksik/kisa Turkce aciklama  (15 okul havuzuna dagilmis)
Hepsini ayni anda temizlemek ayri bir is. Bu test o kusurlari ONAYLAMAZ, SAYILARINI CIVILER:
yeni icerik kusur SAYISINI ARTIRAMAZ. Kusur duzeltildikce asagidaki sayilar DUSURULUR
(yukseltilmez); yukseltmek, bu testi anlamsiz kilar.

Yeni uretilen her parti bankaya girmeden once zaten sifir hatayla denetlenir
(tools/soru_birlestir.py hata varsa yazmiyor), dolayisiyla bu sayilar ancak biri denetimi
atlayarak elle duzenleme yaparsa artar.
"""
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "tools"))

import soru_denetle as sd  # noqa: E402

# Bugunku kusur sayilari. DUSURULEBILIR, YUKSELTILEMEZ.
AZAMI_KOPYA = 176
AZAMI_ACIKLAMA = 31


class TestBankaSagligi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.banka = json.loads(sd.BANKA.read_text(encoding="utf-8"))
        cls.hatalar, cls.uyarilar = sd.denetle(cls.banka)
        cls.turler = Counter(
            h.split(": ", 1)[1].split("(")[0].strip() for h in cls.hatalar)

    def _say(self, parca):
        return sum(n for t, n in self.turler.items() if parca in t)

    def test_kopya_soru_sayisi_artmadi(self):
        n = self._say("KOPYA soru")
        self.assertLessEqual(n, AZAMI_KOPYA,
                             f"kopya soru sayisi {AZAMI_KOPYA} -> {n} arttı; yeni icerik "
                             f"bankadaki bir soruyu tekrar etmis olabilir")

    def test_eksik_turkce_aciklama_artmadi(self):
        n = self._say("Turkce aciklama")
        self.assertLessEqual(n, AZAMI_ACIKLAMA,
                             f"Turkce aciklamasi eksik soru sayisi {AZAMI_ACIKLAMA} -> {n} arttı")

    def test_baska_hata_turu_yok(self):
        """Bilinen iki kusur disinda HICBIR hata turu kabul edilmiyor: gecersiz seviye,
        taninmayan kategori, correct_answer'in seceneklerde olmamasi, ayni metinli iki secenek,
        sapka harf, kimlik tekrari. Bunlar sorunun cozulemez olmasi demek."""
        bilinen = ("KOPYA soru", "Turkce aciklama")
        beklenmeyen = {t: n for t, n in self.turler.items()
                       if not any(b in t for b in bilinen)}
        self.assertEqual(beklenmeyen, {},
                         "bankada yeni bir hata turu olustu; tools/soru_denetle.py ciktisina bakin")

    def test_okul_havuzlarinda_kopya_yok(self):
        """Kopyalarin tamami 'general' havuzunda; okul havuzlarina kopya GIRMEMELI.
        Okul havuzlari buyurken (hedef: okul basina 1000 soru) en buyuk risk bu."""
        kimlik = {q["id"]: q for q in self.banka if q.get("id")}
        for h in self.hatalar:
            if "KOPYA soru" not in h:
                continue
            kid = h.split()[1].rstrip(":")
            q = kimlik.get(kid)
            if q:
                self.assertEqual(q.get("university_id"), "general",
                                 f"{kid}: okul havuzunda kopya soru var")

    def test_her_soru_cozulebilir(self):
        """Sozlesmenin en sert maddesi: her sorunun TEK ve secenekler arasinda bulunan bir
        dogru cevabi olmali. Bu kirilirsa ogrenci dogru cevabi secse bile yanlis sayilir."""
        bozuk = []
        for q in self.banka:
            anahtarlar = [o.get("key") for o in (q.get("options") or []) if isinstance(o, dict)]
            if q.get("correct_answer") not in anahtarlar:
                bozuk.append(q.get("id"))
        self.assertEqual(bozuk, [], f"{len(bozuk)} sorunun dogru cevabi seceneklerde yok")

    def test_kimlikler_tekil(self):
        kimlikler = [q.get("id") for q in self.banka]
        tekrar = [k for k, n in Counter(kimlikler).items() if n > 1]
        self.assertEqual(tekrar, [], "ayni kimlik iki soruda kullanilmis")


if __name__ == "__main__":
    unittest.main()
