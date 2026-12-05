"""ECC Unit Tests for geopolitics_engine.py (War Risk & Petrodollar Radar)."""

from __future__ import annotations

import unittest

import macro_fetcher
from geopolitics_engine import compute_geopolitics_assessment


class TestGeopoliticsEngine(unittest.TestCase):
    def test_war_oil_shock_and_petrodollar_divergence_flags_high_stress(self) -> None:
        quotes = {
            "brent": {"price": 94.5, "pct_1d": 2.4, "pct_20d": 15.2},
            "wti": {"price": 90.1, "pct_1d": 2.2, "pct_20d": 14.0},
            "gold": {"price": 3250.0, "pct_1d": 1.1, "pct_20d": 6.5},
            "dxy": {"price": 105.5, "pct_1d": 0.4, "pct_20d": 2.3},
            "copper": {"price": 4.10, "pct_1d": -1.0, "pct_20d": -3.2},
            "ita": {"price": 165.0, "pct_1d": 1.3, "pct_20d": 7.8},
            "xle": {"price": 98.0, "pct_1d": 1.8, "pct_20d": 9.5},
        }
        res = compute_geopolitics_assessment(quotes)
        self.assertTrue(res["available"])
        self.assertTrue(res["petrodollar_divergence"])
        self.assertEqual(res["severity"], "HIGH")
        self.assertLess(res["score"], 45.0)
        codes = {s["code"] for s in res["signals"]}
        self.assertIn("OIL_SHOCK", codes)
        self.assertIn("PETRODOLLAR_SHOCK", codes)
        self.assertIn("COPPER_GOLD_RISKOFF", codes)
        self.assertIn("DEFENSE_BID", codes)

    def test_calm_geopolitical_regime_scores_high(self) -> None:
        quotes = {
            "brent": {"price": 71.0, "pct_1d": -0.3, "pct_20d": -1.2},
            "wti": {"price": 67.5, "pct_1d": -0.2, "pct_20d": -1.5},
            "gold": {"price": 2650.0, "pct_1d": 0.1, "pct_20d": 0.5},
            "dxy": {"price": 100.5, "pct_1d": -0.1, "pct_20d": -0.8},
            "copper": {"price": 4.65, "pct_1d": 0.8, "pct_20d": 5.5},
            "ita": {"price": 140.0, "pct_1d": 0.2, "pct_20d": 1.0},
            "xle": {"price": 88.0, "pct_1d": 0.0, "pct_20d": 0.5},
        }
        res = compute_geopolitics_assessment(quotes)
        self.assertFalse(res["petrodollar_divergence"])
        self.assertEqual(res["severity"], "LOW")
        self.assertGreaterEqual(res["score"], 70.0)
        self.assertTrue(macro_fetcher._is_valid_source_data("geopolitics", res))
        self.assertFalse(macro_fetcher._is_valid_source_data("geopolitics", {"available": False}))

    def test_high_oil_but_sharp_cooling_avoids_false_red_shock(self) -> None:
        quotes = {
            "brent": {"price": 90.84, "pct_1d": -1.2, "pct_20d": -20.93},
            "wti": {"price": 86.20, "pct_1d": -1.1, "pct_20d": -19.5},
            "gold": {"price": 3668.5, "pct_1d": -0.5, "pct_20d": -9.0},
            "dxy": {"price": 104.01, "pct_1d": 0.2, "pct_20d": 1.93},
            "copper": {"price": 4.40, "pct_1d": 0.1, "pct_20d": -14.9},
            "ita": {"price": 150.0, "pct_1d": -0.3, "pct_20d": -1.5},
            "xle": {"price": 90.0, "pct_1d": -0.6, "pct_20d": -10.25},
        }
        res = compute_geopolitics_assessment(quotes)
        codes = {s["code"] for s in res["signals"]}
        self.assertIn("OIL_COOLING_HIGH", codes)
        self.assertNotIn("OIL_SHOCK", codes)
        self.assertGreaterEqual(res["score"], 50.0)
        self.assertEqual(res["severity"], "ELEVATED")

    def test_cny_devaluation_and_vix_hyg_credit_stress_trigger_signals(self) -> None:
        quotes = {
            "brent": {"price": 75.0, "pct_1d": 0.0, "pct_20d": 0.5},
            "gold": {"price": 2700.0, "pct_1d": 0.1, "pct_20d": 1.0},
            "dxy": {"price": 103.0, "pct_1d": 0.1, "pct_20d": 0.8},
            "cny": {"price": 7.31, "pct_1d": 0.3, "pct_20d": 2.1},
            "hsi": {"price": 19500.0, "pct_1d": -1.2, "pct_20d": -6.5},
            "vix": {"price": 27.4, "pct_1d": 8.0, "pct_20d": 35.0},
            "hyg": {"price": 76.2, "pct_1d": -0.9, "pct_20d": -3.4},
        }
        res = compute_geopolitics_assessment(quotes)
        codes = {s["code"] for s in res["signals"]}
        self.assertIn("CNY_DEVAL_PRESSURE", codes)
        self.assertIn("GLOBAL_CREDIT_FEAR", codes)
        self.assertEqual(res["metrics"]["cny_price"], 7.31)
        self.assertEqual(res["metrics"]["vix_price"], 27.4)


if __name__ == "__main__":
    unittest.main()
