"""Unit tests for Sector Money Flow Rotation Engine (v32)."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

import sector_flow_engine as sfe


class SectorFlowTests(unittest.TestCase):
    def test_market_hours_detection(self):
        vn = timezone(timedelta(hours=7))
        # Monday 10:15 -> OPEN
        self.assertTrue(sfe.is_vn_market_open(datetime(2026, 12, 7, 10, 15, tzinfo=vn)))
        # Monday 12:15 (lunch) -> CLOSED
        self.assertFalse(sfe.is_vn_market_open(datetime(2026, 12, 7, 12, 15, tzinfo=vn)))
        # Monday 14:10 -> OPEN
        self.assertTrue(sfe.is_vn_market_open(datetime(2026, 12, 7, 14, 10, tzinfo=vn)))
        # Saturday 10:15 -> CLOSED
        self.assertFalse(sfe.is_vn_market_open(datetime(2026, 12, 12, 10, 15, tzinfo=vn)))

    def test_build_sector_money_flow_ranking_and_shares(self):
        stock_map = {
            "FPT": {"ticker": "FPT", "price": 135.0, "price_vnd": 135000, "val_bn": 800.0, "vol_ratio": 1.6, "chg_1d_pct": 3.2, "chg_5d_pct": 6.5, "chg_20d_pct": 12.0, "date": "2026-12-11"},
            "CMG": {"ticker": "CMG", "price": 52.0, "price_vnd": 52000, "val_bn": 200.0, "vol_ratio": 1.4, "chg_1d_pct": 2.4, "chg_5d_pct": 5.0, "chg_20d_pct": 8.0, "date": "2026-12-11"},
            "VHM": {"ticker": "VHM", "price": 40.0, "price_vnd": 40000, "val_bn": 500.0, "vol_ratio": 1.5, "chg_1d_pct": -3.1, "chg_5d_pct": -6.0, "chg_20d_pct": -10.0, "date": "2026-12-11"},
            "DIG": {"ticker": "DIG", "price": 20.0, "price_vnd": 20000, "val_bn": 500.0, "vol_ratio": 1.3, "chg_1d_pct": -2.5, "chg_5d_pct": -5.0, "chg_20d_pct": -8.0, "date": "2026-12-11"},
        }
        res = sfe.build_sector_money_flow(stock_map)
        self.assertTrue(res["available"])
        self.assertEqual(len(res["sectors"]), 2)
        self.assertEqual(res["total_val_bn"], 2000.0)
        self.assertEqual(res["top_inflow"]["id"], "TECH")
        self.assertEqual(res["top_inflow"]["status_code"], "STRONG_INFLOW")
        self.assertEqual(res["top_outflow"]["id"], "BDS")
        self.assertEqual(res["top_outflow"]["status_code"], "OUTFLOW")
        self.assertAlmostEqual(res["top_inflow"]["val_share_pct"], 50.0, places=1)

    def test_10_core_sectors_configured(self):
        self.assertEqual(len(sfe.SECTOR_BASKETS), 10)


if __name__ == "__main__":
    unittest.main()
