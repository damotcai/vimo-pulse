"""
VĨ MÔ PULSE — CIO Dossier Engine (Hồ sơ Quyết định 1 Trang: Định hình · Định lượng · Định tính)

Tổng hợp 100% dữ liệu thực (BCTC 5 năm/quý + Wyckoff + Trading EMA 34/89/200 + Tin đồn <= 30 ngày + Bộ não Vĩ mô CIO)
thành một bản Investment Memo duy nhất giúp nhà đầu tư ra quyết định có kỷ luật:
  1. ĐỊNH HÌNH (Positioning & Capital Discipline):
     - Khóa trần tỷ trọng theo Bộ não Vĩ mô CIO (Hard Defensive Veto khi trần CP <= 20%)
     - Mốc vào lệnh, Cắt lỗ cứng, Chốt lời TP1/TP2, Tỷ lệ R:R
     - Thông số mặc định cho Máy tính Đi vốn theo NAV thực tế
     - Checklist 5 Tiêu chí Kỷ luật Trước khi Bấm lệnh (tự chấm PASS / WARN / FAIL)
  2. ĐỊNH LƯỢNG (Hard Numbers & Earnings Momentum):
     - Điểm BCTC, F-Score, Beneish M-Score, Altman Z-Score, ROE, P/E, P/B, Biên an toàn
     - Động lượng Doanh thu & LNST quý gần nhất, Pha Wyckoff & Xu hướng EMA 34/89/200
  3. ĐỊNH TÍNH (100% Deterministic Qualitative Engine — Không gọi AI):
     - Con hào Kinh tế (Economic Moat 0–100: Rộng / Hẹp / Chưa rõ) trên 4 trụ từ BCTC 5 năm
     - Chất xúc tác 3–6 tháng (Catalysts) từ truyền dẫn Vĩ mô × Ngành × Chu kỳ giá
     - Điểm Phá vỡ Luận điểm (Thesis Killers — Khi nào mình SAI phải thoát dứt khoát)
     - Tin đồn thị trường <= 30 ngày (NewF319 / Facebook / Báo chí)
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

from security_utils import get_logger, validate_ticker

logger = get_logger("cio_dossier")
VN_TZ = timezone(timedelta(hours=7))


def _num(v: Any, default: float = 0.0) -> float:
    try:
        if v is None or v == "":
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _evaluate_economic_moat(bctc: dict[str, Any]) -> dict[str, Any]:
    """Đo lường Con hào Kinh tế (Economic Moat) 100% định tính hóa từ số liệu 5 năm BCTC thật."""
    mkt = bctc.get("market") or {}
    growth = bctc.get("growth") or {}
    scores = bctc.get("scores") or {}
    forensics = (bctc.get("valuation") or {}).get("forensics") or {}
    piotroski = bctc.get("piotroski") or {}

    roe = _num(mkt.get("roe"), 0.0)
    roa = _num(mkt.get("roa"), 0.0)
    div_y = _num(mkt.get("dividend_yield"), 0.0)
    mcap = _num(mkt.get("market_cap_bn"), 0.0)
    rev_cagr = _num(growth.get("rev_cagr_5y"), 0.0)
    npat_cagr = _num(growth.get("npat_cagr_5y"), 0.0)
    ocf = _num(growth.get("ocf_ttm_bn"), 0.0)
    npat = _num(growth.get("npat_ttm_bn"), 0.0)
    s_prof = _num(scores.get("profitability"), 50.0)
    s_health = _num(scores.get("health"), 50.0)
    s_quality = _num(scores.get("quality"), 50.0)
    f_score = int(_num(piotroski.get("score"), 5))
    beneish_flag = bool(forensics.get("beneish_flagged"))

    # Trụ 1: Sức mạnh định giá & Sinh lời trên vốn (0–30)
    p1 = 0.0
    if roe >= 18.0:
        p1 += 18.0
    elif roe >= 13.0:
        p1 += 13.0
    elif roe >= 9.0:
        p1 += 8.0
    else:
        p1 += 3.0
    p1 += _clamp((s_prof / 100.0) * 12.0, 0.0, 12.0)
    p1 = round(p1, 1)

    # Trụ 2: Tăng trưởng bền vững 5 năm (0–25)
    p2 = 0.0
    if rev_cagr >= 12.0 and npat_cagr >= 12.0:
        p2 = 23.0
    elif rev_cagr >= 8.0 or npat_cagr >= 10.0:
        p2 = 17.0
    elif rev_cagr >= 3.0 or npat_cagr >= 3.0:
        p2 = 11.0
    else:
        p2 = 5.0

    # Trụ 3: Sức khỏe tài chính & Dòng tiền thật (0–25)
    ocf_ratio = (ocf / npat) if npat > 0 else (1.0 if ocf > 0 else 0.0)
    p3 = _clamp((s_health / 100.0) * 14.0, 0.0, 14.0)
    if ocf_ratio >= 0.85:
        p3 += 8.0
    elif ocf_ratio >= 0.5:
        p3 += 5.0
    elif ocf > 0:
        p3 += 2.5
    if f_score >= 7:
        p3 += 3.0
    elif f_score >= 5:
        p3 += 1.5
    if beneish_flag:
        p3 = max(0.0, p3 - 8.0)
    p3 = round(_clamp(p3, 0.0, 25.0), 1)

    # Trụ 4: Vị thế Đầu ngành & Kỷ luật Cổ đông (0–20)
    p4 = 0.0
    if mcap >= 50000:
        p4 += 10.0
    elif mcap >= 15000:
        p4 += 7.5
    elif mcap >= 5000:
        p4 += 5.0
    else:
        p4 += 2.5
    if div_y >= 4.0:
        p4 += 6.0
    elif div_y >= 1.5:
        p4 += 4.0
    else:
        p4 += 1.5
    p4 += _clamp((s_quality / 100.0) * 4.0, 0.0, 4.0)
    p4 = round(_clamp(p4, 0.0, 20.0), 1)

    total = round(_clamp(p1 + p2 + p2 * 0 + p3 + p4, 0.0, 100.0), 1)
    if total >= 74.0 and not beneish_flag:
        rating = "Con hào Rộng (Wide Moat)"
        code = "WIDE"
        tone = "emerald"
        summary = "Doanh nghiệp đầu ngành có sức mạnh định giá cao, ROE bền bỉ và nền tảng tài chính vững."
    elif total >= 55.0 and not beneish_flag:
        rating = "Con hào Hẹp (Narrow Moat)"
        code = "NARROW"
        tone = "accent"
        summary = "Có lợi thế cạnh tranh nhất định trong ngành nhưng vẫn chịu ảnh hưởng chu kỳ kinh tế."
    else:
        rating = "Chưa rõ Con hào (No Moat)"
        code = "NONE"
        tone = "amber" if not beneish_flag else "rose"
        summary = (
            "Cảnh báo chất lượng lợi nhuận (Beneish M-Score) hoặc biên sinh lời chưa đủ bền vững — chỉ nên giao dịch ngắn hạn theo dòng tiền."
            if beneish_flag
            else "Lợi thế cạnh tranh chưa nổi trội hoặc hiệu quả vốn thấp — cần biên an toàn lớn hơn khi đầu tư."
        )

    pillars = [
        {
            "name": "Quyền định giá & ROE",
            "score": p1,
            "max": 30,
            "detail": f"ROE {roe:.1f}% · ROA {roa:.1f}% · Điểm sinh lời {s_prof:.0f}/100",
        },
        {
            "name": "Tăng trưởng 5 năm",
            "score": p2,
            "max": 25,
            "detail": f"CAGR Doanh thu {rev_cagr:+.1f}% · LNST {npat_cagr:+.1f}%",
        },
        {
            "name": "Tài chính & Tiền thật",
            "score": p3,
            "max": 25,
            "detail": f"F-Score {f_score}/9 · OCF/LNST {ocf_ratio:.2f}x" + (" · Cờ Beneish!" if beneish_flag else ""),
        },
        {
            "name": "Vị thế & Cổ đông",
            "score": p4,
            "max": 20,
            "detail": f"Vốn hóa {mcap:,.0f} tỷ · Cổ tức {div_y:.1f}%",
        },
    ]

    return {
        "score": total,
        "code": code,
        "rating": rating,
        "tone": tone,
        "summary": summary,
        "pillars": pillars,
    }


def _build_catalysts_and_killers(
    bctc: dict[str, Any],
    wyckoff: dict[str, Any],
    trading: dict[str, Any],
    rumors: dict[str, Any],
    brain: dict[str, Any],
    stop_loss: float,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Sinh danh sách Chất xúc tác 3–6 tháng (Catalysts) và Điểm phá vỡ luận điểm (Thesis Killers)."""
    catalysts: list[dict[str, str]] = []
    killers: list[dict[str, str]] = []

    val = bctc.get("valuation") or {}
    growth = bctc.get("growth") or {}
    macro_fusion = bctc.get("macro_fusion") or {}
    impacts = macro_fusion.get("impacts") or []
    upside = _num(val.get("upside_pct"), 0.0)
    npat_q = growth.get("npat_yoy_latest_q")
    rev_q = growth.get("rev_yoy_latest_q")

    # 1. Catalysts từ truyền dẫn vĩ mô thuận lợi của ngành
    for imp in impacts:
        if imp.get("direction") in ("positive", "bullish", "good", "tailwind"):
            title = str(imp.get("title") or imp.get("channel") or "").strip()
            detail = str(imp.get("explanation") or imp.get("macro_fact") or "").strip()
            if title:
                catalysts.append({"type": "Vĩ mô × Ngành", "title": title, "detail": detail})
        if len(catalysts) >= 2:
            break

    # 2. Catalyst từ tăng trưởng lợi nhuận quý gần nhất
    if npat_q is not None and _num(npat_q) >= 15.0:
        catalysts.append({
            "type": "Động lượng KQKD",
            "title": f"Lợi nhuận quý gần nhất tăng mạnh ({_num(npat_q):+.1f}% YoY)",
            "detail": f"Doanh thu quý {_num(rev_q):+.1f}% YoY — tạo lực đẩy định giá lại trong 1–2 quý tới.",
        })

    # 3. Catalyst từ định giá chiết khấu
    if upside >= 12.0:
        catalysts.append({
            "type": "Định giá hấp dẫn",
            "title": f"Chiết khấu {upside:+.1f}% so với Giá trị hợp lý 3 phương pháp",
            "detail": f"Giá hợp lý sau điều chỉnh vĩ mô: {_num(val.get('fair_value')):,.0f}đ.",
        })

    # 4. Catalyst từ cấu trúc Wyckoff / Trading
    wy_stage_obj = wyckoff.get("stage") if isinstance(wyckoff.get("stage"), dict) else {}
    wy_stage = str(wy_stage_obj.get("code") or (wyckoff.get("stage") if isinstance(wyckoff.get("stage"), str) else "") or "")
    wy_label = str(wy_stage_obj.get("label") or wyckoff.get("stage_vi") or "")
    if wy_stage in ("ACCUMULATION", "MARKUP") or "Tích lũy" in wy_label or "Đẩy giá" in wy_label:
        catalysts.append({
            "type": "Dòng tiền & Cấu trúc",
            "title": f"Cấu trúc Wyckoff thuận lợi ({wy_label or wy_stage})",
            "detail": str((wyckoff.get("fusion") or {}).get("alignment") or wyckoff.get("summary") or "Cung yếu dần, dòng tiền lớn đang nâng đỡ nền giá.")[:140],
        })

    if not catalysts:
        catalysts.append({
            "type": "Chờ kích hoạt",
            "title": "Chưa xuất hiện chất xúc tác ngắn hạn nổi trội",
            "detail": "Cần theo dõi thêm KQKD quý tới, sự cải thiện của vĩ mô hoặc phiên bùng nổ dòng tiền vượt kháng cự.",
        })

    # ── THESIS KILLERS (Điểm phá vỡ luận điểm — đo được bằng số cứng) ──
    if stop_loss > 0:
        killers.append({
            "severity": "Cứng (Kỹ thuật)",
            "rule": f"Đóng cửa thủng mốc cắt lỗ {stop_loss:,.0f}đ kèm khối lượng lớn",
            "action": "Cắt lỗ dứt khoát, không bình quân giá xuống khi cấu trúc hỗ trợ bị phá vỡ.",
        })

    # Killer từ rủi ro vĩ mô của chính ngành này
    neg_imp = next(
        (i for i in impacts if i.get("direction") in ("negative", "bearish", "bad", "headwind")),
        None,
    )
    if neg_imp:
        killers.append({
            "severity": "Vĩ mô × Ngành",
            "rule": str(neg_imp.get("title") or neg_imp.get("channel") or "Áp lực vĩ mô đè nặng nhóm ngành"),
            "action": str(neg_imp.get("explanation") or "Hạ tỷ trọng ngay nếu biến số vĩ mô tiếp tục xấu đi.")[:140],
        })

    # Killer từ KQKD / BCTC
    forensics = val.get("forensics") or {}
    if forensics.get("beneish_flagged"):
        killers.append({
            "severity": "Báo động BCTC",
            "rule": "Beneish M-Score đang bật cờ cảnh báo chất lượng lợi nhuận",
            "action": "Tránh nắm giữ dài hạn; kiểm tra kỹ khoản phải thu & dòng tiền hoạt động OCF trước khi giải ngân.",
        })
    else:
        killers.append({
            "severity": "Cơ bản (BCTC)",
            "rule": "Biên lợi nhuận gộp / LNST suy giảm 2 quý liên tiếp hoặc OCF âm kéo dài",
            "action": "Đóng luận điểm đầu tư cơ bản — chuyển sang danh sách theo dõi cho tới khi lợi nhuận tạo đáy.",
        })

    # Killer từ Bộ não Vĩ mô & Tin đồn 30 ngày
    brain_cap = _num((brain.get("allocation") or {}).get("max_equity_pct"), 50.0)
    killers.append({
        "severity": "Quản trị Hệ thống",
        "rule": (
            f"Bộ não Vĩ mô đang siết trần cổ phiếu ở mức {brain_cap:.0f}% (Phòng thủ)"
            if brain_cap <= 25
            else "Bộ não Vĩ mô chuyển pha Khủng hoảng thanh khoản / Trần CP bị hạ xuống ≤ 20%"
        ),
        "action": "Tự động thu hẹp quy mô vị thế về đúng trần danh mục, ưu tiên bảo toàn vốn.",
    })

    rumor_cnt = int(rumors.get("risk_count") or 0)
    if rumor_cnt > 0:
        killers.append({
            "severity": "Tin đồn 30 ngày",
            "rule": f"Đang có {rumor_cnt} tin bất lợi/tin đồn trong 30 ngày gần nhất",
            "action": "Kiểm chứng ngay trong tab Tin Đồn 30 ngày trước khi giải ngân mới.",
        })

    return catalysts[:4], killers[:4]


