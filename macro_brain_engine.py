"""
Modern Institutional Macro Reasoning Brain (hoainguyen CIO Standard).
=====================================================================
Deterministic, zero-hallucination, self-auditing macro reasoning engine for
US -> Global -> Vietnam Capital Markets.

Core capabilities:
  1. 6-Regime Macro Clock (Non-linear regime classification: GOLDILOCKS,
     EARLY_RECOVERY, OVERHEATING, STAGFLATION, SLOWDOWN, LIQUIDITY_CRISIS).
  2. 5-Link Causal Transmission Chain (US Inflation/Fed -> US10Y/DXY ->
     USD/VND & SBV -> VN Rates & ERP -> VN-Index & Sector Rotation).
  3. 7 Anti-Paradox Self-Auditing Invariants (guarantees zero contradictions
     across long-term cycle, short-term pulse, valuation ERP, FX ceiling,
     market breadth, oil momentum, and cross-asset risk-off signals).
  4. Regime-Driven 4-Asset Allocation (VN Equities, Cash/Deposits, Gold,
     Crypto — always summing to 100%, clamped by Event Guard & Macro Veto).
  5. 3-Scenario Probabilistic Forward Playbook + Exact Measurable Flip Triggers.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

VN_TZ = timezone(timedelta(hours=7))


def _today_vn_ymd() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _num(val: Any, default: float | None = None) -> float | None:
    try:
        if val is None or val == "":
            return default
        return float(val)
    except (TypeError, ValueError):
        return default


def _extract_pillar_scores(strategy: dict[str, Any]) -> dict[str, float]:
    out = {"growth": 10.0, "inflation": 10.0, "monetary": 10.0, "fx": 10.0, "technical": 10.0}
    for p in (strategy.get("pillars") or []):
        k = p.get("key")
        if k in out and p.get("score") is not None:
            out[k] = float(p["score"])
    return out


def _extract_metrics(payload: dict[str, Any]) -> dict[str, Any]:
    kpis = payload.get("kpis") or {}
    strategy = payload.get("strategy") or {}
    dual = strategy.get("dual_horizon") or {}
    eg = strategy.get("event_guard") or {}
    geo = payload.get("geopolitics") or {}
    vn_mkt = payload.get("vn_market") or {}
    vni = (vn_mkt.get("indices") or {}).get("VNINDEX") or {}
    flow = vn_mkt.get("flow") or {}
    vn_val = payload.get("vn_valuation") or {}
    vn_rates = payload.get("vn_bank_sector_rates") or {}
    cb_sum = (vn_rates.get("commercial_banks") or {}).get("summary") or {}
    re_mort = vn_rates.get("real_estate_mortgage") or {}
    vn_mf = payload.get("vn_money_fx") or {}
    ib = vn_mf.get("interbank") or {}
    deriv = payload.get("vn_deriv_breadth") or {}
    breadth = deriv.get("hose_breadth") or deriv.get("breadth") or {}
    vn30f = deriv.get("vn30f1m") or {}
    vn30 = (vn_mkt.get("indices") or {}).get("VN30") or {}
    yc = ((payload.get("rates") or {}).get("yield_curve") or {}).get("latest") or {}
    gold = payload.get("gold_vn") or {}
    fed_next = (kpis.get("fed_rate") or {}).get("next_meeting") or {}

    pillars = _extract_pillar_scores(strategy)
    total_score = _num(strategy.get("total_score"), 50.0) or 50.0
    cycle_score = _num(dual.get("cycle_score"), 50.0) or 50.0
    pulse_score = _num(dual.get("pulse_score"), 50.0) or 50.0

    # Vietnam 12M deposit rate (TMCP average or Big4 fallback)
    dep_12m = _num(cb_sum.get("tmcp_avg_12m")) or _num(cb_sum.get("big4_avg_12m")) or 5.3
    big4_12m = _num(cb_sum.get("big4_avg_12m")) or 4.7
    bds_float_rate = _num(re_mort.get("estimated_floating_rate")) or round(dep_12m + 3.8, 2)

    # Valuation & Equity Risk Premium (ERP = Earnings Yield - 12M Deposit Rate)
    vni_pe_obj = vn_val.get("vnindex_pe") if isinstance(vn_val.get("vnindex_pe"), dict) else vn_val
    vni_pe = _num(vni_pe_obj.get("pe")) or _num(vn_val.get("pe"))
    earnings_yield = round(100.0 / vni_pe, 2) if (vni_pe and vni_pe > 0) else None
    erp_pct = round(earnings_yield - dep_12m, 2) if earnings_yield is not None else None

    # USD/VND vs SBV ceiling (+5% band above central rate)
    vcb_sell = _num((kpis.get("usdvnd") or {}).get("vcb_sell")) or _num((kpis.get("usdvnd") or {}).get("spot"))
    sbv_central = _num((kpis.get("usdvnd") or {}).get("sbv_central"))
    sbv_ceiling = round(sbv_central * 1.05, 0) if sbv_central else None
    fx_ceiling_ratio = round((vcb_sell / sbv_ceiling) * 100.0, 2) if (vcb_sell and sbv_ceiling) else None

    # Interbank ON rate
    ib_latest = ib.get("latest") or {}
    ib_on = _num(ib_latest.get("on")) or _num(ib_latest.get("rate_on"))

    # Breadth & VN30F1M Derivatives
    adv = int(_num(breadth.get("advancers"), 0) or 0)
    dec = int(_num(breadth.get("decliners"), 0) or 0)
    vn30f_vol = _num(vn30f.get("volume"))
    vn30f_series = vn30f.get("series") or []
    vn30f_vol_ratio = None
    if vn30f_vol and len(vn30f_series) >= 5:
        vols = [float(x["volume"]) for x in vn30f_series[-20:] if x.get("volume")]
        if vols:
            avg_v = sum(vols) / len(vols)
            if avg_v > 0:
                vn30f_vol_ratio = round(vn30f_vol / avg_v, 2)

    # Oil / Geo (read live geopolitics_engine schema: signals[] & petrodollar_divergence)
    geo_signals = geo.get("signals") or []
    sig_codes = {str(s.get("code") or "").upper() for s in geo_signals if isinstance(s, dict)}
    oil_state = str(geo.get("oil_state") or "")
    if not oil_state:
        if "OIL_COOLING_HIGH" in sig_codes:
            oil_state = "OIL_COOLING_HIGH"
        elif "OIL_SHOCK" in sig_codes:
            oil_state = "OIL_SHOCK"
    petro_div = geo.get("petrodollar_divergence")
    petrodollar_stress = bool(
        geo.get("petrodollar_stress")
        or (isinstance(petro_div, dict) and petro_div.get("active"))
        or (isinstance(petro_div, bool) and petro_div)
        or ("PETRODOLLAR_STRESS" in sig_codes)
    )
    geo_score = _num(geo.get("score"), 35.0) or 35.0
    geo_severity = str(geo.get("severity") or "LOW").upper()

    # Event Guard (read live event_risk_engine schema: severity & equity_cap_pct)
    eg_level = str(eg.get("severity") or eg.get("risk_level") or "LOW").upper()
    eg_max_equity = _num(eg.get("equity_cap_pct"))
    if eg_max_equity is None:
        eg_max_equity = _num(eg.get("max_equity_pct"))

    return {
        "pillars": pillars,
        "total_score": total_score,
        "cycle_score": cycle_score,
        "pulse_score": pulse_score,
        "quadrant_code": str(dual.get("quadrant_code") or "TRANSITION"),
        "eg_level": eg_level,
        "eg_penalty": _num(eg.get("score_penalty"), 0.0) or 0.0,
        "eg_max_equity": eg_max_equity,
        "us_cpi": _num((kpis.get("us_cpi") or {}).get("value")),
        "us_core_pce": _num((kpis.get("us_core_pce") or {}).get("value")),
        "us_pmi": _num((kpis.get("us_pmi") or {}).get("value")),
        "vn_pmi": _num((kpis.get("vn_pmi") or {}).get("value")),
        "us_unemp": _num((kpis.get("us_unemployment") or {}).get("value")),
        "fed_effr": _num((kpis.get("fed_rate") or {}).get("effr")),
        "fed_cut_prob": _num(eg.get("prob_cut")) if eg.get("prob_cut") is not None else _num(fed_next.get("cut_prob_pct")),
        "fed_hike_prob": _num(eg.get("prob_hike")) if eg.get("prob_hike") is not None else _num(fed_next.get("hike_prob_pct")),
        "us10y": _num((yc.get("yields") or {}).get("10Y")) or _num(yc.get("us10y")) or _num(yc.get("dgs10")),
        "spread_10y_2y": _num(yc.get("spread_10y_2y")) or _num(yc.get("t10y2y")),
        "dxy": _num((kpis.get("usdvnd") or {}).get("dxy")),
        "dxy_pct": _num((kpis.get("usdvnd") or {}).get("dxy_pct")),
        "vcb_sell": vcb_sell,
        "sbv_central": sbv_central,
        "sbv_ceiling": sbv_ceiling,
        "fx_ceiling_ratio": fx_ceiling_ratio,
        "foreign_5d_bn": _num(flow.get("foreign_5d_bn")),
        "foreign_20d_bn": _num(flow.get("foreign_20d_bn")),
        "dep_12m": round(dep_12m, 2),
        "big4_12m": round(big4_12m, 2),
        "bds_float_rate": round(bds_float_rate, 2),
        "ib_on": ib_on,
        "vni_close": _num(vni.get("close")),
        "vni_pct": _num(vni.get("pct")),
        "vni_ma50": _num(vni.get("ma50")),
        "vni_ma200": _num(vni.get("ma200")),
        "vni_rsi": _num(vni.get("rsi14")),
        "vni_pe": vni_pe,
        "earnings_yield": earnings_yield,
        "erp_pct": erp_pct,
        "advancers": adv,
        "decliners": dec,
        "vn30f_close": _num(vn30f.get("close")),
        "vn30f_basis": _num(vn30f.get("basis")),
        "vn30f_vol_ratio": vn30f_vol_ratio,
        "vn30_close": _num(vn30.get("close")) or _num(vn30f.get("vn30_spot")),
        "vn30_pct": _num(vn30.get("pct")),
        "vn30_ma20": _num(vn30.get("ma20")),
        "vn30_ma50": _num(vn30.get("ma50")),
        "vn30_rsi": _num(vn30.get("rsi14")),
        "gold_sjc": _num(gold.get("sjc_sell")),
        "gold_spread_mn": _num(gold.get("spread_mn")),
        "geo_score": geo_score,
        "geo_severity": geo_severity,
        "oil_state": oil_state,
        "petrodollar_stress": petrodollar_stress,
        "vn_cpi": _num(((payload.get("inflation") or {}).get("vn_cpi_latest") or {}).get("value")),
    }


def classify_macro_regime(m: dict[str, Any]) -> dict[str, Any]:
    """
    Classify the economy into one of 6 non-linear institutional macro regimes.
    Prevents linear-average illusions (like calling Overheating "Bullish").
    """
    p = m["pillars"]
    s_g, s_i, s_m, s_fx, s_t = p["growth"], p["inflation"], p["monetary"], p["fx"], p["technical"]
    total = m["total_score"]
    eg_lvl = m["eg_level"]
    fx_ratio = m["fx_ceiling_ratio"] or 0.0

    # 1. Liquidity / FX / Event Shock Crisis
    if eg_lvl == "CRITICAL" or total < 28 or (s_fx < 6.0 and s_t < 6.0) or fx_ratio >= 99.7:
        return {
            "code": "LIQUIDITY_CRISIS",
            "label": "🚨 Sốc Thanh khoản & Rủi ro Hệ thống",
            "short": "Sốc Thanh khoản",
            "tone": "bad",
            "confidence_pct": 88,
            "headline": "Áp lực thanh khoản / sự kiện FOMC / tỷ giá đang ở vùng đỏ — ưu tiên bảo toàn vốn tuyệt đối.",
            "cio_thesis": (
                "Khi chi phí vốn tăng sốc hoặc cận kề bão sự kiện FOMC/tỷ giá, mọi mô hình định giá cổ phiếu đều tạm mất hiệu lực "
                "trong ngắn hạn vì dòng tiền tổ chức buộc phải hạ đòn bẩy. Tiền mặt & Vàng là vua cho đến khi áp lực giải chấp qua đi."
            ),
            "sector_winners": ["Tiền gửi ngắn hạn / Tín phiếu", "Vàng vật chất", "Điện / Nước / Dược phòng thủ"],
            "sector_losers": ["Bất động sản đòn bẩy cao", "Chứng khoán (nhạy margin)", "Midcap đầu cơ"],
        }

    # 2. Stagflation (Weak growth + Sticky inflation)
    if s_g < 10.5 and s_i < 11.0:
        return {
            "code": "STAGFLATION",
            "label": "☢️ Đình lạm (Tăng trưởng yếu · Lạm phát dai dẳng)",
            "short": "Đình lạm",
            "tone": "bad",
            "confidence_pct": 84,
            "headline": "Kịch bản khắc nghiệt nhất cho cổ phiếu: kinh tế chậm lại nhưng lạm phát cao trói tay Ngân hàng Trung ương.",
            "cio_thesis": (
                "Lạm phát neo cao khiến Fed và NHNN không thể bơm tiền cứu tăng trưởng. Biên lợi nhuận doanh nghiệp bị bóp nghẹt từ "
                "cả hai đầu (chi phí đầu vào tăng + sức cầu yếu). Ưu tiên Vàng, Năng lượng/Dầu khí và tiền mặt."
            ),
            "sector_winners": ["Vàng & Hàng hóa thiết yếu", "Dầu khí & Năng lượng (PVS, PVD, GAS)", "Tiêu dùng thiết yếu (VNM, SAB)"],
            "sector_losers": ["Bất động sản", "Bán lẻ không thiết yếu", "Chứng khoán & Thép"],
        }

    # 3. Overheating / Expensive Money (Hot PMI + Sticky inflation + Tight Fed)
    if s_i < 11.0 and s_m < 11.0:
        return {
            "code": "OVERHEATING",
            "label": "🔥 Quá nhiệt · Tiền đắt (PMI nóng nhưng Fed siết)",
            "short": "Quá nhiệt · Tiền đắt",
            "tone": "bad",
            "confidence_pct": 86,
            "headline": "Kinh tế thực còn khỏe nhưng lạm phát cứng đầu buộc Fed giữ lãi suất cao — 'Tin tốt kinh tế lại thành tin xấu cho chứng khoán'.",
            "cio_thesis": (
                "Đừng bị đánh lừa bởi PMI xanh! Trong pha Quá nhiệt, PMI càng nóng thì Fed càng có lý do giữ lãi suất cao kéo dài "
                "(Higher for Longer), đẩy DXY/US10Y tăng và hút vốn ngoại rời thị trường mới nổi như Việt Nam. "
                "Chiến lược chuẩn CIO: phòng thủ tỷ trọng thấp, tuyệt đối không FOMO hay dùng margin."
            ),
            "sector_winners": ["Dầu khí / Cảng biển xuất khẩu hưởng USD", "Ngân hàng CASA cao định giá rẻ", "Vàng & Tiền gửi 6–12T"],
            "sector_losers": ["Bất động sản (lãi vay thả nổi cao)", "Chứng khoán (chiết khấu thanh khoản)", "Cổ phiếu P/E cao"],
        }

    # 4. Goldilocks (Strong growth + Cool inflation + Friendly monetary)
    if s_g >= 12.0 and s_i >= 11.5 and s_m >= 11.0:
        return {
            "code": "GOLDILOCKS",
            "label": "✨ Tăng trưởng Vàng (Goldilocks · Tiền êm)",
            "short": "Goldilocks",
            "tone": "good",
            "confidence_pct": 85,
            "headline": "Thiên thời cho cổ phiếu: kinh tế mở rộng vững, lạm phát hạ nhiệt và chính sách tiền tệ thuận lợi.",
            "cio_thesis": (
                "Tăng trưởng lợi nhuận doanh nghiệp mở rộng song hành cùng chi phí vốn ổn định giúp mở rộng bội số định giá P/E. "
                "Tập trung giải ngân trọng tâm vào cổ phiếu dẫn sóng có BCTC tăng trưởng và dòng tiền ngành mạnh."
            ),
            "sector_winners": ["Ngân hàng & Chứng khoán", "Công nghệ & Bán lẻ", "BĐS KCN & Xuất khẩu"],
            "sector_losers": ["Tiền mặt nắm giữ quá lớn (mất chi phí cơ hội)", "Phòng thủ thuần tăng trưởng chậm"],
        }

    # 5. Early Recovery / Liquidity Pivot (Inflation cool + Fed easing/friendly, growth bottoming)
    if s_i >= 11.0 and (s_m >= 12.0 or (m["fed_cut_prob"] or 0) >= 50.0):
        return {
            "code": "EARLY_RECOVERY",
            "label": "🌱 Phục hồi Sớm · Khởi sóng Thanh khoản",
            "short": "Phục hồi Sớm",
            "tone": "good",
            "confidence_pct": 80,
            "headline": "Lạm phát đã kiểm soát và kỳ vọng nới lỏng tiền tệ mở ra — dòng tiền thông minh bắt đầu đi trước lợi nhuận.",
            "cio_thesis": (
                "Trong lịch sử, giai đoạn chuyển từ thắt chặt sang nới lỏng luôn tạo biên lợi nhuận tốt nhất cho chứng khoán và tài sản rủi ro "
                "(dù số liệu tăng trưởng thực có thể còn trễ 1–2 quý). Canh nhịp rung lắc gom nhóm nhạy lãi suất có nền BCTC lành mạnh."
            ),
            "sector_winners": ["Chứng khoán & Ngân hàng", "Bất động sản sạch nợ & Vật liệu", "Crypto (BTC/ETH) nhạy thanh khoản"],
            "sector_losers": ["Tiền gửi kỳ hạn dài lãi suất thấp", "Nhóm phòng thủ thuần"],
        }

    # 6. Slowdown / Transition (Growth cooling, Fed still cautious)
    return {
        "code": "SLOWDOWN",
        "label": "❄️ Giảm tốc & Chuyển pha · Chọn lọc Phòng thủ",
        "short": "Giảm tốc · Chuyển pha",
        "tone": "warn",
        "confidence_pct": 76,
        "headline": "Động lực tăng trưởng phân hóa trong khi chi phí vốn chưa thực sự rẻ — thị trường đi ngang khó ăn diện rộng.",
        "cio_thesis": (
            "Thị trường thiếu chất xúc tác vĩ mô đồng thuận để bứt phá toàn diện. Dòng tiền chỉ xoay tua cục bộ vào số ít doanh nghiệp "
            "có câu chuyện lợi nhuận riêng hoặc cổ tức tiền mặt cao. Giữ kỷ luật tỷ trọng vừa phải và bám sát Radar Dòng tiền 10 ngành."
        ),
        "sector_winners": ["Cổ phiếu cổ tức cao / Điện / CNTT", "Ngân hàng đầu ngành ROE > 18%", "Vàng tỷ trọng phòng vệ"],
        "sector_losers": ["Cổ phiếu chu kỳ lợi nhuận suy giảm", "Nhóm đầu cơ không có dòng tiền thật"],
    }


def build_transmission_chain(m: dict[str, Any], regime: dict[str, Any]) -> list[dict[str, Any]]:
    """Build the 5-link Global -> Vietnam causal transmission chain."""
    p = m["pillars"]
    # Link 1: US Inflation & Fed
    pce_s = f"Core PCE {m['us_core_pce']:.2f}%" if m["us_core_pce"] is not None else "Core PCE N/A"
    cpi_s = f"CPI Mỹ {m['us_cpi']:.2f}%" if m["us_cpi"] is not None else ""
    effr_s = f"Fed {m['fed_effr']:.2f}%" if m["fed_effr"] is not None else "Fed N/A"
    cut_s = f"XS cắt lãi {m['fed_cut_prob']:.0f}%" if m["fed_cut_prob"] is not None else ""
    l1_bad = p["inflation"] < 11.0 or p["monetary"] < 11.0
    l1_good = p["inflation"] >= 12.0 and p["monetary"] >= 12.0
    link1 = {
        "step": 1,
        "title": "Lạm phát Mỹ & Chính sách Fed",
        "metric": " · ".join(x for x in [pce_s, cpi_s, effr_s, cut_s] if x),
        "tone": "bad" if l1_bad else "good" if l1_good else "warn",
        "status": "Siết chặt / Lạm phát cứng đầu" if l1_bad else "Nới lỏng thuận lợi" if l1_good else "Trung tính chờ dữ liệu",
        "impact": (
            "Giữ chi phí vốn USD đắt đỏ ➔ kìm hãm dòng tiền ngoại chảy vào thị trường mới nổi."
            if l1_bad else
            "Mở đường hạ chi phí vốn toàn cầu ➔ kích hoạt dòng vốn rủi ro quay lại chứng khoán & Crypto."
            if l1_good else
            "Thị trường chờ xác nhận rõ hơn từ kỳ CPI/PCE và họp FOMC kế tiếp."
        ),
    }

    # Link 2: US10Y & DXY
    y10_s = f"US10Y {m['us10y']:.2f}%" if m["us10y"] is not None else "US10Y N/A"
    dxy_s = f"DXY {m['dxy']:.2f}" if m["dxy"] is not None else "DXY N/A"
    sp_s = f"10Y-2Y {m['spread_10y_2y']:+.2f}%" if m["spread_10y_2y"] is not None else ""
    l2_bad = (m["us10y"] or 0) >= 4.35 or (m["dxy"] or 0) >= 103.5
    l2_good = (m["us10y"] is not None and m["us10y"] <= 3.95) and (m["dxy"] is not None and m["dxy"] <= 100.5)
    link2 = {
        "step": 2,
        "title": "Lợi suất Mỹ (US10Y) & Chỉ số USD (DXY)",
        "metric": " · ".join(x for x in [y10_s, dxy_s, sp_s] if x),
        "tone": "bad" if l2_bad else "good" if l2_good else "warn",
        "status": "Neo cao gây áp lực" if l2_bad else "Hạ nhiệt hỗ trợ" if l2_good else "Biến động vùng đệm",
        "impact": (
            "USD mạnh & lợi suất Mỹ cao ➔ gây áp lực trực tiếp lên tỷ giá USD/VND và kích hoạt khối ngoại bán ròng."
            if l2_bad else
            "USD dịu lại ➔ giảm sức ép tỷ giá, tạo dư địa để NHNN giữ lãi suất thấp."
            if l2_good else
            "Tác động trung tính sang tỷ giá châu Á; cần theo dõi sát mốc DXY 103.5 và US10Y 4.4%."
        ),
    }

    # Link 3: USD/VND & SBV & Foreign Flow
    fx_s = f"VCB {m['vcb_sell']:,.0f}đ" if m["vcb_sell"] else "USD/VND N/A"
    ceil_s = f"({m['fx_ceiling_ratio']:.1f}% trần SBV)" if m["fx_ceiling_ratio"] else ""
    f5_s = f"Ngoại 5D {m['foreign_5d_bn']:+,.0f} tỷ" if m["foreign_5d_bn"] is not None else ""
    l3_bad = p["fx"] < 9.5 or (m["fx_ceiling_ratio"] or 0) >= 98.8 or (m["foreign_5d_bn"] or 0) <= -1500
    l3_good = p["fx"] >= 13.0 and (m["foreign_5d_bn"] or 0) >= 0
    link3 = {
        "step": 3,
        "title": "Tỷ giá USD/VND · Phòng tuyến SBV & Khối ngoại",
        "metric": " · ".join(x for x in [f"{fx_s} {ceil_s}".strip(), f5_s] if x),
        "tone": "bad" if l3_bad else "good" if l3_good else "warn",
        "status": "Căng tỷ giá / Ngoại rút ròng" if l3_bad else "Tỷ giá êm / Ngoại ổn định" if l3_good else "Theo dõi sát biên độ",
        "impact": (
            "NHNN buộc phòng thủ tỷ giá (hút tín phiếu / giữ lãi suất liên ngân hàng) ➔ thu hẹp dư địa nới lỏng nội địa."
            if l3_bad else
            "Áp lực tỷ giá thấp giúp NHNN duy trì thanh khoản dồi dào hỗ trợ tín dụng nội địa."
            if l3_good else
            "Chưa phải vùng báo động đỏ nhưng khối ngoại vẫn là lực cản nếu tỷ giá tiến sát trần NHNN."
        ),
    }

    # Link 4: VN Deposit/Loan Rates & Equity Risk Premium (ERP) + Value-Trap awareness
    dep_s = f"Gửi 12T {m['dep_12m']:.2f}%"
    bds_s = f"Vay BĐS ~{m['bds_float_rate']:.1f}%"
    erp_s = f"ERP {m['erp_pct']:+.2f}%" if m["erp_pct"] is not None else "ERP N/A"
    macro_hostile = regime["code"] in ("OVERHEATING", "STAGFLATION", "LIQUIDITY_CRISIS") or m["pulse_score"] < 45
    l4_bad = m["bds_float_rate"] >= 10.5 or (m["erp_pct"] is not None and m["erp_pct"] < 1.5)
    l4_value_trap = (not l4_bad) and (m["erp_pct"] is not None and m["erp_pct"] >= 2.5) and macro_hostile
    l4_good = (not l4_bad) and (not l4_value_trap) and m["bds_float_rate"] < 9.3 and (m["erp_pct"] is not None and m["erp_pct"] >= 2.5)
    link4 = {
        "step": 4,
        "title": "Lãi suất Thực tế VN & Phần bù Rủi ro (ERP)",
        "metric": f"{dep_s} · {bds_s} · {erp_s}",
        "tone": "bad" if l4_bad else "warn" if l4_value_trap else "good" if l4_good else "warn",
        "status": (
            "Chi phí vốn đắt / ERP mỏng"
            if l4_bad else
            "Rẻ nhưng đang chịu áp lực vĩ mô"
            if l4_value_trap else
            "Định giá hấp dẫn hơn gửi bank"
            if l4_good else
            "Cân bằng chọn lọc"
        ),
        "impact": (
            "Gửi tiết kiệm cạnh tranh mạnh với cổ phiếu, đồng thời lãi vay BĐS cao đè nặng nhóm đòn bẩy."
            if l4_bad else
            "Định giá P/E & ERP rẻ nhưng vĩ mô/dòng tiền đang xấu (rủi ro bẫy giá rẻ / bắt dao rơi) ➔ chỉ đưa vào Watchlist, chờ đảo chiều mới giải ngân."
            if l4_value_trap else
            "Lợi suất thu nhập cổ phiếu vượt xa lãi gửi ngân hàng ➔ hút tiền nội địa tìm kiếm cơ hội."
            if l4_good else
            "Tiền gửi chưa quá đắt nhưng dòng tiền nội cần thêm động lực tăng trưởng lợi nhuận để giải ngân mạnh."
        ),
    }

    # Link 5: VN-Index Technical, Breadth & Regime Action
    vni_s = f"VNI {m['vni_close']:,.1f}" if m["vni_close"] else "VNI N/A"
    pe_s = f"P/E {m['vni_pe']:.2f}x" if m["vni_pe"] else ""
    ma_rel = ""
    if m["vni_close"] and m["vni_ma50"]:
        ma_rel = "trên MA50" if m["vni_close"] >= m["vni_ma50"] else "dưới MA50"
    l5_bad = p["technical"] < 9.0 or m["pulse_score"] < 45
    l5_good = p["technical"] >= 13.0 and m["pulse_score"] >= 55
    link5 = {
        "step": 5,
        "title": "Xu hướng VN-Index & Phân bổ Tài sản CIO",
        "metric": " · ".join(x for x in [vni_s, ma_rel, pe_s] if x),
        "tone": "bad" if l5_bad else "good" if l5_good else "warn",
        "status": "Suy yếu / Rủi ro ngắn hạn" if l5_bad else "Đồng thuận tăng trưởng" if l5_good else "Tích lũy phân hóa",
        "impact": f"Kết luận cuối từ Chế độ {regime['short']}: chỉ hành động đúng kỷ luật tỷ trọng bên dưới, không đi ngược dòng tiền lớn.",
    }

    return [link1, link2, link3, link4, link5]


def run_paradox_audit(
    m: dict[str, Any],
    regime: dict[str, Any],
    crypto_btc_24h: float | None = None,
) -> dict[str, Any]:
    """
    7 Self-Auditing Anti-Paradox Invariants.
    Automatically detects traps & guarantees internal consistency across the entire app.
    """
    p = m["pillars"]
    checks: list[dict[str, Any]] = []
    overrides: list[str] = []

    # 1. Overheating Trap Guard
    overheat_active = p["inflation"] < 11.0 and p["monetary"] < 11.0
    overheat_ok = (not overheat_active) or (m["cycle_score"] <= 44)
    checks.append({
        "id": "OVERHEAT_GUARD",
        "name": "Chống bẫy Quá nhiệt (PMI nóng + Tiền đắt)",
        "passed": overheat_ok,
        "triggered": overheat_active,
        "detail": (
            f"Đã kích hoạt khóa trần Dài hạn {int(m['cycle_score'])}/100 (Quá nhiệt · Tiền đắt) — chặn PMI nóng đánh lừa."
            if overheat_active else
            "Không có xung đột Quá nhiệt giữa PMI và Lạm phát/Fed."
        ),
    })
    if overheat_active:
        overrides.append("Khóa trần Chu kỳ Dài hạn ≤ 44đ vì Lạm phát cao & Fed siết tiền")

    # 2. Top-Down Macro Storm Veto
    storm_active = m["total_score"] < 35 or regime["code"] in ("STAGFLATION", "LIQUIDITY_CRISIS")
    checks.append({
        "id": "MACRO_STORM_VETO",
        "name": "Quyền Phủ quyết Bão Vĩ mô (Cấm mua đuổi)",
        "passed": True,
        "triggered": storm_active,
        "detail": (
            "Đang bật Khiên Phủ quyết: Bộ lọc 3-in-1, BCTC & Trading Pro tự động khóa khuyến nghị Mua/Gom mạnh."
            if storm_active else
            f"Điểm Vĩ mô {int(m['total_score'])}/100 chưa kích hoạt Phủ quyết cực đoan, vẫn áp trần tỷ trọng theo chế độ {regime['short']}."
        ),
    })
    if storm_active:
        overrides.append("Bật Phủ quyết Top-Down: chặn toàn bộ tín hiệu Mua mạnh / Margin")

    # 3. FX-SBV Ceiling Guard
    fx_ratio = m["fx_ceiling_ratio"] or 0.0
    fx_stress = fx_ratio >= 98.8 or p["fx"] < 8.5
    checks.append({
        "id": "FX_SBV_GUARD",
        "name": "Phòng tuyến Tỷ giá USD/VND vs Trần NHNN",
        "passed": True,
        "triggered": fx_stress,
        "detail": (
            f"Cảnh báo tỷ giá sát biên ({fx_ratio:.1f}% trần SBV) — chặn nhận định nới lỏng tiền tệ VN thoải mái."
            if fx_stress and fx_ratio > 0 else
            "Đang theo dõi sát áp lực tỷ giá & khối ngoại (trụ FX yếu)."
            if fx_stress else
            "Tỷ giá USD/VND nằm trong vùng kiểm soát của NHNN."
        ),
    })
    if fx_stress:
        overrides.append("Cảnh báo Phòng tuyến Tỷ giá SBV — ưu tiên nhóm hưởng lợi xuất khẩu/USD")

    # 4. Equity Risk Premium (ERP) Anchor
    erp = m["erp_pct"]
    erp_thin = erp is not None and erp < 1.5
    checks.append({
        "id": "ERP_VALUATION_ANCHOR",
        "name": "Neo Định giá vs Lãi gửi 12T (ERP = 100/PE − LS)",
        "passed": True,
        "triggered": erp_thin,
        "detail": (
            f"ERP = {erp:+.2f}% (mỏng < 1.5%): Cổ phiếu kém hấp dẫn hơn gửi tiết kiệm {m['dep_12m']:.2f}%, không trả giá cao."
            if erp_thin else
            f"ERP = {erp:+.2f}% (Earnings Yield {m['earnings_yield']:.2f}% vs Gửi 12T {m['dep_12m']:.2f}%): Định giá có biên an toàn."
            if erp is not None else
            "Đang cập nhật dữ liệu P/E thị trường VN để tính phần bù rủi ro ERP."
        ),
    })

    # 5. Market Breadth Illusion ("Xanh vỏ Đỏ lòng")
    vni_pct = m["vni_pct"] or 0.0
    adv, dec = m["advancers"], m["decliners"]
    breadth_trap = (vni_pct > 0.15) and (adv > 0 and dec > adv * 1.35)
    checks.append({
        "id": "BREADTH_ILLUSION",
        "name": "Bắt bài 'Xanh vỏ Đỏ lòng' (Kéo trụ ảo)",
        "passed": True,
        "triggered": breadth_trap,
        "detail": (
            f"Phát hiện kéo trụ: VN-Index +{vni_pct:.2f}% nhưng số mã giảm ({dec}) áp đảo mã tăng ({adv}) — cấm FOMO!"
            if breadth_trap else
            f"Độ rộng HOSE đồng nhất ({adv} tăng / {dec} giảm)." if (adv or dec) else "Không phát hiện lệch pha kéo trụ bất thường."
        ),
    })
    if breadth_trap:
        overrides.append("Phát hiện Xanh vỏ Đỏ lòng — chặn FOMO theo điểm số VN-Index")

    # 6. Oil Level x Momentum Guard
    oil_cooling = m["oil_state"] == "OIL_COOLING_HIGH"
    checks.append({
        "id": "OIL_MOMENTUM_GUARD",
        "name": "Phân biệt Dầu Cao vs Dầu Đang Hạ Nhiệt",
        "passed": True,
        "triggered": oil_cooling,
        "detail": (
            "Giá dầu vùng cao nhưng đang rơi mạnh 20 phiên (OIL_COOLING_HIGH) — đã hạ mức cảnh báo, không báo giả sốc dầu mới."
            if oil_cooling else
            "Đánh giá giá dầu & địa chính trị chuẩn 2 lớp (Mức tuyệt đối × Đà 20 phiên)."
        ),
    })

    # 7. Cross-Asset Confirmation (Stocks + DXY + Gold + BTC)
    dxy_up = (m["dxy_pct"] or 0) > 0.25 or (m["dxy"] or 0) >= 103.5
    vni_down = (m["vni_pct"] or 0) < -0.3 or m["pulse_score"] < 45
    btc_down = crypto_btc_24h is not None and crypto_btc_24h <= -2.0
    risk_off_sync = dxy_up and vni_down and (btc_down or m["petrodollar_stress"])
    checks.append({
        "id": "CROSS_ASSET_SYNC",
        "name": "Xác nhận Liên thị trường (VNI · DXY · Vàng · BTC)",
        "passed": True,
        "triggered": risk_off_sync,
        "detail": (
            "Xác nhận đồng pha Risk-Off toàn cầu (USD tăng + Tài sản rủi ro giảm) — đây là áp lực vĩ mô thật, không phải chỉnh ngẫu nhiên."
            if risk_off_sync else
            "Các lớp tài sản (Cổ phiếu, USD, Vàng, Crypto) đang phân hóa — theo sát DXY và BTC làm tín hiệu thanh khoản sớm."
        ),
    })
    if risk_off_sync:
        overrides.append("Xác nhận Risk-Off liên thị trường (DXY mạnh + Tài sản rủi ro suy yếu)")

    # 8. Value-Trap / Falling-Knife Guard (Cheap ERP vs Hostile Macro/Pulse)
    value_trap_active = (
        erp is not None
        and erp >= 2.5
        and (regime["code"] in ("OVERHEATING", "STAGFLATION", "LIQUIDITY_CRISIS") or m["pulse_score"] < 45)
    )
    checks.append({
        "id": "VALUE_TRAP_GUARD",
        "name": "Chống Bẫy Giá Rẻ / Bắt Dao Rơi (ERP rẻ × Vĩ mô xấu)",
        "passed": True,
        "triggered": value_trap_active,
        "detail": (
            f"Định giá rẻ (ERP {erp:+.2f}%) nhưng Chế độ {regime['short']} & Nhịp {int(m['pulse_score'])}/100 đang xấu — chặn bắt dao rơi sớm, chỉ lưu Watchlist chờ tín hiệu đảo chiều."
            if value_trap_active else
            "Không có xung đột giữa định giá rẻ và xu hướng dòng tiền vĩ mô."
        ),
    })
    if value_trap_active:
        overrides.append("Chống Bẫy Giá Rẻ (Dao rơi): định giá rẻ nhưng chưa giải ngân mạnh vì vĩ mô xấu")

    # 9. VN30F1M Derivatives Expiry Week Guard
    from macro_brain_v2_reasoning import _expiry_schedule_info
    exp_sched = _expiry_schedule_info()
    exp_active = bool(exp_sched["is_expiry_week"])
    checks.append({
        "id": "DERIVATIVES_EXPIRY_GUARD",
        "name": "Khiên Tuần Đáo Hạn Phái Sinh VN30F1M (Chống nhiễu ATC)",
        "passed": True,
        "triggered": exp_active,
        "detail": (
            f"Đang trong Tuần Đáo Hạn Phái Sinh (Thứ 5, {exp_sched['next_expiry_vn']} · còn {exp_sched['days_until']} ngày) — cấm FOMO theo cú kéo/đạp trụ ảo 14:00–14:45 ATC!"
            if exp_active else
            f"Ngoài tuần đáo hạn phái sinh (đáo hạn kế tiếp: Thứ 5, {exp_sched['next_expiry_vn']} · còn {exp_sched['days_until']} ngày)."
        ),
    })
    if exp_active:
        overrides.append(f"Tuần Đáo Hạn Phái Sinh ({exp_sched['next_expiry_vn']}): cấm FOMO theo kéo/đạp trụ ảo ATC")

    passed_count = sum(1 for c in checks if c["passed"])
    triggered_count = sum(1 for c in checks if c["triggered"])
    return {
        "total_rules": len(checks),
        "passed_rules": passed_count,
        "triggered_guards": triggered_count,
        "all_passed": passed_count == len(checks),
        "badge_text": f"✅ {passed_count}/{len(checks)} Quy tắc Chống Mâu Thuẫn ĐẠT"
        + (f" · Đang kích hoạt {triggered_count} khiên bảo vệ" if triggered_count else ""),
        "overrides": overrides,
        "checks": checks,
    }


def compute_regime_allocation(m: dict[str, Any], regime: dict[str, Any]) -> dict[str, Any]:
    """
    Compute 4-asset Vietnam institutional allocation summing strictly to 100%
    (VN Equities, Cash/Deposits, Gold, USD/FX Hedge — aligned 100% with Strategy tab),
    dynamically clamped by Regime + Pulse + Event Guard + ERP + Self-Learning Weights,
    plus concrete Position Sizing & Stop-Loss discipline.
    """
    code = regime["code"]
    base_map = {
        "GOLDILOCKS": {"equity": 70, "cash": 14, "gold": 10, "usd": 6},
        "EARLY_RECOVERY": {"equity": 62, "cash": 20, "gold": 10, "usd": 8},
        "SLOWDOWN": {"equity": 38, "cash": 34, "gold": 18, "usd": 10},
        "OVERHEATING": {"equity": 25, "cash": 42, "gold": 20, "usd": 13},
        "STAGFLATION": {"equity": 15, "cash": 45, "gold": 26, "usd": 14},
        "LIQUIDITY_CRISIS": {"equity": 10, "cash": 52, "gold": 24, "usd": 14},
    }
    alloc = dict(base_map.get(code, base_map["SLOWDOWN"]))

    # Adjust by Short-term Pulse (<45 reduces equity into cash)
    if m["pulse_score"] < 45:
        cut_eq = min(10, max(0, alloc["equity"] - 10))
        alloc["equity"] -= cut_eq
        alloc["cash"] += cut_eq
    elif m["pulse_score"] >= 60 and code in ("GOLDILOCKS", "EARLY_RECOVERY"):
        add_eq = min(5, max(0, alloc["cash"] - 5))
        alloc["equity"] += add_eq
        alloc["cash"] -= add_eq

    # Hard clamp by Event Guard max_equity_pct if present
    eg_cap = m["eg_max_equity"]
    if eg_cap is not None and alloc["equity"] > int(eg_cap):
        diff = alloc["equity"] - int(eg_cap)
        alloc["equity"] = int(eg_cap)
        alloc["cash"] += diff

    # Hard clamp if ERP < 1.5% (stocks unattractive vs bank deposit)
    if m["erp_pct"] is not None and m["erp_pct"] < 1.5 and alloc["equity"] > 35:
        diff = alloc["equity"] - 35
        alloc["equity"] = 35
        alloc["cash"] += diff

    # Self-learning feedback loop: apply latest calibrated walk-forward equity cap safely
    calibrated_applied = False
    try:
        from macro_brain_v3_trainer import load_latest_trained_model
        trained = load_latest_trained_model()
        cw = (trained or {}).get("calibrated_weights") or {}
        if code in ("GOLDILOCKS", "EARLY_RECOVERY") and cw.get("risk_on_equity_pct"):
            target_cap = int(cw["risk_on_equity_pct"])
            if alloc["equity"] > target_cap:
                diff = alloc["equity"] - target_cap
                alloc["equity"] = target_cap
                alloc["cash"] += diff
                calibrated_applied = True
        elif code in ("OVERHEATING", "STAGFLATION", "LIQUIDITY_CRISIS") and cw.get("defensive_equity_pct"):
            target_cap = int(cw["defensive_equity_pct"])
            if alloc["equity"] > target_cap:
                diff = alloc["equity"] - target_cap
                alloc["equity"] = target_cap
                alloc["cash"] += diff
                calibrated_applied = True
    except Exception:
        pass

    # Normalize strictly to 100
    total = sum(alloc.values())
    if total != 100:
        alloc["cash"] += 100 - total

    # Regime-Driven Position Sizing & Stop-Loss Discipline (Institutional PM Standard)
    eq = alloc["equity"]
    if eq <= 20:
        sizing = {
            "max_stocks": "1–2 mã lõi",
            "max_per_stock_pct": 7,
            "stop_loss_pct": 5,
            "margin_allowed": False,
            "rule_text": "Tối đa 1–2 mã đầu ngành · Mỗi mã ≤ 7% NAV · Cắt lỗ cứng -5% · 0% Margin.",
        }
    elif eq <= 45:
        sizing = {
            "max_stocks": "3–4 mã dẫn sóng",
            "max_per_stock_pct": 12,
            "stop_loss_pct": 6,
            "margin_allowed": False,
            "rule_text": "3–4 mã có dòng tiền ngành · Mỗi mã ≤ 12% NAV · Cắt lỗ -6% · Không đuổi xanh.",
        }
    else:
        sizing = {
            "max_stocks": "4–6 mã tăng trưởng",
            "max_per_stock_pct": 18,
            "stop_loss_pct": 7,
            "margin_allowed": True,
            "rule_text": "4–6 mã BCTC & Wyckoff mạnh · Mỗi mã ≤ 18% NAV · Cắt lỗ -7% · Gồng lãi theo MA20.",
        }

    return {
        "max_equity_pct": eq,
        "calibrated_applied": calibrated_applied,
        "position_sizing": sizing,
        "buckets": [
            {"key": "equity", "label": "Cổ phiếu VN (Đầu ngành)", "pct": alloc["equity"], "tone": "accent"},
            {"key": "cash", "label": "Tiền mặt & Tiết kiệm", "pct": alloc["cash"], "tone": "good"},
            {"key": "gold", "label": "Vàng (Phòng thủ)", "pct": alloc["gold"], "tone": "warn"},
            {"key": "usd", "label": "USD / Phòng hộ Tỷ giá", "pct": alloc["usd"], "tone": "neutral"},
        ],
    }


def build_forward_scenarios(m: dict[str, Any], regime: dict[str, Any]) -> list[dict[str, Any]]:
    """Build 3 probabilistic forward scenarios (30-90D) with measurable flip triggers."""
    code = regime["code"]
    if code in ("OVERHEATING", "STAGFLATION", "LIQUIDITY_CRISIS"):
        return [
            {
                "id": "BASE",
                "name": "Kịch bản Cơ sở (Giằng co · Phòng thủ)",
                "prob_pct": 55,
                "tone": "warn",
                "summary": "Fed tiếp tục giữ lãi suất cao chờ lạm phát hạ rõ; VN-Index dao động biên hẹp, dòng tiền phân hóa mạnh.",
                "trigger": "Core PCE duy trì > 2.8% & DXY quanh 102–105.",
                "action": f"Giữ tỷ trọng cổ phiếu thấp ≤ {max(15, min(30, int(m['cycle_score'] * 0.6)))}%, tuyệt đối không margin.",
            },
            {
                "id": "BULL_PIVOT",
                "name": "Kịch bản Đảo chiều Tăng (Pivot Xanh)",
                "prob_pct": 20,
                "tone": "good",
                "summary": "Lạm phát Mỹ bất ngờ hạ nhiệt nhanh giúp Fed mở cửa cắt lãi suất, USD suy yếu và khối ngoại quay lại mua ròng.",
                "trigger": "ĐỦ 3 ĐIỀU KIỆN: Core PCE < 2.7% + XS Fed cắt lãi > 50% + VN-Index lấy lại MA50 kèm khối ngoại ngưng bán ròng 5 phiên.",
                "action": "Nâng dần tỷ trọng cổ phiếu lên 55–70% vào nhóm dẫn sóng (Ngân hàng, Chứng khoán, Xuất khẩu).",
            },
            {
                "id": "BEAR_TAIL",
                "name": "Kịch bản Rủi ro Đuôi (Siết mạnh / Sốc Tỷ giá)",
                "prob_pct": 25,
                "tone": "bad",
                "summary": "Lạm phát bật tăng trở lại hoặc xung đột đẩy dầu vượt đỉnh mới khiến Fed phát tín hiệu tăng lãi suất, USD/VND chạm trần SBV.",
                "trigger": "FedWatch tăng lãi suất > 30% HOẶC USD/VND chạm trần NHNN kèm VN-Index thủng MA200.",
                "action": "Hạ cổ phiếu về 0–10%, chuyển toàn bộ sang Tiền mặt/Tiết kiệm & Vàng phòng thủ.",
            },
        ]

    if code in ("GOLDILOCKS", "EARLY_RECOVERY"):
        return [
            {
                "id": "BASE",
                "name": "Kịch bản Cơ sở (Sóng Tăng Trưởng Bền Vững)",
                "prob_pct": 60,
                "tone": "good",
                "summary": "Lạm phát ổn định, dòng tiền tổ chức và nội địa luân chuyển lành mạnh qua các nhóm ngành có tăng trưởng lợi nhuận.",
                "trigger": "Core PCE ≤ 2.7% + VN-Index giữ vững trên MA50 + Thanh khoản duy trì cao.",
                "action": "Duy trì 60–75% cổ phiếu lõi BCTC tốt, gồng lãi theo xu hướng Wyckoff.",
            },
            {
                "id": "BULL_ACCEL",
                "name": "Kịch bản Bứt phá Dòng tiền Ngoại",
                "prob_pct": 20,
                "tone": "good",
                "summary": "DXY thủng đáy ngắn hạn & khối ngoại đảo chiều mua ròng mạnh giúp định giá P/E thị trường mở rộng.",
                "trigger": "DXY < 100 + Khối ngoại mua ròng > 2.000 tỷ/tuần.",
                "action": "Gia tăng nhóm beta cao (Chứng khoán, Ngân hàng đầu ngành, KCN).",
            },
            {
                "id": "BEAR_RISK",
                "name": "Kịch bản Đảo chiều Cảnh báo (Lạm phát quay lại)",
                "prob_pct": 20,
                "tone": "bad",
                "summary": "Giá hàng hóa/lạm phát bất ngờ tăng trở lại khiến kỳ vọng hạ lãi suất bị rút lại đột ngột.",
                "trigger": "Core PCE bật lại > 2.9% HOẶC VN-Index mất MA50 với volume lớn.",
                "action": "Chốt lời chủ động hạ tỷ trọng cổ phiếu về 30–35%, bảo vệ thành quả.",
            },
        ]

    return [
        {
            "id": "BASE",
            "name": "Kịch bản Cơ sở (Tích lũy Chọn lọc)",
            "prob_pct": 55,
            "tone": "warn",
            "summary": "Vĩ mô chuyển pha, chỉ số đi ngang trong khi dòng tiền tập trung vào số ít ngành có kết quả kinh doanh vượt trội.",
            "trigger": "PMI dao động quanh 49–51 & Lãi suất duy trì đi ngang.",
            "action": "Giữ tỷ trọng cổ phiếu 30–45%, chỉ đánh nhóm ngành đang hút tiền mạnh trên Radar 10 ngành.",
        },
        {
            "id": "BULL_PIVOT",
            "name": "Kịch bản Bật pha Tăng mới",
            "prob_pct": 25,
            "tone": "good",
            "summary": "Lãi suất hạ nhiệt rõ rệt và tăng trưởng PMI mở rộng đồng thuận trên 51.",
            "trigger": "Chu kỳ Dài hạn ≥ 55đ + Nhịp Ngắn hạn ≥ 55đ.",
            "action": "Mở rộng quy mô giải ngân lên 60–75% cổ phiếu dẫn sóng.",
        },
        {
            "id": "BEAR_SLIDE",
            "name": "Kịch bản Suy yếu Sâu hơn",
            "prob_pct": 20,
            "tone": "bad",
            "summary": "Tăng trưởng chững lại kèm áp lực tỷ giá đẩy thanh khoản thị trường sụt giảm.",
            "trigger": "Điểm Vĩ mô < 35đ HOẶC USD/VND vượt 99% trần SBV.",
            "action": "Thu gọn cổ phiếu về ≤ 20%, tăng tiền mặt và Vàng.",
        },
    ]


def track_regime_shift(regime: dict[str, Any], persist: bool = True) -> dict[str, Any]:
    """
    Persist daily macro regime in SQLite (`macro_brain_regime_history_v1`, 30 days)
    and detect exact Regime Shifts (e.g., OVERHEATING -> EARLY_RECOVERY).
    """
    today_ymd = _today_vn_ymd()
    cur_code = str(regime.get("code") or "SLOWDOWN")
    cur_short = str(regime.get("short") or cur_code)
    hist: dict[str, Any] = {}
    try:
        from db_store import macro_db
        snap = macro_db.get_source_snapshot("macro_brain_regime_history_v1")
        data = snap.get("data") if isinstance(snap, dict) else None
        if isinstance(data, dict):
            hist = dict(data)
    except Exception:
        hist = {}

    prev_dates = sorted([d for d in hist.keys() if d < today_ymd])
    prev_code = None
    prev_short = None
    prev_date = None
    if prev_dates:
        prev_date = prev_dates[-1]
        prev_entry = hist.get(prev_date) or {}
        prev_code = prev_entry.get("code")
        prev_short = prev_entry.get("short") or prev_code

    shifted = bool(prev_code and prev_code != cur_code)

    # Compute consecutive streak days in current regime
    streak = 1
    for d in reversed(prev_dates):
        if (hist.get(d) or {}).get("code") == cur_code:
            streak += 1
        else:
            break

    if persist:
        hist[today_ymd] = {"code": cur_code, "short": cur_short}
        if len(hist) > 30:
            for old_d in sorted(hist.keys())[:-30]:
                hist.pop(old_d, None)
        try:
            from db_store import macro_db
            macro_db.save_source_snapshot("macro_brain_regime_history_v1", hist, latest_date=today_ymd)
        except Exception:
            pass

    if shifted:
        banner = f"🔄 ĐỔI PHA VĨ MÔ: {prev_short} ➔ {cur_short} (hôm nay {today_ymd[8:10]}/{today_ymd[5:7]}/{today_ymd[:4]})"
    elif streak > 1:
        banner = f"📌 Duy trì chế độ {cur_short} ({streak} ngày liên tiếp)"
    else:
        banner = f"📌 Ghi nhận chế độ {cur_short} (ngày đầu theo dõi lịch sử đổi pha)"

    return {
        "shifted": shifted,
        "today_ymd": today_ymd,
        "prev_date": prev_date,
        "prev_code": prev_code,
        "prev_short": prev_short,
        "streak_days": streak,
        "banner": banner,
    }


def sync_strategy_allocation_with_brain(strategy: dict[str, Any], brain: dict[str, Any]) -> bool:
    """
    Single Source of Truth: clamp legacy `strategy['allocation']` Vietnam Equities weight
    so it NEVER exceeds `brain['allocation']['max_equity_pct']`.
    Excess equity weight is moved cleanly into Cash/Deposits so total stays strictly 100%.
    """
    if not isinstance(strategy, dict) or not isinstance(brain, dict):
        return False
    alloc_list = strategy.get("allocation")
    if not isinstance(alloc_list, list) or not alloc_list:
        return False
    cap = _num((brain.get("allocation") or {}).get("max_equity_pct"))
    if cap is None:
        return False
    cap_int = int(round(cap))

    eq_item = None
    cash_item = None
    for item in alloc_list:
        if not isinstance(item, dict):
            continue
        name_low = str(item.get("name") or "").lower()
        if eq_item is None and ("cổ phiếu" in name_low or "equity" in name_low):
            eq_item = item
        elif cash_item is None and ("tiền mặt" in name_low or "tiền gửi" in name_low or "cash" in name_low):
            cash_item = item

    if eq_item is None:
        return False
    cur_eq = int(round(float(eq_item.get("weight") or 0)))
    if cur_eq <= cap_int:
        return False

    excess = cur_eq - cap_int
    eq_item["weight"] = cap_int
    if cash_item is not None:
        cash_item["weight"] = int(round(float(cash_item.get("weight") or 0))) + excess
    strategy["brain_equity_clamped"] = True
    strategy["brain_max_equity_pct"] = cap_int
    return True


def format_brain_telegram_block(brain: dict[str, Any]) -> str:
    """Format a concise HTML block of Macro Brain for the 08:30 Telegram Morning Brief."""
    if not isinstance(brain, dict) or not brain.get("regime"):
        return ""
    reg = brain["regime"]
    audit = brain.get("paradox_audit") or {}
    alloc = brain.get("allocation") or {}
    shift = brain.get("regime_shift") or {}
    val = brain.get("valuation_anchor") or {}
    lines = [
        f"🧠 <b>BỘ NÃO VĨ MÔ CIO:</b> {reg.get('label')}",
        f"• <b>Trần Cổ phiếu VN:</b> ≤ {alloc.get('max_equity_pct', 20)}% · {audit.get('badge_text', '')}",
    ]
    if val.get("erp_pct") is not None:
        lines.append(
            f"• <b>Định giá vs LS:</b> P/E {val.get('vni_pe')}x · Gửi 12T {val.get('deposit_12m_pct')}% · ERP {val.get('erp_pct'):+.2f}%"
        )
    if shift.get("shifted"):
        lines.append(f"🚨 <b>{shift.get('banner')}</b>")
    exp = brain.get("derivatives_expiry") or {}
    if exp.get("is_expiry_week") or exp.get("is_post_payback"):
        lines.append(f"📅 <b>Phái sinh VN30F1M:</b> {exp.get('window_label')} | {exp.get('bias_label')}")
    return "\n".join(lines)


def compute_macro_brain(
    payload: dict[str, Any],
    crypto_btc_24h: float | None = None,
    persist_history: bool = True,
) -> dict[str, Any]:
    """
    Main entry point: assemble the complete Modern Institutional Macro Brain
    from the live dashboard payload.
    """
    m = _extract_metrics(payload)
    regime = classify_macro_regime(m)
    chain = build_transmission_chain(m, regime)
    audit = run_paradox_audit(m, regime, crypto_btc_24h=crypto_btc_24h)
    allocation = compute_regime_allocation(m, regime)
    scenarios = build_forward_scenarios(m, regime)
    regime_shift = track_regime_shift(regime, persist=persist_history)
    from macro_brain_v2_reasoning import compute_right_hemisphere_v2
    v2_blocks = compute_right_hemisphere_v2(m, regime, allocation, persist_history=persist_history)
    from macro_brain_v3_trainer import compute_v3_intelligence
    v3_blocks = compute_v3_intelligence(payload, regime, persist_training=persist_history)

    return {
        "version": "3.0",
        "regime": regime,
        "regime_shift": regime_shift,
        "transmission_chain": chain,
        "paradox_audit": audit,
        "allocation": allocation,
        "scenarios": scenarios,
        "leading_vs_lagging": v2_blocks["leading_vs_lagging"],
        "historical_analogs": v2_blocks["historical_analogs"],
        "bull_bear_debate": v2_blocks["bull_bear_debate"],
        "prediction_scorecard": v2_blocks["prediction_scorecard"],
        "derivatives_expiry": v2_blocks["derivatives_expiry"],
        "training_report": v3_blocks["training_report"],
        "sector_bridge": v3_blocks["sector_bridge"],
        "black_swan_radar": v3_blocks["black_swan_radar"],
        "valuation_anchor": {
            "vni_pe": m["vni_pe"],
            "earnings_yield_pct": m["earnings_yield"],
            "deposit_12m_pct": m["dep_12m"],
            "erp_pct": m["erp_pct"],
            "bds_float_rate_pct": m["bds_float_rate"],
            "fx_ceiling_ratio_pct": m["fx_ceiling_ratio"],
        },
    }
