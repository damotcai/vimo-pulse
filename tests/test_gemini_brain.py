"""Security & reasoning unit tests for gemini_brain_engine.py & PIN-protected endpoints."""
from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import gemini_brain_engine as gbe
import server


class TestGeminiBrainSecurityAndLogic(unittest.TestCase):
    def test_mask_api_key_never_exposes_raw_secret(self):
        sample = "TEST_KEY_1234567890_SECRET_ABCD"
        masked = gbe.mask_api_key(sample)
        self.assertEqual(masked, "TEST...ABCD")
        self.assertNotIn("1234567890", masked)

    def test_json_parser_handles_fenced_json(self):
        raw = '```json\n{"executive_thesis":"Test thesis","hidden_risks":["R1"],"hidden_opportunities":["O1"],"contrarian_view":"C1","action_plan_7d":"A1"}\n```'
        parsed = gbe._parse_json_response(raw)
        self.assertEqual(parsed["executive_thesis"], "Test thesis")
        self.assertEqual(parsed["hidden_risks"], ["R1"])

    def test_http_endpoints_require_admin_pin_and_never_leak_key(self):
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.MacroHandler)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            # 1. Unauthenticated /api/admin/status MUST NOT include 'gemini' key
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/admin/status", timeout=5) as r:
                st = json.loads(r.read().decode("utf-8"))
                self.assertFalse(st["auth"]["authenticated"])
                self.assertNotIn("gemini", st)

            # 2. Unauthenticated POST /api/admin/gemini MUST return 401
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/admin/gemini",
                data=json.dumps({"action": "save", "api_key": "FAKE_KEY_1234567890123456"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx.exception.code, 401)

            # 3. Unauthenticated POST /api/macro-brain/ai-think MUST return 401
            req2 = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/macro-brain/ai-think",
                data=json.dumps({"question": "test"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx2:
                urllib.request.urlopen(req2, timeout=5)
            self.assertEqual(ctx2.exception.code, 401)

            # 4. Public GET /api/macro-brain/ai-latest returns 200 without leaking any secret
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/macro-brain/ai-latest", timeout=5) as r2:
                latest = json.loads(r2.read().decode("utf-8"))
                self.assertIn("configured", latest)
                self.assertNotIn("api_key", latest)
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