def _build_pretrade_checklist(
    bctc: dict[str, Any],
    wyckoff: dict[str, Any],
    trading: dict[str, Any],
    rumors: dict[str, Any],
    brain_max_eq: float,
    rr_ratio: float,
) -> list[dict[str, Any]]:
    """5 tiêu chí kỷ luật bắt buộc tự chấm trước khi bấm lệnh."""
    checks: list[dict[str, Any]] = []

    # 1. Vĩ mô CIO Brain
    if brain_max_eq >= 45:
        c1 = ("PASS", f"Vĩ mô cho phép tỷ trọng cổ phiếu tối đa {brain_max_eq:.0f}% NAV")
    elif brain_max_eq > 20:
        c1 = ("WARN", f"Vĩ mô thận trọng — trần cổ phiếu toàn danh mục giới hạn {brain_max_eq:.0f}% NAV")
    else:
        c1 = ("FAIL", f"Vĩ mô PHÒNG THỦ CỨNG (trần CP chỉ {brain_max_eq:.0f}%) — không mở vị thế lớn")
    checks.append({"id": "macro", "title": "1. Bối cảnh Vĩ mô (CIO Brain)", "status": c1[0], "detail": c1[1]})

    # 2. Chất lượng BCTC & Không gian lận
    f_score = int(_num((bctc.get("piotroski") or {}).get("score"), 5))
    beneish_flag = bool(((bctc.get("valuation") or {}).get("forensics") or {}).get("beneish_flagged"))
    if not beneish_flag and f_score >= 6:
        c2 = ("PASS", f"F-Score {f_score}/9 · Beneish M-Score sạch")
    elif not beneish_flag and f_score >= 4:
        c2 = ("WARN", f"F-Score trung bình ({f_score}/9) · Chưa thấy dấu hiệu làm đẹp BCTC")
    else:
        c2 = ("FAIL", f"F-Score yếu ({f_score}/9) hoặc Beneish M-Score bật cờ rủi ro")
    checks.append({"id": "bctc", "title": "2. Sức khỏe BCTC & Kiểm tra Gian lận", "status": c2[0], "detail": c2[1]})

    # 3. Định giá & Biên an toàn
    upside = _num((bctc.get("valuation") or {}).get("upside_pct"), 0.0)
    if upside >= 12.0:
        c3 = ("PASS", f"Có biên an toàn hấp dẫn ({upside:+.1f}% so với giá trị hợp lý)")
    elif upside >= -5.0:
        c3 = ("WARN", f"Định giá quanh vùng hợp lý ({upside:+.1f}%) — cần điểm mua kỹ thuật chặt")
    else:
        c3 = ("FAIL", f"Định giá đang cao hơn giá trị hợp lý ({upside:+.1f}%) — tránh mua đuổi")
    checks.append({"id": "valuation", "title": "3. Định giá & Biên an toàn", "status": c3[0], "detail": c3[1]})

    # 4. Cấu trúc giá Wyckoff & EMA 34/89/200
    wy_stage_obj = wyckoff.get("stage") if isinstance(wyckoff.get("stage"), dict) else {}
    wy_stage = str(wy_stage_obj.get("code") or (wyckoff.get("stage") if isinstance(wyckoff.get("stage"), str) else "") or "")
    wy_label = str(wy_stage_obj.get("label") or wyckoff.get("stage_vi") or wy_stage or "Đang tích lũy/đi ngang")
    tr_conf = trading.get("confluence") or {}
    tr_signal = str((trading.get("signal") or {}).get("code") or tr_conf.get("tone") or "").upper()
    if wy_stage in ("ACCUMULATION", "MARKUP") and tr_signal not in ("SELL", "STRONG_SELL", "AVOID", "ROSE", "DANGER"):
        c4 = ("PASS", f"Wyckoff ({wy_label}) & xu hướng ngắn hạn đồng thuận")
    elif wy_stage in ("DISTRIBUTION", "MARKDOWN") or tr_signal in ("SELL", "STRONG_SELL", "ROSE", "DANGER"):
        c4 = ("FAIL", f"Cấu trúc giá bất lợi ({wy_label}) — rủi ro bắt dao rơi")
    else:
        c4 = ("WARN", f"Cấu trúc giá trung tính ({wy_label}) — chờ xác nhận dòng tiền")
    checks.append({"id": "structure", "title": "4. Cấu trúc Wyckoff & Xu hướng EMA", "status": c4[0], "detail": c4[1]})

    # 5. Tin đồn 30 ngày & Tỷ lệ R:R
    r_cnt = int(rumors.get("risk_count") or 0)
    if r_cnt == 0 and rr_ratio >= 1.8:
        c5 = ("PASS", f"Tin đồn 30 ngày sạch · Tỷ lệ Lợi nhuận/Rủi ro R:R = {rr_ratio:.2f}:1")
    elif r_cnt == 0 and rr_ratio >= 1.2:
        c5 = ("WARN", f"Tin đồn sạch nhưng R:R chỉ {rr_ratio:.2f}:1 — nên canh nhịp chỉnh để tối ưu điểm vào")
    else:
        c5 = ("FAIL", f"Có {r_cnt} tin đồn bất lợi (30 ngày) hoặc R:R thấp ({rr_ratio:.2f}:1)")
    checks.append({"id": "rumor_rr", "title": "5. Tin đồn 30 ngày & Tỷ lệ R:R", "status": c5[0], "detail": c5[1]})

    return checks


