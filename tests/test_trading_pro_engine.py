"""ECC Unit Tests for trading_pro_engine.py (v20 — EMA 34/89/100/200 & 6-Flag Extreme Danger Radar)."""

from __future__ import annotations

import unittest

from trading_pro_engine import analyze_trading_bars


def _make_bars(closes: list[float], vol_last_mult: float = 1.0, rising_vol_on_down: bool = False) -> list[dict]:
    bars = []
    for i, c in enumerate(closes):
        o = c * 0.996 if (i == 0 or c >= closes[i - 1]) else c * 1.012
        h = max(o, c) * 1.008
        l = min(o, c) * 0.992
        vol = 1_000_000.0
        if rising_vol_on_down and i > 0 and c < closes[i - 1]:
            vol = 1_000_000.0 + i * 50_000.0
        if i == len(closes) - 1:
            vol = vol * vol_last_mult
        bars.append({
            "date": f"2026-{(i // 28) + 1:02d}-{(i % 28) + 1:02d}",
            "open": round(o, 2),
            "high": round(h, 2),
            "low": round(l, 2),
            "close": round(c, 2),
            "volume": round(vol, 1),
        })
    return bars


class TestTradingProEngine(unittest.TestCase):
    def test_perfect_bull_ema34_89_100_200_and_breakout(self) -> None:
        # 230 sessions steady uptrend so EMA 34, 89, 100, 200 are all populated & aligned
        closes = [40.0 + i * 0.14 for i in range(230)]
        closes[-1] = closes[-2] * 1.032
        bars = _make_bars(closes, vol_last_mult=2.2)

        res = analyze_trading_bars("CTG", bars, macro_score=38.0)
        self.assertTrue(res["available"])
        emas = res["emas"]
        self.assertIsNotNone(emas["ema34"])
        self.assertIsNotNone(emas["ema89"])
        self.assertIsNotNone(emas["ema200"])
        self.assertNotIn("ema100", emas)
        self.assertGreater(emas["ema34"], emas["ema89"])
        self.assertGreater(emas["ema89"], emas["ema200"])
        self.assertIn("PERFECT BULL", emas["stack_label"])
        self.assertFalse(res["extreme_danger"]["active"])
        self.assertGreaterEqual(res["confluence"]["bull_count"], 3)
        self.assertIn("BREAKOUT_20D", res["confluence"]["tags"])
        # Trade plan sanity: SL < Entry < TP1 < TP2
        tp = res["trade_plan"]
        self.assertLess(tp["stop_loss"], tp["entry"])
        self.assertGreater(tp["tp1"], tp["entry"])
        self.assertGreater(tp["tp2"], tp["tp1"])

    def test_extreme_danger_crash_radar_triggers_on_full_bear_and_distribution(self) -> None:
        # 230 sessions downtrend + breakdown bar with heavy volume + red macro resonance
        closes = [120.0 - i * 0.25 for i in range(230)]
        closes[-1] = closes[-2] * 0.955
        bars = _make_bars(closes, vol_last_mult=2.3, rising_vol_on_down=True)

        res = analyze_trading_bars("VJC", bars, macro_score=26.0)
        self.assertTrue(res["available"])
        ed = res["extreme_danger"]
        self.assertTrue(ed["active"])
        self.assertEqual(ed["level"], "CRITICAL")
        self.assertGreaterEqual(ed["flags_count"], 4)
        flag_codes = {f["code"] for f in ed["flags"]}
        self.assertIn("FULL_BEAR_EMA", flag_codes)
        self.assertIn("BREAKDOWN_20D", flag_codes)
        self.assertIn("MACRO_RED_RESONANCE", flag_codes)
        self.assertIn("EXTREME_DANGER", res["confluence"]["tags"])
        self.assertEqual(res["confluence"]["tone"], "rose")

    def test_chart_bars_export_all_three_emas(self) -> None:
        closes = [50.0 + i * 0.08 for i in range(220)]
        bars = _make_bars(closes)
        res = analyze_trading_bars("SAB", bars, macro_score=55.0)
        last_bar = res["chart"][-1]
        for k in ("ema34", "ema89", "ema200"):
            self.assertIn(k, last_bar)
            self.assertIsNotNone(last_bar[k])
        self.assertNotIn("ema100", last_bar)


if __name__ == "__main__":
    unittest.main()
