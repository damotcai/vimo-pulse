import unittest

import cio_dossier_engine


def _sample_bctc(beneish_flagged: bool = False, upside: float = 22.0, f_score: int = 8):
    return {
        "ticker": "FPT",
        "company_name": "CTCP FPT",
        "sector_vi": "Công nghệ Thông tin",
        "exchange": "HOSE",
        "market": {
            "current_price": 120000,
            "market_cap_bn": 180000,
            "pe": 20.5,
            "pb": 4.8,
            "roe": 26.5,
            "roa": 12.1,
            "dividend_yield": 2.1,
        },
        "growth": {
            "rev_cagr_5y": 16.5,
            "npat_cagr_5y": 19.2,
            "rev_yoy_latest_q": 18.0,
            "npat_yoy_latest_q": 21.5,
            "ocf_ttm_bn": 11500,
            "npat_ttm_bn": 9200,
        },
        "scores": {
            "total": 84.0,
            "pure_bctc": 86.0,
            "macro_fit": 78.0,
            "profitability": 90.0,
            "health": 85.0,
            "quality": 88.0,
        },
        "piotroski": {"score": f_score},
        "altman": {"score": 4.2},
        "valuation": {
            "fair_value": 146400,
            "upside_pct": upside,
            "forensics": {"beneish_flagged": beneish_flagged},
        },
        "macro_fusion": {
            "impacts": [
                {
                    "direction": "positive",
                    "title": "Nhu cầu chuyển đổi số & AI toàn cầu tăng tốc",
                    "explanation": "Hợp đồng CNTT nước ngoài duy trì đà tăng hai chữ số.",
                },
                {
                    "direction": "negative",
                    "title": "Biến động tỷ giá Yên Nhật / USD",
                    "explanation": "Ảnh hưởng nhẹ tới doanh thu quy đổi tại thị trường Nhật.",
                },
            ]
        },
    }


class TestCioDossierEngine(unittest.TestCase):
    def test_wide_moat_and_disciplined_buy_when_all_3_pillars_align(self):
        dash = {
            "strategy": {"total_score": 68.0},
            "macro_brain": {
                "regime": {"name_vi": "Tăng trưởng Vàng (Goldilocks)"},
                "allocation": {"max_equity_pct": 60.0},
            },
        }
        wy = {"stage": "ACCUMULATION", "stage_vi": "Tích lũy", "phase_code": "Phase D", "levels": {"ice": 114000}}
        tr = {"price": 120.0, "signal": {"code": "BUY", "label": "Mua theo xu hướng"}, "trade_plan": {"stop_loss": 114.0, "tp1": 138.0, "tp2": 148.0}, "rsi14": 56.2}
        ru = {"items": []}

        res = cio_dossier_engine.build_cio_dossier(
            "FPT",
            dashboard=dash,
            bctc_data=_sample_bctc(beneish_flagged=False, upside=22.0, f_score=8),
            wyckoff_data=wy,
            trading_data=tr,
            rumor_data=ru,
        )

        self.assertTrue(res["available"])
        self.assertEqual(res["qualitative"]["moat"]["code"], "WIDE")
        self.assertGreaterEqual(res["qualitative"]["moat"]["score"], 74.0)
        self.assertEqual(res["positioning"]["verdict_code"], "BUY_DISCIPLINED")
        self.assertEqual(res["positioning"]["checklist_pass"], 5)
        self.assertGreaterEqual(len(res["qualitative"]["catalysts"]), 2)
        self.assertGreaterEqual(len(res["qualitative"]["thesis_killers"]), 3)

    def test_hard_macro_veto_overrides_good_stock_and_caps_position(self):
        dash = {
            "strategy": {"total_score": 40.0},
            "macro_brain": {
                "regime": {"name_vi": "Khủng hoảng Thanh khoản"},
                "allocation": {"max_equity_pct": 15.0},
            },
        }
        wy = {"stage": "ACCUMULATION", "stage_vi": "Tích lũy", "levels": {"ice": 114000}}
        tr = {"price": 120.0, "signal": {"code": "BUY", "label": "Mua"}, "trade_plan": {"stop_loss": 114.0, "tp1": 138.0}}
        ru = {"items": []}

        res = cio_dossier_engine.build_cio_dossier(
            "FPT",
            dashboard=dash,
            bctc_data=_sample_bctc(beneish_flagged=False),
            wyckoff_data=wy,
            trading_data=tr,
            rumor_data=ru,
        )

        self.assertTrue(res["positioning"]["hard_veto"])
        self.assertEqual(res["positioning"]["verdict_code"], "DEFENSIVE_VETO")
        self.assertLessEqual(res["positioning"]["max_single_pos_pct"], 7.0)

    def test_beneish_flag_downgrades_moat_and_adds_killer(self):
        dash = {
            "strategy": {"total_score": 60.0},
            "macro_brain": {"allocation": {"max_equity_pct": 55.0}},
        }
        wy = {"stage": "DISTRIBUTION", "stage_vi": "Phân phối"}
        tr = {"price": 120.0, "signal": {"code": "SELL", "label": "Bán"}}
        ru = {"items": [{"title": "Tin đồn bất lợi", "severity": "HIGH"}]}

        res = cio_dossier_engine.build_cio_dossier(
            "FPT",
            dashboard=dash,
            bctc_data=_sample_bctc(beneish_flagged=True, upside=-15.0, f_score=3),
            wyckoff_data=wy,
            trading_data=tr,
            rumor_data=ru,
        )

        self.assertEqual(res["qualitative"]["moat"]["code"], "NONE")
        self.assertEqual(res["positioning"]["verdict_code"], "AVOID")
        self.assertEqual(res["positioning"]["max_single_pos_pct"], 0.0)
        killer_rules = " ".join(k["rule"] for k in res["qualitative"]["thesis_killers"])
        self.assertIn("Beneish", killer_rules)


if __name__ == "__main__":
    unittest.main()
