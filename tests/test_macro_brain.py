"""Unit tests for macro_brain_engine.py — Modern Institutional Macro Reasoning Brain."""
from __future__ import annotations

import unittest

from macro_brain_engine import (
    compute_macro_brain,
    format_brain_telegram_block,
    sync_strategy_allocation_with_brain,
)


def _mock_payload(
    *,
    growth: float = 12.0,
    inflation: float = 12.0,
    monetary: float = 12.0,
    fx: float = 12.0,
    technical: float = 12.0,
    total_score: float = 60.0,
    cycle_score: float = 60.0,
    pulse_score: float = 60.0,
    eg_level: str = "LOW",
    eg_max_equity: float | None = None,
    vni_pe: float = 13.0,
    dep_12m: float = 5.3,
    vcb_sell: float = 25400.0,
    sbv_central: float = 24300.0,
    vni_pct: float = 0.2,
    adv: int = 200,
    dec: int = 150,
    dxy: float = 101.0,
    dxy_pct: float = 0.0,
    oil_state: str = "",
) -> dict:
    return {
        "kpis": {
            "us_cpi": {"value": 2.6},
            "us_core_pce": {"value": 2.5 if inflation >= 11 else 3.26},
            "us_pmi": {"value": 52.0 if growth >= 11 else 47.5},
            "vn_pmi": {"value": 52.5 if growth >= 11 else 48.0},
            "us_unemployment": {"value": 4.1},
            "fed_rate": {"effr": 4.25, "next_meeting": {"cut_prob_pct": 65.0 if monetary >= 12 else 5.0}},
            "usdvnd": {"vcb_sell": vcb_sell, "sbv_central": sbv_central, "dxy": dxy, "dxy_pct": dxy_pct},
        },
        "rates": {"yield_curve": {"latest": {"us10y": 4.1, "spread_10y_2y": 0.35}}},
        "vn_market": {
            "indices": {"VNINDEX": {"close": 1280.0, "pct": vni_pct, "ma50": 1260.0, "ma200": 1220.0, "rsi14": 54.0}},
            "flow": {"foreign_5d_bn": 500.0 if fx >= 11 else -2500.0, "foreign_20d_bn": 1200.0},
        },
        "vn_valuation": {"pe": vni_pe},
        "vn_bank_sector_rates": {
            "commercial_banks": {"summary": {"big4_avg_12m": 4.7, "tmcp_avg_12m": dep_12m}},
            "real_estate_mortgage": {"estimated_floating_rate": dep_12m + 3.8},
        },
        "vn_deriv_breadth": {"breadth": {"advancers": adv, "decliners": dec}},
        "geopolitics": {"score": 40.0, "severity": "MEDIUM", "oil_state": oil_state, "petrodollar_stress": False},
        "strategy": {
            "total_score": total_score,
            "pillars": [
                {"key": "growth", "score": growth},
                {"key": "inflation", "score": inflation},
                {"key": "monetary", "score": monetary},
                {"key": "fx", "score": fx},
                {"key": "technical", "score": technical},
            ],
            "dual_horizon": {
                "cycle_score": cycle_score,
                "pulse_score": pulse_score,
                "quadrant_code": "MAIN_UPTREND",
            },
            "event_guard": {"risk_level": eg_level, "score_penalty": 0.0, "max_equity_pct": eg_max_equity},
        },
    }


