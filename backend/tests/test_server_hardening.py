"""Mini App HTTP server: security headers on the page and an unauthenticated health check."""
from __future__ import annotations

import http.client
import tempfile
import unittest
from pathlib import Path

from app.bot.store import AssistantStore
from app.miniapp.api import MiniApi
from app.miniapp.server import start

PRICES = {"start": 75, "plus": 150, "business": 400}


class ServerHardeningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        store = AssistantStore(str(Path(cls._tmp.name) / "assistant.json"))
        cls.server = start(MiniApi(store, PRICES), "123:TEST", host="127.0.0.1", port=0)
        cls.port = cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls._tmp.cleanup()

    def get(self, path):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", path)
        resp = conn.getresponse()
        resp.read()
        return resp

    def test_page_has_csp_and_no_framing_by_other_sites(self):
        resp = self.get("/")
        self.assertEqual(resp.status, 200)
        csp = resp.getheader("Content-Security-Policy")
        self.assertIn("default-src 'self'", csp)
        self.assertIn("frame-ancestors 'self' https://web.telegram.org", csp)
        self.assertNotIn("X-Frame-Options", resp.headers)

    def test_health_check_needs_no_auth(self):
        resp = self.get("/healthz")
        self.assertEqual(resp.status, 200)

    def test_api_still_needs_telegram_auth(self):
        resp = self.get("/api/me")
        self.assertEqual(resp.status, 401)


if __name__ == "__main__":
    unittest.main()
