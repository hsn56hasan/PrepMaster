"""
Hata takibi ve izleme:
- Beklenmeyen sunucu hatası 500 + error_id döner, kaydedilir, aynı hata gruplanır (sayaç artar).
- Kayıtlarda şifre, belirteç, e-posta ve sorgu dizesi tutulmaz.
- Tarayıcı/mobil hataları girişsiz kabul edilir; eklenti ve dış betik gürültüsü yok sayılır.
- Çözüldü işaretlenen hata tekrar edince yeniden açılır ve yeniden bildirilir; günlük bildirim sınırı var.
- /api/health sürüm ve veritabanı durumunu verir; yönetici uçları yetki ister.
"""
import os
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

TEST_DB_PATH = BASE_DIR / "backend" / "test_izleme.db"
os.environ.setdefault("PREPMASTER_DB_PATH", str(TEST_DB_PATH))
os.environ.setdefault("SECRET_KEY", "izleme_suite_secret_key_2026_abcdef")

from fastapi.testclient import TestClient  # noqa: E402

import backend.app as app_module  # noqa: E402
import backend.database as db  # noqa: E402
import backend.security as sec  # noqa: E402
import monitoring  # noqa: E402


@app_module.app.get("/api/_test_patlat")
def _test_patlat(kimlik: int = 0):
    raise ValueError(f"Test patlaması {kimlik} password=gizli123 kullanici@ornek.com Bearer abc.def.ghi")