def build_cio_dossier(
    ticker: str,
    dashboard: dict[str, Any] | None = None,
    macro_ctx: dict[str, Any] | None = None,
    *,
    bctc_data: dict[str, Any] | None = None,
    wyckoff_data: dict[str, Any] | None = None,
    trading_data: dict[str, Any] | None = None,
    rumor_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Lắp ráp Hồ sơ Quyết định 1 Trang (3 Trụ: Định hình · Định lượng · Định tính) cho 1 mã cổ phiếu."""
    sym = validate_ticker(ticker)
    dash = dashboard or {}
    brain = dash.get("macro_brain") or {}
    brain_alloc = brain.get("allocation") or {}
    brain_max_eq = _num(
        brain_alloc.get("max_equity_pct"),
        _num((macro_ctx or {}).get("equity_budget_pct"), 45.0),
    )
    macro_score = _num(
        (dash.get("strategy") or {}).get("total_score") or (dash.get("strategy") or {}).get("score"),
        _num((macro_ctx or {}).get("macro_score"), 50.0),
    )

    # Nạp song song 4 nguồn thật nếu chưa truyền vào (dễ unit test bằng injection)
    if bctc_data is None or wyckoff_data is None or trading_data is None or rumor_data is None:
        import bctc_macro_engine
        import fraud_shield_engine
        import trading_pro_engine
        import wyckoff_engine

        def _load_bctc() -> dict[str, Any]:
            bundle = bctc_macro_engine.load_company_bundle(sym, refresh_price=True)
            if not bundle:
                bundle = bctc_macro_engine.scrape_company(sym, save=True)
            if not bundle:
                return {}
            return bctc_macro_engine.analyze_company_with_macro(bundle, ctx)

        ctx = macro_ctx or bctc_macro_engine.extract_macro_context(dash)
        with ThreadPoolExecutor(max_workers=4) as ex:
            f_bctc = ex.submit(_load_bctc) if bctc_data is None else None
            f_wy = ex.submit(wyckoff_engine.analyze_symbol_wyckoff, sym, dash) if wyckoff_data is None else None
            f_tr = (
                ex.submit(
                    trading_pro_engine.analyze_trading_ticker,
                    sym,
                    macro_score=macro_score,
                    brain_max_equity=brain_max_eq,
                )
                if trading_data is None
                else None
            )
            f_ru = ex.submit(fraud_shield_engine.scan_ticker_fraud_news, sym, False) if rumor_data is None else None

            if f_bctc is not None:
                try:
                    bctc_data = f_bctc.result(timeout=25)
                except Exception as exc:
                    logger.warning("Dossier BCTC error (%s): %s", sym, exc)
                    bctc_data = {}
            if f_wy is not None:
                try:
                    wyckoff_data = f_wy.result(timeout=20)
                except Exception as exc:
                    logger.warning("Dossier Wyckoff error (%s): %s", sym, exc)
                    wyckoff_data = {}
            if f_tr is not None:
                try:
                    trading_data = f_tr.result(timeout=20)
                except Exception as exc:
                    logger.warning("Dossier Trading error (%s): %s", sym, exc)
                    trading_data = {}
            if f_ru is not None:
                try:
                    rumor_data = f_ru.result(timeout=15)
                except Exception as exc:
                    logger.warning("Dossier Rumor error (%s): %s", sym, exc)
                    rumor_data = {}

    bctc = bctc_data or {}
    wy = wyckoff_data or {}
    tr = trading_data or {}
    ru_raw = rumor_data or {}

    # Chuẩn hóa tin đồn 30 ngày
    ru_items = ru_raw.get("items") or ru_raw.get("articles") or []
    risk_items = [x for x in ru_items if (x.get("severity") or x.get("risk_level") or "").upper() in ("CRITICAL", "HIGH", "MEDIUM", "DANGER", "WARN")]
    rumors_clean = {
        "total_30d": len(ru_items),
        "risk_count": len(risk_items),
        "status_label": "Sạch tin xấu (30 ngày)" if len(risk_items) == 0 else f"Có {len(risk_items)} tin cần lưu ý (30 ngày)",
        "tone": "emerald" if len(risk_items) == 0 else ("rose" if len(risk_items) >= 2 else "amber"),
        "top_headlines": [
            {
                "title": str(x.get("title") or "")[:140],
                "source": str(x.get("source") or "Thị trường"),
                "date": str(x.get("published_vn") or x.get("date") or ""),
                "url": str(x.get("url") or x.get("link") or ""),
            }
            for x in (risk_items or ru_items)[:3]
        ],
    }

    # Giá & các mốc kế hoạch giao dịch (đơn vị VNĐ)
    mkt = bctc.get("market") or {}
    tr_plan = tr.get("trade_plan") or {}
    tr_price_obj = tr.get("price") if isinstance(tr.get("price"), dict) else {}
    tr_price_raw = _num(tr_price_obj.get("close") or (tr.get("price") if not isinstance(tr.get("price"), dict) else 0) or tr_plan.get("entry"), 0.0)
    tr_price_vnd = tr_price_raw * 1000.0 if 0 < tr_price_raw < 1000.0 else tr_price_raw
    wy_close_raw = _num(wy.get("close"), 0.0)
    wy_close_vnd = wy_close_raw * 1000.0 if 0 < wy_close_raw < 1000.0 else wy_close_raw
    cur_price = _num(mkt.get("current_price"), 0.0) or tr_price_vnd or wy_close_vnd
    if 0 < cur_price < 1000.0:
        cur_price *= 1000.0

    def _to_vnd(val: Any) -> float:
        x = _num(val, 0.0)
        return round(x * 1000.0, 0) if 0 < x < 1000.0 else round(x, 0)

    fair_value = _to_vnd((bctc.get("valuation") or {}).get("fair_value"))
    tr_stop = _to_vnd(tr_plan.get("stop_loss"))
    wy_ice = _to_vnd((wy.get("trading_range") or {}).get("ice_support") or (wy.get("levels") or {}).get("ice") or wy.get("ice"))
    tr_tp1 = _to_vnd(tr_plan.get("tp1"))
    tr_tp2 = _to_vnd(tr_plan.get("tp2"))

    # Chọn điểm cắt lỗ an toàn (không quá xa -8% và nằm dưới giá hiện tại)
    stop_candidates = [p for p in (tr_stop, wy_ice) if cur_price > 0 and 0.88 * cur_price <= p < cur_price * 0.99]
    stop_loss = max(stop_candidates) if stop_candidates else round(cur_price * 0.93, 0)
    stop_pct = round(((cur_price - stop_loss) / cur_price) * 100.0, 2) if cur_price > 0 else 7.0
    stop_pct = max(2.0, min(12.0, stop_pct))

    tp1 = tr_tp1 if tr_tp1 > cur_price * 1.03 else (fair_value if fair_value > cur_price * 1.06 else round(cur_price * 1.12, 0))
    tp2 = tr_tp2 if tr_tp2 > tp1 * 1.03 else round(max(tp1 * 1.08, fair_value), 0)
    reward_pct = round(((tp1 - cur_price) / cur_price) * 100.0, 2) if cur_price > 0 else 12.0
    rr_ratio = round(reward_pct / stop_pct, 2) if stop_pct > 0 else 1.5

    # Trụ 3: Định tính (Moat + Catalysts + Thesis Killers)
    moat = _evaluate_economic_moat(bctc)
    catalysts, killers = _build_catalysts_and_killers(bctc, wy, tr, rumors_clean, brain, stop_loss)

    # Checklist 5 tiêu chí
    checklist = _build_pretrade_checklist(bctc, wy, tr, rumors_clean, brain_max_eq, rr_ratio)
    pass_cnt = sum(1 for c in checklist if c["status"] == "PASS")
    fail_cnt = sum(1 for c in checklist if c["status"] == "FAIL")

    # Kết luận Định hình (Action Verdict — tôn trọng tuyệt đối Hard Veto từ Bộ não Vĩ mô!)
    bctc_score = _num((bctc.get("scores") or {}).get("total"), 50.0)
    hard_veto = brain_max_eq <= 20.0 or macro_score < 35.0
    if hard_veto:
        verdict = "PHÒNG THỦ / QUAN SÁT (Vĩ mô khóa trần CP)"
        verdict_code = "DEFENSIVE_VETO"
        verdict_tone = "rose"
        max_single_pos_pct = min(7.0, max(5.0, round(brain_max_eq * 0.35, 1)))
        action_note = (
            f"Bộ não Vĩ mô CIO đang khóa trần cổ phiếu toàn danh mục ở mức {brain_max_eq:.0f}%. "
            f"Chỉ giải ngân thăm dò tối đa {max_single_pos_pct:.0f}% NAV nếu đạt ít nhất 4/5 tiêu chí kỷ luật, tuyệt đối không dùng margin."
        )
    elif pass_cnt >= 4 and fail_cnt == 0:
        verdict = "ƯU TIÊN GIẢI NGÂN THEO KỶ LUẬT"
        verdict_code = "BUY_DISCIPLINED"
        verdict_tone = "emerald"
        max_single_pos_pct = min(15.0, round(brain_max_eq * 0.30, 1))
        action_note = (
            f"Hội tụ tốt cả 3 trụ ({pass_cnt}/5 tiêu chí PASS, Moat {moat['score']:.0f}/100, R:R {rr_ratio:.2f}:1). "
            f"Có thể giải ngân tối đa {max_single_pos_pct:.0f}% NAV chia 2 nhịp, tuân thủ cắt lỗ cứng tại {stop_loss:,.0f}đ."
        )
    elif fail_cnt >= 2:
        verdict = "KHÔNG MUA / ĐỨNG NGOÀI"
        verdict_code = "AVOID"
        verdict_tone = "rose"
        max_single_pos_pct = 0.0
        action_note = f"Vi phạm {fail_cnt}/5 tiêu chí kỷ luật trước khi bấm lệnh — đứng ngoài bảo toàn vốn và chờ cấu trúc rõ ràng hơn."
    else:
        verdict = "THEO DÕI / CHỜ ĐIỂM VÀO TỐI ƯU"
        verdict_code = "WATCH_WAIT"
        verdict_tone = "amber"
        max_single_pos_pct = min(10.0, round(brain_max_eq * 0.22, 1))
        action_note = (
            f"Đạt {pass_cnt}/5 tiêu chí PASS — doanh nghiệp có điểm sáng nhưng chưa đủ hội tụ hoàn hảo. "
            f"Chỉ thăm dò tối đa {max_single_pos_pct:.0f}% NAV hoặc chờ giá chiết khấu thêm."
        )

    wy_stage_obj = wy.get("stage") if isinstance(wy.get("stage"), dict) else {}
    wy_stage_label = str(wy_stage_obj.get("label") or wy.get("stage_vi") or (wy.get("stage") if isinstance(wy.get("stage"), str) else "") or "Chưa xác định")
    wy_sub_phase = str(wy_stage_obj.get("sub_phase") or wy.get("phase_code") or "")
    tr_conf = tr.get("confluence") or {}
    tr_signal_label = str((tr.get("signal") or {}).get("label") or tr_conf.get("action") or "Trung tính")
    tr_ema_method = next((m for m in (tr.get("methods") or []) if "EMA" in str(m.get("name") or m.get("title") or "").upper()), None)
    tr_ema_label = str(
        (tr.get("ema_status") or {}).get("label")
        or (tr_ema_method or {}).get("signal")
        or (tr_ema_method or {}).get("verdict")
        or (tr_ema_method or {}).get("summary")
        or "EMA 34/89/200"
    )[:70]
    tr_rsi = tr.get("rsi14") if tr.get("rsi14") is not None else tr_price_obj.get("rsi14")

    return {
        "available": True,
        "ticker": sym,
        "company_name": bctc.get("company_name") or sym,
        "sector_vi": bctc.get("sector_vi") or "Chứng khoán Việt Nam",
        "exchange": bctc.get("exchange") or "HOSE",
        "updated_at_vn": datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y"),
        # ── TRỤ 1: ĐỊNH HÌNH (Positioning & Capital Discipline) ──
        "positioning": {
            "verdict": verdict,
            "verdict_code": verdict_code,
            "verdict_tone": verdict_tone,
            "hard_veto": hard_veto,
            "action_note": action_note,
            "brain_regime": (brain.get("regime") or {}).get("name_vi") or (macro_ctx or {}).get("regime_name") or "Trung tính",
            "brain_max_equity_pct": round(brain_max_eq, 1),
            "macro_score": round(macro_score, 1),
            "current_price": round(cur_price, 0),
            "stop_loss": round(stop_loss, 0),
            "stop_loss_pct": stop_pct,
            "tp1": round(tp1, 0),
            "tp2": round(tp2, 0),
            "reward_pct": reward_pct,
            "rr_ratio": rr_ratio,
            "max_single_pos_pct": max_single_pos_pct,
            "default_risk_pct": 1.5,
            "checklist": checklist,
            "checklist_pass": pass_cnt,
            "checklist_total": len(checklist),
        },
        # ── TRỤ 2: ĐỊNH LƯỢNG (Hard Numbers & Structure) ──
        "quantitative": {
            "bctc_score": round(bctc_score, 1),
            "pure_bctc_score": round(_num((bctc.get("scores") or {}).get("pure_bctc"), bctc_score), 1),
            "macro_fit_score": round(_num((bctc.get("scores") or {}).get("macro_fit"), 50.0), 1),
            "piotroski_score": (bctc.get("piotroski") or {}).get("score"),
            "altman_z": (bctc.get("altman") or {}).get("score"),
            "beneish_flagged": bool(((bctc.get("valuation") or {}).get("forensics") or {}).get("beneish_flagged")),
            "pe": mkt.get("pe"),
            "pb": mkt.get("pb"),
            "roe": mkt.get("roe"),
            "dividend_yield": mkt.get("dividend_yield"),
            "fair_value": fair_value,
            "upside_pct": (bctc.get("valuation") or {}).get("upside_pct"),
            "rev_yoy_q": (bctc.get("growth") or {}).get("rev_yoy_latest_q"),
            "npat_yoy_q": (bctc.get("growth") or {}).get("npat_yoy_latest_q"),
            "wyckoff_stage": wy_stage_label,
            "wyckoff_phase": wy_sub_phase,
            "trading_signal": tr_signal_label,
            "ema_alignment": tr_ema_label,
            "rsi14": tr_rsi,
        },
        # ── TRỤ 3: ĐỊNH TÍNH (100% Deterministic Qualitative) ──
        "qualitative": {
            "moat": moat,
            "catalysts": catalysts,
            "thesis_killers": killers,
            "rumors_30d": rumors_clean,
        },
    }
