"""ECC Unit & Integration Tests for event_risk_engine.py & FOMC Shock Guard integration."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from event_risk_engine import compute_event_shock_guard, find_next_fomc_or_key_event
from macro_fetcher import compute_investment_strategy

VN_TZ = timezone(timedelta(hours=7))


class TestEventRiskEngine(unittest.TestCase):
    def test_fomc_countdown_from_live_calendar_and_official_fallback(self) -> None:
        now = datetime(2026, 11, 29, 11, 0, tzinfo=VN_TZ)
        cal = {
            "events": [
                {"title": "Quyết định Lãi suất Fed (FOMC)", "date_ymd": "2026-12-10", "date_vn": "10/12/2026", "time_vn": "02:00"},
            ]
        }
        ev = find_next_fomc_or_key_event(cal, now_vn=now)
        self.assertEqual(ev["kind"], "FOMC")
        self.assertEqual(ev["days_until"], 11)
        self.assertEqual(ev["source"], "live_calendar")

        # Empty calendar falls back cleanly to official Dec 10, 2026 FOMC date
        ev_fb = find_next_fomc_or_key_event({"events": []}, now_vn=now)
        self.assertEqual(ev_fb["kind"], "FOMC")
        self.assertEqual(ev_fb["date_ymd"], "2026-12-10")
        self.assertEqual(ev_fb["days_until"], 11)

    def test_nonlinear_hike_shock_with_vn_resonance_caps_equity_and_penalizes_score(self) -> None:
        now = datetime(2026, 11, 29, 11, 0, tzinfo=VN_TZ)
        fw = {"contracts": [{"prob_hike": 72.0, "prob_cut": 0.0, "prob_hold": 28.0, "bias": "Nâng lãi suất"}]}
        vnmfx = {
            "interbank": {"latest": {"on": 6.1}},
            "fx_tiers": {"latest": {"spread_free_bank_pct": 2.04}},
        }
        eg = compute_event_shock_guard(fw, vnmfx, {"events": []}, us_cpi=3.7, us_core_pce=3.26, now_vn=now)
        self.assertTrue(eg["active"])
        self.assertEqual(eg["severity"], "CRITICAL")
        self.assertGreaterEqual(eg["score_penalty"], 10.0)
        self.assertLessEqual(eg["equity_cap_pct"], 20)
        self.assertEqual(len(eg["scenarios"]), 3)
        self.assertIn("SELL THE RUMOR", eg["priced_in_note"].upper())

    def test_calm_dovish_regime_applies_zero_penalty(self) -> None:
        now = datetime(2026, 11, 29, 11, 0, tzinfo=VN_TZ)
        fw = {"contracts": [{"prob_hike": 0.0, "prob_cut": 65.0, "prob_hold": 35.0, "bias": "Hạ lãi suất"}]}
        vnmfx = {"interbank": {"latest": {"on": 3.2}}, "fx_tiers": {"latest": {"spread_free_bank_pct": 0.4}}}
        eg = compute_event_shock_guard(fw, vnmfx, {"events": []}, us_cpi=2.3, us_core_pce=2.2, now_vn=now)
        self.assertEqual(eg["score_penalty"], 0.0)
        self.assertIsNone(eg["equity_cap_pct"])
        self.assertEqual(eg["severity"], "LOW")

    def test_strategy_engine_applies_fomc_shock_penalty_and_equity_cap(self) -> None:
        fomc_dt = datetime.now(VN_TZ) + timedelta(days=2)
        base_payload = {
            "kpis": {"us_cpi": {"value": 3.7}, "us_core_pce": {"value": 3.26}, "vn_pmi": {"value": 52.0}, "us_pmi": {"value": 51.0, "services": 52.0}},
            "inflation": {"vn_cpi_latest": {"yoy": 3.5}},
            "fedwatch": {"contracts": [{"prob_hike": 75.0, "prob_cut": 0.0, "prob_hold": 25.0, "bias": "Nâng lãi suất"}]},
            "rates": {"yield_curve": {"latest": {"spread_10y_2y": 0.2}}},
            "fx": {"dxy": {"price": 104.2}, "vix": 23.0},
            "vcb": {"usd": {"sell": 26030}},
            "sbv": {"available": True, "ceiling": 26971},
            "vn_market": {"indices": {"VNINDEX": {"close": 1653.9, "ma20": 1711, "ma50": 1736, "ma200": 1781, "rsi14": 35}}, "flow": {"foreign_5d_bn": -6500}, "sectors": []},
            "vn_money_fx": {"interbank": {"latest": {"on": 6.1}}, "fx_tiers": {"latest": {"spread_free_bank_pct": 2.04}}},
            "calendar": {"events": [{"title": "Quyết định Lãi suất Fed (FOMC)", "date_ymd": fomc_dt.strftime("%Y-%m-%d"), "date_vn": fomc_dt.strftime("%d/%m/%Y"), "time_vn": "02:00"}]},
        }
        st = compute_investment_strategy(base_payload)
        self.assertIn("event_guard", st)
        self.assertLess(st["total_score"], st["raw_total_score"])
        eq_alloc = next(a for a in st["allocation"] if a["key"] == "vn_equity")
        self.assertLessEqual(eq_alloc["weight"], 20)
        self.assertEqual(sum(a["weight"] for a in st["allocation"]), 100)


if __name__ == "__main__":
    unittest.main()
