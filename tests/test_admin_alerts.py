"""Unit tests for Admin PIN Auth & 24/7 Telegram Alert Daemon (v26)."""

from __future__ import annotations

import os
import unittest

import admin_auth
import alert_daemon


class AdminAndAlertsTests(unittest.TestCase):
    def test_admin_pin_verification(self):
        orig = os.environ.get("VIMO_ADMIN_PIN")
        try:
            os.environ["VIMO_ADMIN_PIN"] = "987654"
            self.assertTrue(admin_auth.verify_pin("987654"))
            self.assertFalse(admin_auth.verify_pin("1989"))
            self.assertFalse(admin_auth.verify_pin(""))
            st = admin_auth.get_auth_status("987654")
            self.assertTrue(st["authenticated"])
            self.assertTrue(st["custom_pin_set"])
        finally:
            if orig is None:
                os.environ.pop("VIMO_ADMIN_PIN", None)
            else:
                os.environ["VIMO_ADMIN_PIN"] = orig

    def test_vn30_universe_count(self):
        self.assertEqual(len(alert_daemon.VN30_TICKERS), 30)
        self.assertIn("VCB", alert_daemon.VN30_TICKERS)
        self.assertIn("FPT", alert_daemon.VN30_TICKERS)

    def test_alert_config_masks_bot_token(self):
        saved = alert_daemon.save_config({
            "morning_time_vn": "08:30",
            "vn30_leak_enabled": True,
            "macro_shock_enabled": True,
        })
        self.assertEqual(saved["morning_time_vn"], "08:30")
        self.assertNotIn("bot_token", saved)
        self.assertIn("token_masked", saved)
        self.assertIn("has_bot_token", saved)

    def test_sent_log_deduplication(self):
        key = "test_dedup_key_v26"
        day = "2026-12-06"
        alert_daemon._mark_sent_today(key, day)
        self.assertTrue(alert_daemon._has_sent_today(key, day))
        self.assertFalse(alert_daemon._has_sent_today("other_key_never_sent", day))


if __name__ == "__main__":
    unittest.main()
