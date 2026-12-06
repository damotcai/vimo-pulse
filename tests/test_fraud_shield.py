"""Unit tests for Corporate Integrity Shield & Early Leak Detection Engine."""

from __future__ import annotations

import unittest

import fraud_shield_engine as fse


def _make_clean_bars(n: int = 60, base: float = 50.0, vol: float = 1_000_000.0) -> list[dict]:
    bars = []
    px = base
    for i in range(n):
        px = round(px * 1.002, 2)
        bars.append({
            "date": f"2026-{(i // 28) + 1:02d}-{(i % 28) + 1:02d}",
            "open": round(px * 0.997, 2),
            "high": round(px * 1.006, 2),
            "low": round(px * 0.995, 2),
            "close": px,
            "volume": vol,
        })
    return bars


class FraudShieldTests(unittest.TestCase):
    def test_pnj_default_blacklist_veto(self):
        # Ensure PNJ is seeded in blacklist
        bl = fse.get_blacklist()
        tickers = [x["ticker"] for x in bl]
        self.assertIn("PNJ", tickers)

        res = fse.analyze_corporate_integrity("PNJ", bars=_make_clean_bars(), fetch_news=False, force=True)
        self.assertTrue(res["blacklisted"])
        self.assertTrue(res["veto_buy"])
        self.assertEqual(res["verdict_code"], "VETO_BLACKLIST")
        self.assertEqual(res["integrity_score"], 0)
        self.assertEqual(res["danger_index"], 100)
        self.assertEqual(res["early_leak"]["leak_level"], "BLACKLIST_OVERRIDE")

    def test_rumor_classification_and_user_rumor_crud(self):
        c1 = fse._classify_text("PNJ nghi vấn bán kim cương đểu hàng giả")
        self.assertTrue(c1["matched"])
        self.assertEqual(c1["category"], "PRODUCT_FRAUD")

        c2 = fse._classify_text("Đội lái úp bô xả hàng nhóm Facebook lùa gà")
        self.assertEqual(c2["category"], "MARKET_MANIPULATION")

        c3 = fse._classify_text("PAN - tin xấu đã được đính chính trên F319")
        self.assertEqual(c3["category"], "RUMOR_SOCIAL")

        items = fse.add_user_rumor("ZZZ", "Nhóm Facebook đồn đội lái úp bô xả hàng", "Facebook / Đội nhóm")
        added = [x for x in items if x["ticker"] == "ZZZ"]
        self.assertTrue(len(added) >= 1)
        fse.delete_user_rumor(added[0]["id"])
        after = [x for x in fse.get_user_rumors() if x["id"] == added[0]["id"]]
        self.assertEqual(after, [])

    def test_blacklist_add_and_remove(self):
        fse.add_to_blacklist("ZZZ", "Test gian lận", category="PRODUCT_FRAUD")
        self.assertIsNotNone(fse.is_blacklisted("ZZZ"))
        fse.remove_from_blacklist("ZZZ")
        self.assertIsNone(fse.is_blacklisted("ZZZ"))

    def test_clean_uptrend_no_leak(self):
        bars = _make_clean_bars(60)
        leak = fse.detect_early_leak_signals("FPT", bars=bars)
        self.assertTrue(leak["available"])
        self.assertEqual(leak["leak_score"], 0)
        self.assertEqual(leak["leak_level"], "NONE")
        self.assertEqual(leak["signals"], [])

    def test_abnormal_dump_and_gap_down_triggers_high_leak_veto(self):
        bars = _make_clean_bars(60, base=100.0, vol=1_000_000.0)
        # Inject insider stealth distribution + gap down + abnormal dump on last 4 sessions
        for idx in (-4, -3, -2):
            prev_c = bars[idx - 1]["close"]
            bars[idx]["open"] = round(prev_c * 0.998, 2)
            bars[idx]["close"] = round(prev_c * 0.985, 2)
            bars[idx]["high"] = round(prev_c * 1.001, 2)
            bars[idx]["low"] = round(prev_c * 0.982, 2)
            bars[idx]["volume"] = 1_600_000.0

        prev_c = bars[-2]["close"]
        bars[-1]["open"] = round(prev_c * 0.972, 2)   # -2.8% gap down
        bars[-1]["high"] = round(prev_c * 0.975, 2)
        bars[-1]["low"] = round(prev_c * 0.935, 2)
        bars[-1]["close"] = round(prev_c * 0.938, 2)  # -6.2% dump closing at low
        bars[-1]["volume"] = 3_200_000.0              # >3x vol

        leak = fse.detect_early_leak_signals("ABC", bars=bars)
        self.assertEqual(leak["leak_level"], "HIGH_LEAK_RISK")
        self.assertGreaterEqual(leak["leak_score"], 55)
        codes = {s["code"] for s in leak["signals"]}
        self.assertIn("ABNORMAL_DUMP", codes)
        self.assertIn("GAP_DOWN_VOLUME", codes)

        res = fse.analyze_corporate_integrity("ABC", bars=bars, fetch_news=False, force=True)
        self.assertTrue(res["veto_buy"])
        self.assertEqual(res["verdict_code"], "DANGER")

    def test_bctc_forensic_flags_reduce_integrity(self):
        bars = _make_clean_bars(60)
        res = fse.analyze_corporate_integrity(
            "XYZ",
            bctc_forensics={"beneish_flag": True, "audit_qualified": True},
            bars=bars,
            fetch_news=False,
            force=True,
        )
        self.assertTrue(res["veto_buy"])
        self.assertEqual(res["verdict_code"], "DANGER")
        self.assertEqual(res["integrity_score"], 45)


if __name__ == "__main__":
    unittest.main()
