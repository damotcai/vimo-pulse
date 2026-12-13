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

    def test_admin_hint_never_leaks_default_pin(self):
        orig = os.environ.pop("VIMO_ADMIN_PIN", None)
        try:
            st = admin_auth.get_auth_status("")
            self.assertFalse(st["authenticated"])
            self.assertNotIn("1989", st["hint"])
        finally:
            if orig is not None:
                os.environ["VIMO_ADMIN_PIN"] = orig

    def test_vn_credit_rate_spectrum_6_blocks(self):
        import vn_rates_sector_engine as vrse
        sp = vrse.build_vn_credit_rate_spectrum(
            {"summary": {"big4_avg_12m": 4.8, "tmcp_avg_12m": 5.6}},
            sbv_refinancing=4.5,
            vn_cpi_yoy=3.3,
        )
        for key in ("policy", "mortgage", "corporate_loan", "corporate_bond", "credit_card", "consumer_loan"):
            self.assertIn(key, sp)
        self.assertAlmostEqual(sp["policy"]["policy_spread"], -0.7, places=2)
        self.assertGreater(sp["corporate_bond"]["bds_yield"], sp["corporate_bond"]["bank_yield"])
        self.assertGreater(sp["mortgage"]["tmcp_24m"], sp["mortgage"]["big4_12m"])

    def test_macro_score_delta_attribution(self):
        import macro_fetcher as mf
        # Seed a clean previous-day snapshot in memory/DB for deterministic delta test
        snap = mf.macro_db.get_source_snapshot("macro_pillar_history_v1")
        orig_hist = dict(snap.get("data") or {}) if isinstance(snap, dict) else {}
        try:
            mf.macro_db.save_source_snapshot(
                "macro_pillar_history_v1",
                {
                    "2026-01-01": {
                        "total_score": 25,
                        "raw_total_score": 25,
                        "event_penalty": 0.0,
                        "pillars": {
                            "growth": {"name": "Tăng trưởng & PMI", "score": 6.0, "note": "PMI ổn"},
                            "inflation": {"name": "Kiểm soát Lạm phát", "score": 5.0, "note": "CPI cao"},
                            "monetary": {"name": "Fed & Lợi suất", "score": 5.0, "note": "Fed giữ lãi"},
                            "fx": {"name": "Tỷ giá & Khối ngoại", "score": 4.0, "note": "Khối ngoại bán"},
                            "tech": {"name": "Xu hướng VN-Index", "score": 5.0, "note": "VNI dưới MA50"},
                        },
                    }
                },
                latest_date="2026-01-01",
            )
            cur_pillars = [
                {"key": "growth", "name": "Tăng trưởng & PMI", "score": 6.0, "max": 20, "note": "PMI ổn"},
                {"key": "inflation", "name": "Kiểm soát Lạm phát", "score": 5.0, "max": 20, "note": "CPI cao"},
                {"key": "monetary", "name": "Fed & Lợi suất", "score": 5.0, "max": 20, "note": "Fed giữ lãi"},
                {"key": "fx", "name": "Tỷ giá & Khối ngoại", "score": 4.5, "max": 20, "note": "Khối ngoại mua nhẹ"},
                {"key": "tech", "name": "Xu hướng VN-Index", "score": 6.5, "max": 20, "note": "VNI hồi phục"},
            ]
            sd = mf._compute_macro_score_delta(27, 27, cur_pillars, {"score_penalty": 0.0})
            self.assertEqual(sd["delta"], 2)
            self.assertEqual(sd["delta_label"], "+2đ")
            self.assertEqual(sd["reasons"][0]["key"], "tech")
            self.assertEqual(sd["reasons"][0]["delta"], 1.5)
            self.assertEqual(sd["reasons"][1]["key"], "fx")
            self.assertEqual(sd["reasons"][1]["delta"], 0.5)
        finally:
            if orig_hist:
                mf.macro_db.save_source_snapshot("macro_pillar_history_v1", orig_hist)

    def test_top_down_macro_storm_veto_blocks_buy_in_fusion(self):
        import fusion_engine as fe
        # Even with great BCTC (80) & Wyckoff MARKUP, macro_score=25 (<35) MUST NEVER say DIAMOND or ACCUMULATE!
        tier = fe._classify_triple_convergence(
            triple_score=78.0,
            bctc_score=80.0,
            macro_fit=70.0,
            upside_pct=25.0,
            wy_stage="MARKUP",
            wy_score=80.0,
            macro_score=25.0,
            latest_ev_kind="bull",
        )
        self.assertNotIn(tier["tier_code"], ("DIAMOND", "ACCUMULATE"))
        self.assertIn("Chờ Bão Vĩ mô", tier["tier_label"])

    def test_monthly_visit_counter_and_bot_filter(self):
        import server
        before = server._record_or_get_monthly_visits(increment=False)
        # Bot UA must NOT increment
        bot_res = server._record_or_get_monthly_visits(increment=True, user_agent="Googlebot/2.1")
        self.assertEqual(bot_res["month_views"], before["month_views"])
        # Normal browser UA increments by 1
        after = server._record_or_get_monthly_visits(increment=True, user_agent="Mozilla/5.0 Chrome/128.0")
        self.assertEqual(after["month_views"], before["month_views"] + 1)

    def test_dual_horizon_macro_4_quadrants(self):
        import macro_fetcher as mf
        # 1. Both high -> MAIN_UPTREND
        q1 = mf._compute_dual_horizon_macro(16, 15, 14, 15, 14, {"score_penalty": 0})
        self.assertEqual(q1["quadrant_code"], "MAIN_UPTREND")
        # 2. Long-term high, short-term low -> BUY_THE_DIP
        q2 = mf._compute_dual_horizon_macro(16, 15, 14, 5, 5, {"score_penalty": 0})
        self.assertEqual(q2["quadrant_code"], "BUY_THE_DIP")
        # 3. Long-term low, short-term high -> TPLUS_BOUNCE
        q3 = mf._compute_dual_horizon_macro(6, 5, 5, 16, 15, {"score_penalty": 0})
        self.assertEqual(q3["quadrant_code"], "TPLUS_BOUNCE")
        # 4. Both low -> EXTREME_DEFENSE
        q4 = mf._compute_dual_horizon_macro(6, 5, 5, 6, 4, {"score_penalty": 10})
        self.assertEqual(q4["quadrant_code"], "EXTREME_DEFENSE")
        # 5. Overheating trap: hot PMI (17.2) + high inflation (9.5) + tight Fed (9.9) MUST cap <= 44 & trigger EXTREME_DEFENSE!
        q5 = mf._compute_dual_horizon_macro(17.2, 9.5, 9.9, 8.4, 2.0, {"score_penalty": 0})
        self.assertLessEqual(q5["cycle_score"], 44)
        self.assertEqual(q5["quadrant_code"], "EXTREME_DEFENSE")


if __name__ == "__main__":
    unittest.main()
