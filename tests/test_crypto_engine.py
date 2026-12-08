"""Unit tests for Crypto & Exchange Tokens Engine (v31)."""

from __future__ import annotations

import unittest
from unittest.mock import patch

import crypto_engine as ce


class CryptoEngineTests(unittest.TestCase):
    def test_coin_meta_has_4_majors_and_7_exchanges(self):
        majors = [c for c in ce.COIN_META if c["group"] == "MAJOR"]
        exchanges = [c for c in ce.COIN_META if c["group"] == "EXCHANGE"]
        self.assertEqual([c["symbol"] for c in majors], ["BTC", "ETH", "SOL", "XRP"])
        self.assertEqual([c["symbol"] for c in exchanges], ["BNB", "OKB", "BGB", "CRO", "KCS", "GT", "MX"])

    def test_fng_labels_and_tones(self):
        lbl, tone = ce._fng_label_vi(18)
        self.assertEqual(tone, "bad")
        self.assertIn("Sợ hãi tột độ", lbl)
        lbl2, tone2 = ce._fng_label_vi(68)
        self.assertEqual(tone2, "good")
        self.assertIn("Tham lam", lbl2)

    def test_overview_assembles_majors_exchanges_and_usdt_spread(self):
        fake_cg = {
            "bitcoin": {"price_usd": 92000.0, "chg_24h_pct": 2.5, "chg_7d_pct": 5.1, "market_cap_usd": 1.8e12, "volume_24h_usd": 3.5e10},
            "ethereum": {"price_usd": 3400.0, "chg_24h_pct": -1.2, "chg_7d_pct": 1.0, "market_cap_usd": 4.1e11, "volume_24h_usd": 1.8e10},
            "solana": {"price_usd": 210.0, "chg_24h_pct": 4.0, "chg_7d_pct": 8.0, "market_cap_usd": 9.8e10, "volume_24h_usd": 5.0e9},
            "ripple": {"price_usd": 2.1, "chg_24h_pct": 1.1, "chg_7d_pct": 3.2, "market_cap_usd": 1.2e11, "volume_24h_usd": 4.0e9},
            "binancecoin": {"price_usd": 680.0, "chg_24h_pct": 1.8, "chg_7d_pct": 4.5, "market_cap_usd": 9.9e10, "volume_24h_usd": 2.1e9},
            "okb": {"price_usd": 54.0, "chg_24h_pct": 0.9, "chg_7d_pct": 2.0, "market_cap_usd": 3.2e9, "volume_24h_usd": 5.0e7},
        }
        with (
            patch.object(ce, "_fetch_binance_fallback", return_value={}),
            patch.object(ce, "_fetch_coingecko_markets", return_value=fake_cg),
            patch.object(ce, "_fetch_coingecko_global", return_value={"total_mcap_t": 3.2, "btc_dominance_pct": 56.4, "eth_dominance_pct": 12.8}),
            patch.object(ce, "_fetch_fear_greed", return_value={"value": 32, "label_vi": "Sợ hãi (Thận trọng)", "tone": "warn"}),
            patch.object(ce, "_fetch_usdt_vnd", return_value=26600.0),
            patch.object(ce, "_get_vcb_usd_sell", return_value=26280.0),
        ):
            res = ce.get_crypto_overview(force=True)
            self.assertTrue(res["available"])
            self.assertEqual(len(res["majors"]), 4)
            self.assertEqual(len(res["exchanges"]), 7)
            self.assertEqual(res["usdt_vnd"]["spread_vnd"], 320)
            btc = next(c for c in res["majors"] if c["symbol"] == "BTC")
            self.assertEqual(btc["price_usd"], 92000.0)


if __name__ == "__main__":
    unittest.main()
