"""
Meta açıklamalar: Google arama sonucunda ~160 karakterden sonrasını kırpar.
Site haritasındaki her sayfanın açıklaması sınıra sığmalı ve iki noktadan sonra büyük harfle devam etmeli.
"""
import html
import re
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

import backend.app as app_module  # noqa: E402
import backend.security as sec  # noqa: E402
from seo_pages import META_DESCRIPTION_MAX, sigdir_aciklama  # noqa: E402

DESC_RE = re.compile(r'<meta name="description" content="([^"]*)"')


class SigdirAciklamaTest(unittest.TestCase):
    def test_sigan_ilk_aday_secilir(self):
        uzun = "a " * 100
        self.assertEqual(sigdir_aciklama(uzun, "Kısa açıklama."), "Kısa açıklama.")

    def test_hicbiri_sigmazsa_sozcuk_sinirinda_kesilir(self):
        sonuc = sigdir_aciklama("kelime " * 60, limit=50)
        self.assertLessEqual(len(sonuc), 50)
        self.assertTrue(sonuc.endswith("…"))
        self.assertTrue(sonuc[:-1].endswith("kelime"))


class SiteHaritasiAciklamalariTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Sayfalar bir kez çekilir; tekrar tekrar istek hız sınırına (429) takılır.
        sec.rate_limiter.reset()
        client = TestClient(app_module.app)
        harita = client.get("/sitemap.xml").text
        cls.yollar = [re.sub(r"^https?://[^/]+", "", u) or "/" for u in re.findall(r"<loc>(.*?)</loc>", harita)]
        cls.sayfalar = {}
        for yol in cls.yollar:
            r = client.get(yol)
            cls.sayfalar[yol] = (r.status_code, r.text)
        sec.rate_limiter.reset()

    def _aciklama(self, yol):
        kod, metin = self.sayfalar[yol]
        self.assertEqual(kod, 200, yol)
        m = DESC_RE.search(metin)
        self.assertIsNotNone(m, f"{yol}: meta açıklama yok")
        return html.unescape(m.group(1))

    def test_site_haritasi_bos_degil(self):
        self.assertGreater(len(self.yollar), 20)

    def test_her_sayfanin_aciklamasi_sinira_sigar(self):
        for yol in self.yollar:
            with self.subTest(yol=yol):
                d = self._aciklama(yol)
                self.assertGreaterEqual(len(d), 70, f"{yol}: açıklama çok kısa")
                self.assertLessEqual(len(d), META_DESCRIPTION_MAX, f"{yol}: {len(d)} karakter")

    def test_iki_noktadan_sonra_buyuk_harf(self):
        for yol in self.yollar:
            with self.subTest(yol=yol):
                d = self._aciklama(yol)
                for m in re.finditer(r": (\w)", d):
                    harf = m.group(1)
                    self.assertTrue(harf.isdigit() or harf.isupper(), f"{yol}: '{d}'")

    def test_acik_grafik_aciklamasi_ayni(self):
        r = self.sayfalar["/universite/itu"][1]
        og = re.search(r'<meta property="og:description" content="([^"]*)"', r).group(1)
        self.assertEqual(og, DESC_RE.search(r).group(1))


if __name__ == "__main__":
    unittest.main()
