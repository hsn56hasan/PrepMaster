"""
SEO ve hız düzeltmeleri: statik önbellek başlıkları, markalı 404 sayfası, llms.txt, kalıcı hukuki yönlendirmeler.
"""
import os
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))
os.environ["PREPMASTER_DB_PATH"] = str(BASE_DIR / "backend" / "test_seo_hiz.db")
os.environ["SECRET_KEY"] = "seo_hiz_suite_secret_key_2026_plmoknijb"

from fastapi.testclient import TestClient
from backend.app import app
import backend.app as app_module
import backend.security as sec

HTML = {"accept": "text/html,application/xhtml+xml"}


class TestSeoHiz(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        sec.rate_limiter.reset()
        app_module.CANONICAL_HOST = ""

    def test_surumlu_statik_dosya_uzun_onbellek(self):
        r = self.client.get("/static/css/premium.css?v=1.4")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("cache-control"), "public, max-age=2592000")

    def test_surumsuz_gorsel_bir_gun_onbellek(self):
        r = self.client.get("/static/img/logo-96.png")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("cache-control"), "public, max-age=86400")

    def test_surumsuz_js_ve_html_onbellek_basligi_almaz(self):
        self.assertNotIn("cache-control", self.client.get("/static/js/landing.js").headers)
        self.assertNotIn("cache-control", self.client.get("/static/admin.html").headers)

    def test_olmayan_sayfa_tarayicida_markali_404(self):
        r = self.client.get("/olmayan-sayfa-xyz", headers=HTML)
        self.assertEqual(r.status_code, 404)
        self.assertIn("text/html", r.headers["content-type"])
        self.assertIn("noindex", r.text)
        self.assertEqual(r.headers.get("x-robots-tag"), "noindex")

    def test_olmayan_universite_tarayicida_html_404(self):
        r = self.client.get("/universite/yok", headers=HTML)
        self.assertEqual(r.status_code, 404)
        self.assertIn("text/html", r.headers["content-type"])

    def test_makine_istegi_ve_api_json_404_kalir(self):
        r = self.client.get("/olmayan-sayfa-xyz")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json(), {"detail": "Not Found"})
        r2 = self.client.get("/api/olmayan-uc-nokta", headers=HTML)
        self.assertEqual(r2.status_code, 404)
        self.assertIn("application/json", r2.headers["content-type"])

    def test_llms_txt(self):
        r = self.client.get("/llms.txt")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.headers["content-type"].startswith("text/plain"))
        self.assertTrue(r.text.startswith("# PrepKampüs"))
        self.assertIn("/universite/itu", r.text)
        self.assertIn("/sinavlar", r.text)
        self.assertNotIn("/admin", r.text)

    def test_hukuki_kisa_adresler_kalici_yonlenir(self):
        for path, anchor in app_module.LEGAL_SHORTCUTS.items():
            r = self.client.get(path, follow_redirects=False)
            self.assertEqual(r.status_code, 301, path)
            self.assertEqual(r.headers["location"], f"/kvkk#{anchor}")

    def test_ana_sayfa_kucuk_logo_ve_yerel_lucide(self):
        html = self.client.get("/").text
        self.assertIn("/static/img/logo-96.png", html)
        self.assertIn("/static/js/vendor/lucide-1.81.0.min.js", html)
        self.assertNotIn("unpkg.com/lucide", html)


if __name__ == "__main__":
    unittest.main()
