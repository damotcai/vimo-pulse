"""ECC Unit Tests for trading_pro_engine.py (5-Method Short-Term Trading Confluence & Trade Plan)."""

from __future__ import annotations

import unittest

from trading_pro_engine import analyze_trading_bars


def _make_bars(closes: list[float], vol_last_mult: float = 1.0) -> list[dict]:
    bars = []
    for i, c in enumerate(closes):
        o = c * 0.995
        h = c * 1.01
        l = c * 0.988
        vol = 1_000_000 * (vol_last_mult if i == len(closes) - 1 else 1.0)
        bars.append({
            "date": f"2026-{(i // 28) + 1:02d}-{(i % 28) + 1:02d}",
            "open": round(o, 2),
            "high": round(h, 2),
            "low": round(l, 2),
            "close": round(c, 2),
            "volume": vol,
        })
    return bars


class TestTradingProEngine(unittest.TestCase):
    def test_strong_uptrend_breakout_achieves_high_confluence_and_valid_trade_plan(self) -> None:
        # 60 sessions steady base + clean uptrend + final breakout bar with 2.2x volume
        closes = [50.0 + (i * 0.12 if i < 40 else 4.8 + (i - 40) * 0.35) for i in range(60)]
        closes[-1] = closes[-2] * 1.035
        bars = _make_bars(closes, vol_last_mult=2.2)

        res = analyze_trading_bars("CTG", bars, macro_score=38.0)
        self.assertTrue(res["available"])
        self.assertEqual(res["ticker"], "CTG")
        self.assertGreaterEqual(res["confluence"]["bull_count"], 3)
        self.assertGreaterEqual(res["confluence"]["score"], 65.0)
        self.assertIn("BREAKOUT_20D", res["confluence"]["tags"])
        # Macro guard must activate when macro_score < 45
        self.assertIsNotNone(res["confluence"]["macro_guard"])
        # Trade plan sanity: SL < Entry < TP1 < TP2
        tp = res["trade_plan"]
        self.assertLess(tp["stop_loss"], tp["entry"])
        self.assertGreater(tp["tp1"], tp["entry"])
        self.assertGreater(tp["tp2"], tp["tp1"])
        self.assertEqual(len(res["methods"]), 5)

    def test_downtrend_breakdown_flags_avoid_and_low_bull_count(self) -> None:
        closes = [80.0 - i * 0.45 for i in range(60)]
        closes[-1] = closes[-2] * 0.96
        bars = _make_bars(closes, vol_last_mult=2.0)

        res = analyze_trading_bars("VJC", bars, macro_score=65.0)
        self.assertTrue(res["available"])
        self.assertLessEqual(res["confluence"]["bull_count"], 1)
        self.assertEqual(res["confluence"]["tone"], "rose")
        self.assertIsNone(res["confluence"]["macro_guard"])


if __name__ == "__main__":
    unittest.main()
