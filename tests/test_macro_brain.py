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
        self.assertEqual(b["paradox_audit"]["total_rules"], 9)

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
        self.assertEqual(b["version"], "3.0")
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

    def test_derivatives_expiry_radar_calendar_and_bias(self):
        from datetime import date
        from macro_brain_v2_reasoning import compute_derivatives_expiry_radar
        reg = {"code": "OVERHEATING", "short": "Quá nhiệt · Tiền đắt"}
        # Dec 2026: 3rd Thursday is 2026-12-17. On Mon 2026-12-14 -> EXPIRY_WEEK (3 days until)
        m_dump = {
            "vn30f_close": 1765.0,
            "vn30_close": 1756.0,
            "vn30f_basis": 9.0,  # high positive basis -> arbitrage dump risk
            "foreign_5d_bn": -2500.0,
            "vn30_ma20": 1780.0,
            "vn30_ma50": 1830.0,
            "vn30_rsi": 40.0,
            "vn30_pct": -0.95,
            "vni_pct": -0.30,
            "vn30f_vol_ratio": 1.35,
        }
        r1 = compute_derivatives_expiry_radar(m_dump, reg, today_d=date(2026, 12, 14))
        self.assertEqual(r1["next_expiry_ymd"], "2026-12-17")
        self.assertEqual(r1["window_state"], "EXPIRY_WEEK")
        self.assertEqual(r1["days_until"], 3)
        self.assertEqual(r1["bias_code"], "PILLAR_DUMP_DOWN")
        self.assertGreaterEqual(r1["push_down_prob_pct"], 58)

        # Short squeeze case: deep negative basis (-9.5) + foreign buying + above MAs
        m_sq = {
            "vn30f_close": 1790.5,
            "vn30_close": 1800.0,
            "vn30f_basis": -9.5,
            "foreign_5d_bn": 1500.0,
            "vn30_ma20": 1760.0,
            "vn30_ma50": 1740.0,
            "vn30_rsi": 55.0,
            "vn30_pct": 0.4,
            "vni_pct": 0.3,
            "vn30f_vol_ratio": 1.1,
        }
        r2 = compute_derivatives_expiry_radar(m_sq, reg, today_d=date(2026, 12, 17))
        self.assertEqual(r2["window_state"], "EXPIRY_DAY")
        self.assertEqual(r2["bias_code"], "SHORT_SQUEEZE_UP")

        # Post-expiry Friday payback
        r3 = compute_derivatives_expiry_radar(m_sq, reg, today_d=date(2026, 12, 18))
        self.assertEqual(r3["window_state"], "POST_EXPIRY_PAYBACK")
        self.assertEqual(r3["next_expiry_ymd"], "2027-01-21")

    def test_v3_trainer_sector_bridge_black_swan_and_simulator(self):
        from macro_brain_v3_trainer import (
            build_brain_sector_execution_bridge,
            scan_black_swan_and_news_narrative,
            simulate_macro_shock,
            train_brain_on_history,
        )
        # 1. Walk-forward trainer on synthetic 120-bar crash & recovery series
        series = []
        px = 1200.0
        for i in range(120):
            if i < 40:
                px *= 1.004
            elif i < 80:
                px *= 0.991  # sharp drawdown
            else:
                px *= 1.005
            series.append({"date": f"2026-{(i // 28) + 1:02d}-{(i % 28) + 1:02d}", "c": round(px, 2)})
        p = _mock_payload()
        p["vn_market"]["indices"]["VNINDEX"]["series"] = series
        tr = train_brain_on_history(p, persist=False)
        self.assertTrue(tr["trained"])
        self.assertGreaterEqual(tr["sessions_trained"], 60)
        self.assertGreaterEqual(tr["drawdown_saved_pct"], 0.0)

        # 2. Brain x Sector Bridge
        mock_flow = {
            "sectors": [
                {"code": "VNENE", "name": "Dầu khí", "flow_score": 68.0, "avg_pct_1d": 2.1, "stocks": [{"ticker": "PVS"}]},
                {"code": "VNREAL", "name": "BĐS", "flow_score": 32.0, "avg_pct_1d": -1.8, "stocks": [{"ticker": "VHM"}]},
            ]
        }
        br = build_brain_sector_execution_bridge({"code": "OVERHEATING", "short": "Quá nhiệt"}, sector_flow_data=mock_flow)
        self.assertTrue(br["available"])
        self.assertEqual(br["convergence_leaders"][0]["code"], "VNENE")
        self.assertEqual(br["double_avoid"][0]["code"], "VNREAL")

        # 3. Black-Swan News Scanner (no false positives on generic bonds or VN SBV -> China!)
        p["news"] = {
            "global": [
                {"title": "US announces new tariff hike amid Middle East oil surge"},
                {"title": "Vay vốn từ thị trường trái phiếu: Các chính phủ yếu khó cạnh tranh AI"},
                {"title": "Dragon Capital: NHNN bơm tiền mạnh nhất từ đầu năm, lãi suất có cơ hội hạ nhiệt"},
            ]
        }
        sw = scan_black_swan_and_news_narrative(p)
        self.assertGreaterEqual(sw["risk_hits"], 2)
        cat_ids = {c["id"] for c in sw["catalysts"]}
        self.assertIn("VN_SBV_LIQUIDITY", cat_ids)
        self.assertNotIn("CHINA_STIMULUS", cat_ids)
        self.assertNotIn("BANKING_CREDIT_STRESS", cat_ids)

        # 4. Interactive Stress-Test Simulator
        sim_shock = simulate_macro_shock(p, us10y=5.3, dxy=108.5, core_pce=3.6, fx_ceiling_ratio=99.8, vni_above_ma50=False)
        self.assertEqual(sim_shock["regime"]["code"], "LIQUIDITY_CRISIS")
        self.assertLessEqual(sim_shock["allocation"]["max_equity_pct"], 15)
        sim_pivot = simulate_macro_shock(p, us10y=3.7, dxy=98.5, core_pce=2.2, fx_ceiling_ratio=95.5, vni_above_ma50=True)
        self.assertIn(sim_pivot["regime"]["code"], ("GOLDILOCKS", "EARLY_RECOVERY"))
        self.assertGreaterEqual(sim_pivot["allocation"]["max_equity_pct"], 60)

        # 5. Daily Self-Learning Cycle contract & Position Sizing / USD bucket (no Crypto)
        from macro_brain_v3_trainer import run_daily_self_learning_cycle
        dl = run_daily_self_learning_cycle(p, persist=False)
        self.assertTrue(dl["learned"])
        self.assertIn("calibrated_weights", dl["entry"])
        self.assertGreaterEqual(dl["entry"]["sessions_trained"], 60)

        # Verify Crypto removed from Brain allocation & replaced with USD, plus Position Sizing present
        b_alloc = compute_macro_brain(p, persist_history=False)["allocation"]
        keys = {x["key"] for x in b_alloc["buckets"]}
        self.assertIn("usd", keys)
        self.assertNotIn("crypto", keys)
        self.assertIn("position_sizing", b_alloc)

        # Verify Fusion veto triggers when brain_max_equity <= 20 even if macro_score == 46
        import fusion_engine as fe
        tier = fe._classify_triple_convergence(
            triple_score=80.0,
            bctc_score=82.0,
            macro_fit=70.0,
            upside_pct=25.0,
            wy_stage="MARKUP",
            wy_score=80.0,
            macro_score=46.0,
            latest_ev_kind="bull",
            brain_max_equity=15.0,
        )
        self.assertNotIn(tier["tier_code"], ("DIAMOND", "ACCUMULATE"))


if __name__ == "__main__":
    unittest.main()