class IzlemeTestleri(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        app_module.init_admin_tables()
        app_module.init_monitoring_tables()
        cls.client = TestClient(app_module.app, raise_server_exceptions=False)
        cls._saved_pw = app_module.ADMIN_PASSWORD
        app_module.ADMIN_PASSWORD = "IzlemeTestAdminPass2026!x"

    @classmethod
    def tearDownClass(cls):
        app_module.ADMIN_PASSWORD = cls._saved_pw
        if Path(db.DB_PATH) == TEST_DB_PATH:
            for p in BASE_DIR.joinpath("backend").glob("test_izleme.db*"):
                try:
                    p.unlink()
                except Exception:
                    pass

    def setUp(self):
        sec.rate_limiter.reset()

    def admin(self):
        r = self.client.post("/api/admin/login", json={"username": app_module.ADMIN_USERNAME, "password": app_module.ADMIN_PASSWORD})
        return {"Authorization": f"Bearer {r.json()['token']}"}

    def event(self, error_id):
        conn = db.get_db()
        row = dict(conn.execute("SELECT * FROM error_events WHERE id = ?", (error_id,)).fetchone())
        conn.close()
        return row

    def test_health(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual((d["status"], d["database"]), ("ok", "ok"))
        self.assertIn("version", d)
        self.assertEqual(r.headers.get("cache-control"), "no-store")

    def test_server_error_is_recorded_scrubbed_and_grouped(self):
        r1 = self.client.get("/api/_test_patlat?kimlik=1&token=SIZMAMALI")
        self.assertEqual(r1.status_code, 500)
        body = r1.json()
        self.assertIn("Ekibimize bildirildi", body["detail"])
        self.assertNotIn("gizli123", r1.text)
        ev = self.event(body["error_id"])
        self.assertEqual(ev["kind"], "server")
        blob = " ".join(str(v) for v in ev.values())
        for leak in ("gizli123", "kullanici@ornek.com", "abc.def.ghi", "SIZMAMALI"):
            self.assertNotIn(leak, blob)
        self.assertIn("test_izleme.py", ev["location"])
        self.assertEqual(ev["last_path"], "GET /api/_test_patlat")
        # Sayı farklı olsa da aynı hata aynı grupta toplanır
        r2 = self.client.get("/api/_test_patlat?kimlik=2")
        self.assertEqual(r2.json()["error_id"], body["error_id"])
        self.assertEqual(self.event(body["error_id"])["count"], 2)

    def test_client_errors_accepted_and_noise_ignored(self):
        r = self.client.post("/api/client-errors", json={
            "kind": "web", "message": "TypeError: x is undefined", "source": "http://localhost/static/js/app.js?v=4.7",
            "line": 120, "column": 5, "stack": "at foo (app.js:120:5)", "page": "/?eposta=dogrulandi&token=gizli",
        })
        self.assertEqual(r.status_code, 200, r.text)
        ev = self.event(r.json()["id"])
        self.assertEqual((ev["kind"], ev["location"], ev["last_path"]), ("web", "/static/js/app.js:120:5", "/"))
        for noise in ({"message": "Script error."}, {"message": "ResizeObserver loop limit exceeded"},
                      {"message": "x", "source": "chrome-extension://abc/content.js"},
                      {"message": "x", "source": "https://baska-site.example/lib.js"},
                      {"message": "Uncaught Error: Error invoking postMessage: Java object is gone",
                       "source": "iabjs://navigation_performance_logger_android", "line": 1},
                      {"message": "Uncaught Error: Error invoking postMessage: Java object is gone"},
                      {"message": "x", "source": "about:blank"}):
            self.assertTrue(self.client.post("/api/client-errors", json=noise).json().get("ignored"), noise)
        m = self.client.post("/api/client-errors", json={"kind": "mobile", "message": "Null check operator", "app_version": "2.3.3"})
        self.assertEqual(self.event(m.json()["id"])["app_version"], "2.3.3")

    def test_client_errors_are_rate_limited(self):
        codes = [self.client.post("/api/client-errors", json={"message": f"hata {i}"}).status_code for i in range(32)]
        self.assertIn(429, codes)

    def test_admin_list_resolve_and_reopen(self):
        self.assertEqual(self.client.get("/api/admin/errors").status_code, 401)
        h = self.admin()
        eid = self.client.post("/api/client-errors", json={"message": "Tekrar eden hata"}).json()["id"]
        listed = self.client.get("/api/admin/errors", headers=h).json()
        self.assertTrue(any(e["id"] == eid for e in listed["errors"]))
        self.assertGreaterEqual(listed["summary"]["open"], 1)
        self.assertEqual(self.client.post(f"/api/admin/errors/{eid}/resolve", json={"resolved": True}, headers=h).status_code, 200)
        self.assertFalse(any(e["id"] == eid for e in self.client.get("/api/admin/errors", headers=h).json()["errors"]))
        again = monitoring.record_error("web", "Tekrar eden hata")
        self.assertEqual(again["id"], eid)
        self.assertTrue(again["alert"], "çözülen hata tekrar edince yeniden bildirilmeli")
        self.assertEqual(self.event(eid)["resolved"], 0)
        self.assertEqual(self.client.post("/api/admin/errors/999999/resolve", json={}, headers=h).status_code, 404)
        self.assertIn("errors", self.client.get("/api/admin/overview", headers=h).json())

    def test_alert_only_for_new_and_daily_limit(self):
        sent = []
        sender = lambda subject, text: sent.append(subject)  # noqa: E731
        monitoring._alert_day.update(day="", count=0)
        first = monitoring.record_error("server", "Benzersiz bildirim testi")
        self.assertTrue(monitoring.send_error_alert(first, "server", "Benzersiz bildirim testi", "x.py:1", sender))
        second = monitoring.record_error("server", "Benzersiz bildirim testi")
        self.assertFalse(second["alert"])
        self.assertFalse(monitoring.send_error_alert(second, "server", "Benzersiz bildirim testi", "x.py:1", sender))
        for i in range(monitoring.ALERT_DAILY_LIMIT + 3):
            monitoring.send_error_alert({"alert": True, "id": i}, "web", f"m{i}", "", sender)
        import time
        time.sleep(0.3)
        self.assertEqual(len(sent), monitoring.ALERT_DAILY_LIMIT)

    def test_scrub(self):
        s = monitoring.scrub('token="eyJabc.def.ghi" Authorization: Bearer xyz123 merchant_key=ABC ogrenci@itu.edu.tr', 500)
        for leak in ("eyJabc", "xyz123", "ABC", "ogrenci@itu.edu.tr"):
            self.assertNotIn(leak, s)


if __name__ == "__main__":
    unittest.main()
