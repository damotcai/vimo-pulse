"""
CIO Macro Brain v2.0 — Right-Hemisphere Human-Like Reasoning Layer (0-API, Deterministic).
==========================================================================================
Augments the Left-Hemisphere guardrails (`macro_brain_engine.py`) with 4 institutional
human-CIO thinking capabilities:
  1. Leading vs Lagging Indicator Separation (2–6 week early warning vs past confirmation).
  2. Historical Vietnam Macro Analog Matcher (6 canonical VN-Index regimes 2018–2025).
  3. Bull vs Bear Devil's Advocate Debate + Single Deciding Factor & Invalidation Rule.
  4. Prediction Calibration Scorecard (logs daily regime calls & grades accuracy vs actual VN-Index).
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

VN_TZ = timezone(timedelta(hours=7))


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _today_vn_ymd() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# 1. Leading vs Lagging Separation (Early-Warning Divergence)
# ---------------------------------------------------------------------------
def compute_leading_vs_lagging(m: dict[str, Any]) -> dict[str, Any]:
    """
    Separate forward-looking market pricing (Leading, 2–6 weeks ahead) from
    backward-looking macro prints (Lagging: CPI/PCE/PMI/Unemployment).
    """
    # Leading components (each 0..100, higher = more supportive for VN equities)
    us10y = m.get("us10y")
    if us10y is None:
        s_y10 = 50.0
    else:
        # 3.5% -> 90, 4.2% -> 55, 4.9%+ -> 15
        s_y10 = _clamp(95.0 - (us10y - 3.4) * 52.0, 8.0, 95.0)

    dxy = m.get("dxy")
    if dxy is None:
        s_dxy = 50.0
    else:
        # 98 -> 88, 102 -> 56, 106+ -> 18
        s_dxy = _clamp(92.0 - (dxy - 97.5) * 9.0, 10.0, 95.0)

    fx_p = float((m.get("pillars") or {}).get("fx", 10.0))
    tech_p = float((m.get("pillars") or {}).get("technical", 10.0))
    s_flow_fx = _clamp((fx_p / 20.0) * 100.0, 5.0, 98.0)
    s_mkt_px = _clamp((tech_p / 20.0) * 100.0, 5.0, 98.0)

    cut_p = m.get("fed_cut_prob")
    hike_p = m.get("fed_hike_prob") or 0.0
    if cut_p is not None:
        s_fed_exp = _clamp(45.0 + cut_p * 0.5 - hike_p * 1.1, 5.0, 95.0)
    else:
        s_fed_exp = float((m.get("pillars") or {}).get("monetary", 10.0)) * 5.0

    leading_score = int(round(_clamp(
        0.22 * s_y10 + 0.22 * s_dxy + 0.20 * s_flow_fx + 0.18 * s_mkt_px + 0.18 * s_fed_exp,
        5.0,
        98.0,
    )))

    # Lagging components (official published data: Inflation, PMI, Labor)
    p = m.get("pillars") or {}
    s_infl = float(p.get("inflation", 10.0)) * 5.0
    s_growth = float(p.get("growth", 10.0)) * 5.0
    unemp = m.get("us_unemp")
    s_labor = 75.0 if (unemp is not None and unemp <= 4.3) else 45.0 if (unemp is not None and unemp <= 5.0) else 25.0
    if unemp is None:
        s_labor = 55.0

    lagging_score = int(round(_clamp(0.45 * s_infl + 0.35 * s_growth + 0.20 * s_labor, 5.0, 98.0)))
    gap = leading_score - lagging_score

    if gap <= -12:
        signal_code = "EARLY_WARNING_DOWN"
        signal_label = "⚠️ Cảnh báo Sớm: Chỉ báo Đi trước xấu hơn số liệu quá khứ"
        signal_tone = "bad"
        summary = (
            f"Chỉ báo Đi trước ({leading_score}/100: US10Y, DXY, Khối ngoại, Kỳ vọng Fed) đang thấp hơn "
            f"Chỉ báo Quá khứ ({lagging_score}/100) tới {abs(gap)} điểm — thị trường đang chiết khấu trước rủi ro 2–6 tuần."
        )
    elif gap >= 12:
        signal_code = "EARLY_PIVOT_UP"
        signal_label = "🌱 Tín hiệu Tạo đáy Sớm: Chỉ báo Đi trước đang hồi phục trước"
        signal_tone = "good"
        summary = (
            f"Số liệu quá khứ ({lagging_score}/100) còn trễ, nhưng Chỉ báo Đi trước ({leading_score}/100) đã dẫn trước +{gap} điểm "
            "— dòng tiền thông minh bắt đầu nhìn sang chu kỳ nới lỏng 2–6 tuần tới."
        )
    else:
        signal_code = "ALIGNED"
        signal_label = "⚖️ Đồng pha giữa Chỉ báo Đi trước & Xác nhận Quá khứ"
        signal_tone = "warn" if leading_score < 50 else "good"
        summary = (
            f"Chỉ báo Đi trước ({leading_score}/100) và Xác nhận Quá khứ ({lagging_score}/100) đang vận động đồng pha "
            "(chưa có phân kỳ đảo chiều đột biến)."
        )

    return {
        "leading_score": leading_score,
        "lagging_score": lagging_score,
        "gap": gap,
        "signal_code": signal_code,
        "signal_label": signal_label,
        "signal_tone": signal_tone,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# 2. Historical Vietnam Macro Analog Matcher (6 Canonical Regimes 2018–2025)
# ---------------------------------------------------------------------------
HISTORICAL_ANALOGS: list[dict[str, Any]] = [
    {
        "id": "OCT_2023_US10Y_5PCT",
        "period": "Tháng 09–10/2023",
        "title": "Sốc US10Y chạm 5.0% & DXY vọt 106.5",
        "vec": {"us10y": 4.95, "dxy": 106.5, "core_pce": 3.5, "vn_pmi": 49.7, "fx_ratio": 98.5, "vni_pe": 12.5},
        "vni_drawdown": "-17.5% từ đỉnh (1.250 → 1.028)",
        "bottom_time": "~6 tuần · Tạo đáy ngay khi US10Y quay đầu dưới 4.7%",
        "winning_sectors": "Chứng khoán, Thép, Ngân hàng đầu ngành (sau khi tạo đáy)",
        "lesson": "Khi US10Y sát 5%, không bắt đáy sớm ở nhịp rơi đầu tiên; chờ lợi suất Mỹ tạo đỉnh 2 phiên liên tiếp mới giải ngân.",
    },
    {
        "id": "APR_2024_FX_CEILING",
        "period": "Tháng 04/2024",
        "title": "Tỷ giá USD/VND sát trần SBV & Hút tín phiếu",
        "vec": {"us10y": 4.65, "dxy": 105.8, "core_pce": 2.8, "vn_pmi": 50.3, "fx_ratio": 99.6, "vni_pe": 13.5},
        "vni_drawdown": "-9.5% nhanh (1.285 → 1.165)",
        "bottom_time": "~3 tuần · Hồi phục chữ V khi DXY hạ nhiệt",
        "winning_sectors": "Công nghệ (FPT), Xuất khẩu, Cảng biển, Ngân hàng",
        "lesson": "Áp lực tỷ giá khiến khối ngoại bán ròng mạnh nhưng kinh tế thực còn tốt → giữ tiền mặt chờ cú rũ sạch margin rồi gom cổ phiếu tăng trưởng lợi nhuận thật.",
    },
    {
        "id": "SEP_2022_FED_SHOCK",
        "period": "Tháng 09–11/2022",
        "title": "Bão Fed tăng lãi + Căng thanh khoản Trái phiếu DN",
        "vec": {"us10y": 4.25, "dxy": 112.0, "core_pce": 5.1, "vn_pmi": 50.6, "fx_ratio": 99.8, "vni_pe": 10.5},
        "vni_drawdown": "-33% (1.290 → 873)",
        "bottom_time": "~10 tuần · Tạo đáy khi P/E < 10x & LSLNH hạ nhiệt",
        "winning_sectors": "Tiền mặt & Vàng trong lúc rơi; Ngân hàng & Chứng khoán lúc bật đáy",
        "lesson": "Cấm tuyệt đối dùng margin khi cả lạm phát Mỹ lẫn tỷ giá VN cùng quá nóng; giữ tiền sống sót mới ăn được sóng hồi lớn.",
    },
    {
        "id": "Q2_2020_COVID_PIVOT",
        "period": "Quý 2/2020",
        "title": "Fed cắt lãi về 0% · Khởi sóng Tiền rẻ",
        "vec": {"us10y": 0.70, "dxy": 97.0, "core_pce": 1.2, "vn_pmi": 48.0, "fx_ratio": 95.0, "vni_pe": 12.0},
        "vni_drawdown": "Bật tăng +45% trong 6 tháng sau đáy",
        "bottom_time": "Tạo đáy đi trước kinh tế thực 1–2 quý",
        "winning_sectors": "Ngân hàng, Chứng khoán, Thép, Bán lẻ",
        "lesson": "Khi Fed xoay trục bơm tiền mạnh, chứng khoán chạy trước số liệu PMI/GDP rất xa.",
    },
    {
        "id": "Y2021_GOLDILOCKS",
        "period": "Năm 2021",
        "title": "Tăng trưởng Vàng (Goldilocks) & Thanh khoản kỷ lục",
        "vec": {"us10y": 1.50, "dxy": 92.5, "core_pce": 2.3, "vn_pmi": 53.5, "fx_ratio": 94.5, "vni_pe": 15.5},
        "vni_drawdown": "Tăng +35% cả năm (1.100 → 1.500)",
        "bottom_time": "Mọi nhịp chỉnh 5–7% đều là cơ hội gom",
        "winning_sectors": "Ngân hàng, Chứng khoán, Thép, BĐS, Cảng biển",
        "lesson": "Chỉ đánh tỷ trọng lớn 70–85% khi cả tiền rẻ lẫn tăng trưởng cùng đồng thuận.",
    },
    {
        "id": "Q4_2018_FED_QT",
        "period": "Quý 4/2018",
        "title": "Fed hút tiền QT & Chiến tranh Thương mại",
        "vec": {"us10y": 3.15, "dxy": 97.0, "core_pce": 2.0, "vn_pmi": 53.8, "fx_ratio": 97.8, "vni_pe": 15.2},
        "vni_drawdown": "-15% rồi đi ngang tích lũy 6 tháng",
        "bottom_time": "~8 tuần · Thị trường phân hóa cực mạnh",
        "winning_sectors": "BĐS KCN, Dệt may/Xuất khẩu, Điện/Nước cổ tức cao",
        "lesson": "PMI Việt Nam rất khỏe nhưng Fed hút thanh khoản vẫn làm chỉ số đi ngang/chỉnh; chỉ chọn lọc ngành hưởng lợi riêng biệt.",
    },
]


def match_historical_analogs(m: dict[str, Any], top_k: int = 2) -> list[dict[str, Any]]:
    """Compute weighted feature similarity against 6 canonical VN-Index historical regimes."""
    cur = {
        "us10y": m.get("us10y") if m.get("us10y") is not None else 4.2,
        "dxy": m.get("dxy") if m.get("dxy") is not None else 102.0,
        "core_pce": m.get("us_core_pce") if m.get("us_core_pce") is not None else 2.8,
        "vn_pmi": m.get("vn_pmi") if m.get("vn_pmi") is not None else 50.5,
        "fx_ratio": m.get("fx_ceiling_ratio") if m.get("fx_ceiling_ratio") is not None else 97.0,
        "vni_pe": m.get("vni_pe") if m.get("vni_pe") is not None else 13.0,
    }
    # Scales (typical range per feature) & weights (heavier on US10Y, DXY, Core PCE, FX)
    specs = {
        "us10y": (1.8, 0.25),
        "dxy": (8.0, 0.25),
        "core_pce": (1.5, 0.20),
        "fx_ratio": (3.0, 0.15),
        "vn_pmi": (5.0, 0.08),
        "vni_pe": (5.0, 0.07),
    }

    scored: list[dict[str, Any]] = []
    for a in HISTORICAL_ANALOGS:
        dist_sq = 0.0
        for k, (scale, w) in specs.items():
            diff = (float(cur[k]) - float(a["vec"][k])) / scale
            dist_sq += w * (diff * diff)
        dist = math.sqrt(dist_sq)
        sim_pct = int(round(_clamp(100.0 * math.exp(-0.68 * dist), 20.0, 96.0)))
        scored.append({
            "id": a["id"],
            "period": a["period"],
            "title": a["title"],
            "similarity_pct": sim_pct,
            "vni_drawdown": a["vni_drawdown"],
            "bottom_time": a["bottom_time"],
            "winning_sectors": a["winning_sectors"],
            "lesson": a["lesson"],
        })

    scored.sort(key=lambda x: x["similarity_pct"], reverse=True)
    return scored[:top_k]


# ---------------------------------------------------------------------------
# 3. Bull vs Bear Devil's Advocate Debate (Self-Critique)
# ---------------------------------------------------------------------------
def build_bull_bear_debate(m: dict[str, Any], regime: dict[str, Any]) -> dict[str, Any]:
    """Generate the 3 sharpest Bull points vs 3 sharpest Bear points + 1 Deciding Factor."""
    bull_pts: list[str] = []
    bear_pts: list[str] = []

    # Dynamic Bull arguments from actual live numbers
    if m.get("erp_pct") is not None and m["erp_pct"] >= 2.0:
        bull_pts.append(
            f"Định giá rẻ hấp dẫn: P/E nhóm đầu ngành chỉ ~{m['vni_pe']:.2f}x (ERP {m['erp_pct']:+.2f}% so với gửi 12T {m['dep_12m']:.2f}%) — biên an toàn dài hạn lớn."
        )
    if (m.get("vn_pmi") or 0) >= 50.0 or (m.get("us_pmi") or 0) >= 50.0:
        bull_pts.append(
            f"Kinh tế thực vẫn mở rộng (PMI Mỹ {m.get('us_pmi') or 'N/A'} · PMI VN {m.get('vn_pmi') or 'N/A'}) — nền tảng lợi nhuận doanh nghiệp chưa gãy."
        )
    if (m.get("spread_10y_2y") or 0) >= 0:
        bull_pts.append(
            f"Đường cong lợi suất 10Y–2Y dương ({m['spread_10y_2y']:+.2f}%) — chưa phát tín hiệu suy thoái kinh tế tức thì."
        )
    if (m.get("fx_ceiling_ratio") or 100) < 98.5:
        bull_pts.append(
            f"Tỷ giá USD/VND ({m['fx_ceiling_ratio']:.1f}% trần SBV) vẫn còn đệm an toàn so với ngưỡng báo động đỏ."
        )
    if not bull_pts:
        bull_pts.append("Kỳ vọng mặt bằng lãi suất nội địa duy trì ổn định hỗ trợ phục hồi tín dụng nửa cuối năm.")
    while len(bull_pts) < 3:
        bull_pts.append("Dòng tiền nội địa chờ trực sẵn bên ngoài sẽ quay lại mạnh ngay khi áp lực khối ngoại hạ nhiệt.")

    # Dynamic Bear arguments from actual live numbers
    if (m.get("us10y") or 0) >= 4.4 or (m.get("dxy") or 0) >= 103.5:
        bear_pts.append(
            f"Chi phí vốn USD cực đắt: US10Y {m.get('us10y') or 'N/A'}% & DXY {m.get('dxy') or 'N/A'} hút dòng tiền toàn cầu về USD, đè nặng thị trường mới nổi."
        )
    if (m.get("us_core_pce") or 0) >= 2.8:
        bear_pts.append(
            f"Lạm phát Mỹ cứng đầu (Core PCE {m['us_core_pce']:.2f}% > mục tiêu 2%) khiến Fed khó hạ lãi suất sớm — 'tin tốt kinh tế thành tin xấu chứng khoán'."
        )
    if (m.get("foreign_5d_bn") or 0) < -500:
        bear_pts.append(
            f"Khối ngoại tiếp tục rút ròng ({m['foreign_5d_bn']:+,.0f} tỷ / 5 phiên), tạo nguồn cung treo liên tục ở nhóm Bluechip."
        )
    if m.get("vni_close") and m.get("vni_ma50") and m["vni_close"] < m["vni_ma50"]:
        bear_pts.append(
            f"Kỹ thuật suy yếu: VN-Index ({m['vni_close']:,.1f}) nằm dưới MA50 ({m['vni_ma50']:,.1f}) — xu hướng ngắn hạn vẫn do phe bán kiểm soát."
        )
    if (m.get("bds_float_rate") or 0) >= 9.3:
        bear_pts.append(
            f"Lãi vay thả nổi BĐS ước tính ~{m['bds_float_rate']:.1f}% gây sức ép lên nhóm doanh nghiệp đòn bẩy cao."
        )
    while len(bear_pts) < 3:
        bear_pts.append("Rủi ro địa chính trị và biến động giá dầu có thể khiến kỳ vọng lạm phát bật tăng bất ngờ.")

    code = regime["code"]
    if code in ("OVERHEATING", "STAGFLATION", "LIQUIDITY_CRISIS"):
        verdict = "Phe Gấu đang chiếm ưu thế ngắn hạn — ưu tiên phòng thủ, không bắt dao rơi."
        deciding = "Lợi suất US10Y có hạ dưới 4.4% & DXY dưới 103 hay không (nếu chưa, mọi nhịp hồi chỉ là hồi kỹ thuật T+)."
        invalidation = (
            "Luận điểm Phòng thủ này sẽ BỊ PHÁ VỠ (chuyển sang Gom mạnh) nếu đồng thời: "
            "Core PCE giảm dưới 2.7% + US10Y rơi dưới 4.3% + VN-Index vượt lại MA50 kèm khối ngoại dừng bán ròng."
        )
    elif code in ("GOLDILOCKS", "EARLY_RECOVERY"):
        verdict = "Phe Bò đang nắm quyền chủ động — ưu tiên nắm giữ cổ phiếu đầu ngành."
        deciding = "Thanh khoản thị trường & đà mở rộng độ rộng HOSE (số mã tăng phải áp đảo mã giảm)."
        invalidation = (
            "Luận điểm Tích cực này sẽ BỊ PHÁ VỠ (phải hạ tỷ trọng ngay) nếu Core PCE bật lại > 2.9% "
            "HOẶC VN-Index gãy MA50 với thanh khoản bán đột biến."
        )
    else:
        verdict = "Hai phe giằng co phân hóa — đánh chọn lọc theo Radar Dòng tiền 10 ngành."
        deciding = "Hướng bứt phá của DXY (mốc 103.5) và dòng tiền khối ngoại trong 5 phiên kế tiếp."
        invalidation = (
            "Thế giằng co sẽ kết thúc theo hướng Xấu nếu USD/VND vượt 99% trần SBV, "
            "hoặc theo hướng Tốt nếu Chu kỳ Dài hạn và Nhịp Ngắn hạn cùng vượt 55/100."
        )

    return {
        "bull_points": bull_pts[:3],
        "bear_points": bear_pts[:3],
        "verdict": verdict,
        "deciding_factor": deciding,
        "invalidation_rule": invalidation,
    }


# ---------------------------------------------------------------------------
# 4. Prediction Calibration Scorecard (Self-Grading Memory)
# ---------------------------------------------------------------------------
def track_and_grade_predictions(
    m: dict[str, Any],
    regime: dict[str, Any],
    allocation: dict[str, Any],
    persist: bool = True,
) -> dict[str, Any]:
    """
    Log daily regime prediction (`regime_code`, `max_equity_pct`, `vni_close`) into
    SQLite (`macro_brain_predictions_v1`, up to 180 days) and grade past calls
    after >= 5 calendar days against actual VN-Index return.
    """
    today_ymd = _today_vn_ymd()
    vni_now = m.get("vni_close")
    eq_cap = int(allocation.get("max_equity_pct") or 20)
    stance_dir = "DEFENSIVE" if eq_cap <= 25 else "BULLISH" if eq_cap >= 55 else "NEUTRAL"

    hist: dict[str, Any] = {}
    try:
        from db_store import macro_db
        snap = macro_db.load_source_snapshot("macro_brain_predictions_v1")
        if isinstance(snap, dict):
            hist = dict(snap)
    except Exception:
        hist = {}

    if persist and vni_now:
        hist[today_ymd] = {
            "date": today_ymd,
            "regime": regime.get("code"),
            "regime_short": regime.get("short"),
            "stance": stance_dir,
            "eq_cap": eq_cap,
            "vni": round(float(vni_now), 2),
        }
        if len(hist) > 180:
            for old_d in sorted(hist.keys())[:-180]:
                hist.pop(old_d, None)
        try:
            from db_store import macro_db
            macro_db.save_source_snapshot("macro_brain_predictions_v1", hist, latest_date=today_ymd)
        except Exception:
            pass

    # Grade eligible past calls (>= 5 calendar days old)
    today_dt = datetime.strptime(today_ymd, "%Y-%m-%d")
    graded = 0
    correct = 0
    recent: list[dict[str, Any]] = []
    for d_str in sorted(hist.keys(), reverse=True):
        entry = hist[d_str]
        if not isinstance(entry, dict) or not entry.get("vni"):
            continue
        age_days = (today_dt - datetime.strptime(d_str, "%Y-%m-%d")).days
        status = "Đang theo dõi"
        ret_pct = None
        if age_days >= 5 and vni_now:
            ret_pct = round(((float(vni_now) / float(entry["vni"])) - 1.0) * 100.0, 2)
            st = entry.get("stance")
            if st == "DEFENSIVE":
                ok = ret_pct <= 1.5
            elif st == "BULLISH":
                ok = ret_pct >= 0.5
            else:
                ok = abs(ret_pct) <= 4.0
            graded += 1
            if ok:
                correct += 1
                status = f"✅ Đúng ({ret_pct:+.1f}%)"
            else:
                status = f"❌ Lệch ({ret_pct:+.1f}%)"
        if len(recent) < 5:
            recent.append({
                "date_vn": f"{d_str[8:10]}/{d_str[5:7]}/{d_str[:4]}",
                "regime_short": entry.get("regime_short") or entry.get("regime"),
                "eq_cap": entry.get("eq_cap"),
                "vni": entry.get("vni"),
                "status": status,
            })

    accuracy_pct = round((correct / graded) * 100.0, 1) if graded > 0 else None
    summary = (
        f"Tỷ lệ phán đoán chuẩn: {accuracy_pct:.1f}% ({correct}/{graded} kỳ đã đối chiếu thực tế VN-Index)."
        if accuracy_pct is not None else
        f"Đã ghi nhận {len(hist)} phiên vào Sổ Tự Chấm Điểm — tự động đối chiếu độ chính xác sau mỗi 5 / 15 / 30 ngày."
    )

    return {
        "total_logged": len(hist),
        "graded_count": graded,
        "correct_count": correct,
        "accuracy_pct": accuracy_pct,
        "summary": summary,
        "recent_log": recent,
    }


def compute_right_hemisphere_v2(
    m: dict[str, Any],
    regime: dict[str, Any],
    allocation: dict[str, Any],
    persist_history: bool = True,
) -> dict[str, Any]:
    """Assemble all 4 Right-Hemisphere Human-Like Reasoning blocks for CIO Brain v2.0."""
    return {
        "leading_vs_lagging": compute_leading_vs_lagging(m),
        "historical_analogs": match_historical_analogs(m, top_k=2),
        "bull_bear_debate": build_bull_bear_debate(m, regime),
        "prediction_scorecard": track_and_grade_predictions(m, regime, allocation, persist=persist_history),
    }