class TestMacroBrainEngine(unittest.TestCase):
    def test_six_regimes_classification(self):
        # 1. Goldilocks
        b1 = compute_macro_brain(_mock_payload(growth=15, inflation=15, monetary=14, fx=14, technical=14, total_score=72))
        self.assertEqual(b1["regime"]["code"], "GOLDILOCKS")
        # 2. Early Recovery
        b2 = compute_macro_brain(_mock_payload(growth=9.5, inflation=13, monetary=14, fx=11, technical=11, total_score=58))
        self.assertEqual(b2["regime"]["code"], "EARLY_RECOVERY")
        # 3. Overheating (Hot PMI + Sticky Inflation + Tight Fed)
        b3 = compute_macro_brain(
            _mock_payload(growth=17.2, inflation=9.5, monetary=9.9, fx=8.4, technical=2.0, total_score=47, cycle_score=44, pulse_score=26)
        )
        self.assertEqual(b3["regime"]["code"], "OVERHEATING")
        self.assertTrue(b3["paradox_audit"]["all_passed"])
        self.assertGreaterEqual(b3["paradox_audit"]["triggered_guards"], 1)
        # 4. Stagflation
        b4 = compute_macro_brain(_mock_payload(growth=7.0, inflation=7.0, monetary=8.0, fx=8.0, technical=8.0, total_score=38))
        self.assertEqual(b4["regime"]["code"], "STAGFLATION")
        # 5. Slowdown
        b5 = compute_macro_brain(_mock_payload(growth=9.0, inflation=12.0, monetary=10.0, fx=10.0, technical=10.0, total_score=51))
        self.assertEqual(b5["regime"]["code"], "SLOWDOWN")
        # 6. Liquidity Crisis
        b6 = compute_macro_brain(_mock_payload(eg_level="CRITICAL", total_score=25, cycle_score=35, pulse_score=15))
        self.assertEqual(b6["regime"]["code"], "LIQUIDITY_CRISIS")

    def test_allocation_sums_100_and_respects_event_guard_cap(self):
        b = compute_macro_brain(_mock_payload(growth=15, inflation=15, monetary=14, eg_max_equity=20))
        buckets = b["allocation"]["buckets"]
        self.assertEqual(sum(x["pct"] for x in buckets), 100)
        self.assertLessEqual(b["allocation"]["max_equity_pct"], 20)

    def test_paradox_guards_breadth_fx_erp_oil_cross_asset(self):
        # Breadth illusion + FX near ceiling + thin ERP (PE=20 -> EY=5%, dep=5.5% -> ERP=-0.5%) + Oil cooling + Risk-off sync
        p = _mock_payload(
            growth=14,
            inflation=12,
            monetary=12,
            fx=7.0,
            technical=8.0,
            pulse_score=35,
            vni_pe=20.0,
            dep_12m=5.5,
            vcb_sell=25400.0,
            sbv_central=24300.0,  # ceiling = 25515 -> 99.55%
            vni_pct=0.5,
            adv=120,
            dec=260,
            dxy=104.5,
            dxy_pct=0.6,
            oil_state="OIL_COOLING_HIGH",
        )
        b = compute_macro_brain(p, crypto_btc_24h=-4.2)
        triggered_ids = {c["id"] for c in b["paradox_audit"]["checks"] if c["triggered"]}
        self.assertIn("FX_SBV_GUARD", triggered_ids)
        self.assertIn("ERP_VALUATION_ANCHOR", triggered_ids)
        self.assertIn("BREADTH_ILLUSION", triggered_ids)
        self.assertIn("OIL_MOMENTUM_GUARD", triggered_ids)
        self.assertIn("CROSS_ASSET_SYNC", triggered_ids)
        # ERP < 1.5% must clamp equity <= 35%
        self.assertLessEqual(b["allocation"]["max_equity_pct"], 35)

    def test_transmission_chain_and_scenarios_contract(self):
        b = compute_macro_brain(
            _mock_payload(growth=17.2, inflation=9.5, monetary=9.9, cycle_score=44, pulse_score=26),
            persist_history=False,
        )
        self.assertEqual(len(b["transmission_chain"]), 5)
        self.assertEqual(len(b["scenarios"]), 3)
        self.assertEqual(sum(s["prob_pct"] for s in b["scenarios"]), 100)
        self.assertEqual(b["paradox_audit"]["total_rules"], 8)

    def test_live_schema_event_guard_geopolitics_and_value_trap_guard(self):
        p = _mock_payload(
            growth=17.2,
            inflation=9.5,
            monetary=9.9,
            fx=8.4,
            technical=2.0,
            total_score=47,
            cycle_score=44,
            pulse_score=26,
            vni_pe=6.89,
            dep_12m=5.68,
        )
        # Live schemas from event_risk_engine & geopolitics_engine
        p["strategy"]["event_guard"] = {"severity": "CRITICAL", "equity_cap_pct": 12, "prob_hike": 45.0, "prob_cut": 0.0}
        p["geopolitics"] = {
            "score": 55.0,
            "severity": "HIGH",
            "petrodollar_divergence": {"active": True},
            "signals": [{"code": "OIL_COOLING_HIGH"}],
        }
        b = compute_macro_brain(p, persist_history=False)
        self.assertEqual(b["regime"]["code"], "LIQUIDITY_CRISIS")
        self.assertLessEqual(b["allocation"]["max_equity_pct"], 12)
        triggered = {c["id"] for c in b["paradox_audit"]["checks"] if c["triggered"]}
        self.assertIn("OIL_MOMENTUM_GUARD", triggered)
        self.assertIn("VALUE_TRAP_GUARD", triggered)
        self.assertIn("áp lực vĩ mô", b["transmission_chain"][3]["status"])

    def test_single_source_of_truth_sync_and_telegram_block(self):
        p = _mock_payload(growth=17.2, inflation=9.5, monetary=9.9, cycle_score=44, pulse_score=26, vni_pe=6.89, dep_12m=5.68)
        b = compute_macro_brain(p, persist_history=False)
        strategy = {
            "allocation": [
                {"name": "Cổ phiếu Việt Nam (VN-Index / VN30)", "weight": 28},
                {"name": "Tiền mặt / Tiền gửi / Trái phiếu ngắn hạn", "weight": 38},
                {"name": "Vàng (XAU / SJC · Phòng hộ Lạm phát)", "weight": 19},
                {"name": "Tài sản USD / Hedge Tỷ giá", "weight": 15},
            ]
        }
        clamped = sync_strategy_allocation_with_brain(strategy, b)
        self.assertTrue(clamped)
        self.assertEqual(strategy["allocation"][0]["weight"], b["allocation"]["max_equity_pct"])
        self.assertEqual(sum(x["weight"] for x in strategy["allocation"]), 100)
        tg = format_brain_telegram_block(b)
        self.assertIn("BỘ NÃO VĨ MÔ CIO", tg)
        self.assertIn("Trần Cổ phiếu VN", tg)
        self.assertIn("ERP", tg)

    def test_v2_right_hemisphere_leading_analogs_debate_scorecard(self):
        p = _mock_payload(
            growth=17.2,
            inflation=9.5,
            monetary=9.9,
            fx=8.4,
            technical=2.0,
            total_score=47,
            cycle_score=44,
            pulse_score=26,
            vni_pe=6.89,
            dep_12m=5.68,
            dxy=105.5,
        )
        p["rates"]["yield_curve"]["latest"] = {"yields": {"10Y": 4.93}, "spread_10y_2y": 0.15}
        b = compute_macro_brain(p, persist_history=False)
        self.assertEqual(b["version"], "2.0")
        # 1. Leading vs Lagging: Leading (US10Y 4.93, DXY 105.5, low tech/fx) must be << Lagging (hot PMI)
        ll = b["leading_vs_lagging"]
        self.assertLess(ll["leading_score"], ll["lagging_score"])
        self.assertEqual(ll["signal_code"], "EARLY_WARNING_DOWN")
        # 2. Historical Analogs: Top match for US10Y 4.93 + DXY 105.5 should be Oct 2023 or Apr 2024
        analogs = b["historical_analogs"]
        self.assertEqual(len(analogs), 2)
        self.assertIn(analogs[0]["id"], ("OCT_2023_US10Y_5PCT", "APR_2024_FX_CEILING"))
        self.assertGreaterEqual(analogs[0]["similarity_pct"], 60)
        # 3. Bull vs Bear Debate: 3 bull + 3 bear + deciding + invalidation
        deb = b["bull_bear_debate"]
        self.assertEqual(len(deb["bull_points"]), 3)
        self.assertEqual(len(deb["bear_points"]), 3)
        self.assertTrue(deb["deciding_factor"])
        self.assertTrue(deb["invalidation_rule"])
        # 4. Prediction Scorecard contract
        sc = b["prediction_scorecard"]
        self.assertIn("summary", sc)
        self.assertIn("recent_log", sc)


if __name__ == "__main__":
    unittest.main()
