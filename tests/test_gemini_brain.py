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

            # 5. Feedback: Public POST succeeds, Unauthenticated DELETE returns 401!
            req_fb = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/feedback",
                data=json.dumps({"author": "Tester", "category": "Góp ý tính năng", "content": "<b>Test</b> feedback comment"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_fb, timeout=5) as r_fb:
                fb_res = json.loads(r_fb.read().decode("utf-8"))
                self.assertEqual(fb_res["status"], "ok")
                self.assertNotIn("<b>", fb_res["item"]["content"])
                cid = fb_res["item"]["id"]

            req_del = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/feedback/delete",
                data=json.dumps({"id": cid}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx_del:
                urllib.request.urlopen(req_del, timeout=5)
            self.assertEqual(ctx_del.exception.code, 401)

            # Clean up test feedback entry cleanly
            import feedback_engine
            feedback_engine.delete_feedback(cid)
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_named_stock_prompt_and_multibank_fx_parser(self):
        prompt, max_eq, tk = gbe._build_cio_prompt({"macro_brain": {"allocation": {"max_equity_pct": 15}}}, custom_question="FPT mua được không?", ticker="")
        self.assertEqual(tk, "FPT")
        self.assertEqual(max_eq, 15)
        self.assertIn("FPT", prompt)

        import vn_multibank_fx_engine as mb
        self.assertEqual(mb._parse_vnd("26,260"), 26260.0)
        self.assertIsNone(mb._parse_vnd("999"))
        clean, dropped = mb._filter_stale_outliers(
            [
                {"code": "VCB", "name": "Vietcombank", "sell": 26260.0},
                {"code": "BIDV", "name": "BIDV", "sell": 26410.0},
                {"code": "TPB", "name": "TPBank", "sell": 25080.0},
            ],
            anchor_sell=26260.0,
        )
        self.assertEqual([b["code"] for b in clean], ["VCB", "BIDV"])
        self.assertEqual(len(dropped), 1)


if __name__ == "__main__":
    unittest.main()
