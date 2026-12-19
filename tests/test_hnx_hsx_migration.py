import unittest

import macro_fetcher
import sector_flow_engine


class TestHnxToHsxMigrationGuards(unittest.TestCase):
    def test_hnx_active_before_merge_returns_false(self):
        major = {
            "VNINDEX": {"available": True, "date": "2026-12-25"},
            "HNX": {"available": True, "date": "2026-12-25"},
        }
        self.assertFalse(macro_fetcher._detect_hnx_merged_to_hsx(major))

    def test_hnx_stale_3_days_behind_vni_triggers_merged(self):
        major = {
            "VNINDEX": {"available": True, "date": "2026-12-30"},
            "HNX": {"available": True, "date": "2026-12-25"},
        }
        self.assertTrue(macro_fetcher._detect_hnx_merged_to_hsx(major))

    def test_hnx_unavailable_while_vni_live_triggers_merged(self):
        major = {
            "VNINDEX": {"available": True, "date": "2026-12-28"},
            "HNX": {"available": False},
        }
        self.assertTrue(macro_fetcher._detect_hnx_merged_to_hsx(major))

    def test_vni_unavailable_does_not_false_trigger_merged(self):
        major = {
            "VNINDEX": {"available": False},
            "HNX": {"available": False},
        }
        self.assertFalse(macro_fetcher._detect_hnx_merged_to_hsx(major))

    def test_sector_flow_excludes_stale_transferring_stock_from_daily_metrics(self):
        # PVS đang tạm ngừng giao dịch để chuyển từ HNX sang HSX (nến cũ 2026-12-24)
        stock_map = {
            "GAS": {"ticker": "GAS", "price": 75.0, "price_vnd": 75000, "val_bn": 120.0, "vol_ratio": 1.2, "chg_1d_pct": 1.5, "chg_5d_pct": 3.0, "chg_20d_pct": 5.0, "date": "2026-12-28"},
            "PVD": {"ticker": "PVD", "price": 28.0, "price_vnd": 28000, "val_bn": 180.0, "vol_ratio": 1.4, "chg_1d_pct": 2.5, "chg_5d_pct": 4.0, "chg_20d_pct": 6.0, "date": "2026-12-28"},
            "PLX": {"ticker": "PLX", "price": 42.0, "price_vnd": 42000, "val_bn": 90.0, "vol_ratio": 1.0, "chg_1d_pct": 0.5, "chg_5d_pct": 1.0, "chg_20d_pct": 2.0, "date": "2026-12-28"},
            "PVS": {"ticker": "PVS", "price": 38.0, "price_vnd": 38000, "val_bn": 250.0, "vol_ratio": 2.5, "chg_1d_pct": -6.0, "chg_5d_pct": -4.0, "chg_20d_pct": -3.0, "date": "2026-12-24"},
        }
        res = sector_flow_engine.build_sector_money_flow(stock_map)
        oil = next(s for s in res["sectors"] if s["id"] == "OIL")
        # Tổng giá trị chỉ cộng 3 mã active (120 + 180 + 90 = 390), không cộng 250 tỷ cũ của PVS
        self.assertAlmostEqual(oil["val_bn"], 390.0, places=1)
        # Trung bình chg_1d là (1.5 + 2.5 + 0.5)/3 = 1.5%, không bị -6.0% cũ của PVS kéo âm
        self.assertAlmostEqual(oil["chg_1d_pct"], 1.5, places=2)
        # PVS (val_bn=0) tự động tụt khỏi top 3 leaders đang giao dịch (PVD, GAS, PLX)
        leader_tickers = [m["ticker"] for m in oil["leaders"]]
        self.assertNotIn("PVS", leader_tickers)

        # Kiểm tra trường hợp ngành chỉ có 2 mã (GAS active + PVS suspended) -> PVS vẫn hiện cờ suspended_transfer
        res_small = sector_flow_engine.build_sector_money_flow({"GAS": stock_map["GAS"], "PVS": stock_map["PVS"]})
        oil_small = next(s for s in res_small["sectors"] if s["id"] == "OIL")
        pvs_entry = next(m for m in oil_small["leaders"] if m["ticker"] == "PVS")
        self.assertTrue(pvs_entry["suspended_transfer"])
        self.assertEqual(pvs_entry["val_bn"], 0.0)

    def test_sector_flow_reincludes_pvs_once_trading_resumes_on_hsx(self):
        stock_map = {
            "GAS": {"ticker": "GAS", "price": 75.0, "price_vnd": 75000, "val_bn": 100.0, "vol_ratio": 1.0, "chg_1d_pct": 1.0, "chg_5d_pct": 2.0, "chg_20d_pct": 3.0, "date": "2026-12-29"},
            "PVS": {"ticker": "PVS", "price": 39.0, "price_vnd": 39000, "val_bn": 200.0, "vol_ratio": 1.5, "chg_1d_pct": 3.0, "chg_5d_pct": 4.0, "chg_20d_pct": 5.0, "date": "2026-12-29"},
        }
        res = sector_flow_engine.build_sector_money_flow(stock_map)
        oil = next(s for s in res["sectors"] if s["id"] == "OIL")
        self.assertAlmostEqual(oil["val_bn"], 300.0, places=1)
        self.assertAlmostEqual(oil["chg_1d_pct"], 2.0, places=2)
        pvs_entry = next(m for m in oil["leaders"] if m["ticker"] == "PVS")
        self.assertFalse(pvs_entry["suspended_transfer"])


if __name__ == "__main__":
    unittest.main()
