"""ECC Unit Tests for vn_rates_sector_engine.py (Commercial Bank Deposit Rates & Rate vs Sector Matrix)."""

from __future__ import annotations

import unittest

from vn_rates_sector_engine import (
    build_rate_vs_sector_matrix,
    summarize_bank_deposit_rates,
)


class TestVnRatesSectorEngine(unittest.TestCase):
    def test_high_deposit_rate_stress_classifies_big4_vs_tmcp(self) -> None:
        banks = [
            {"bank": "Vietcombank", "group": "BIG4", "m3": 2.4, "m6": 3.0, "m12": 5.3, "m24": 5.4},
            {"bank": "BIDV", "group": "BIG4", "m3": 2.4, "m6": 3.0, "m12": 5.4, "m24": 5.5},
            {"bank": "Bac A Bank", "group": "TMCP_OTHER", "m3": 4.75, "m6": 6.55, "m12": 6.6, "m24": 6.45},
            {"bank": "PVcomBank", "group": "TMCP_OTHER", "m3": 4.5, "m6": 6.2, "m12": 6.55, "m24": 6.6},
            {"bank": "Techcombank", "group": "TMCP_TOP", "m3": 4.0, "m6": 5.2, "m12": 5.9, "m24": 6.0},
        ]
        res = summarize_bank_deposit_rates(banks)
        self.assertTrue(res["available"])
        s = res["summary"]
        self.assertEqual(s["big4_avg_12m"], 5.35)
        self.assertGreater(s["tmcp_avg_12m"], s["big4_avg_12m"])
        self.assertEqual(s["level"], "HIGH")
        self.assertEqual(s["banks_above_6pct_count"], 2)
        self.assertEqual(s["highest_12m"]["bank"], "Bac A Bank")
        ladder = res["rate_ladder"]
        self.assertGreater(ladder["online_est_low"], s["tmcp_avg_12m"])
        self.assertGreaterEqual(ladder["lending_bds_low"], 9.5)

    def test_rate_vs_sector_correlation_detects_inverse_real_estate(self) -> None:
        # Synthetic inverse relationship: as deposit_13m rises, VNREAL falls
        dep_series = [{"date": f"2026-01-{d:02d}", "deposit_13m": 4.5 + d * 0.1} for d in range(1, 25)]
        ib_series = [{"date": f"2026-01-{d:02d}", "on": 3.5 + d * 0.12} for d in range(1, 25)]
        vnreal = [{"date": f"2026-01-{d:02d}", "close": 3500.0 - d * 35.0} for d in range(1, 25)]

        mat = build_rate_vs_sector_matrix({"VNREAL": vnreal}, ib_series, dep_series)
        self.assertTrue(mat["available"])
        real = mat["sectors"]["VNREAL"]
        self.assertLess(real["corr_deposit_13m"], -0.95)
        self.assertLess(real["corr_interbank_on"], -0.95)
        self.assertEqual(len(real["series"]), 24)


if __name__ == "__main__":
    unittest.main()
