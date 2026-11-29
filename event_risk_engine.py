"""
VĨ MÔ PULSE — FOMC & High-Impact Macro Event Shock Guard Engine
Tách module độc lập (ECC Modular Architecture) để:
  1. Quét Lịch Kinh tế Mỹ 3★ tìm mốc công bố Lãi suất Fed (FOMC) / CPI / Core PCE gần nhất & đếm ngược T-x ngày.
  2. Tính Phạt Phi tuyến (Non-Linear Asymmetric Rate-Hike Shock) khi xác suất nâng lãi suất Fed tăng cao
     kèm hiệu ứng cộng hưởng nội tại VN (LSLNH ON căng / Vênh tỷ giá chợ đen cao).
  3. Tự động siết trần tỷ trọng cổ phiếu (equity_cap_pct) trước ngày G (T-14 -> T-0) để chống rủi ro Pre-FOMC De-risking.
  4. Sinh Ma trận 3 Kịch bản Hành động (Diều hâu / Đúng dự báo "Sell Rumor Buy News" / Mềm bất ngờ).
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

VN_TZ = timezone(timedelta(hours=7))

# Official FOMC rate decision dates (GMT+7 announcement early morning after US meeting)
# Used ONLY as safety fallback if live calendar window hasn't rolled forward far enough yet.
OFFICIAL_FOMC_DATES_YMD = [
    "2026-12-10",
    "2027-01-28",
    "2027-03-18",
    "2027-04-29",
    "2027-06-17",
]

_FOMC_PATTERN = re.compile(r"(fomc|fed\s+interest|federal\s+funds|lãi\s+suất\s+fed|quyết\s+định\s+lãi\s+suất)", re.I)
_INFL_PATTERN = re.compile(r"(core\s+pce|us\s+cpi|cpi\s+mỹ|lạm\s+phát\s+mỹ)", re.I)


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def find_next_fomc_or_key_event(
    calendar: dict[str, Any] | None,
    now_vn: datetime | None = None,
) -> dict[str, Any]:
    """Tìm sự kiện quyết định lãi suất Fed (FOMC) gần nhất từ lịch kinh tế live (hoặc lịch FOMC chính thức)."""
    now = now_vn or datetime.now(VN_TZ)
    today = now.date()
    events = (calendar or {}).get("events") or []

    fomc_candidates: list[tuple[int, dict[str, Any]]] = []
    other_candidates: list[tuple[int, dict[str, Any]]] = []

    for ev in events:
        if not isinstance(ev, dict):
            continue
        date_ymd = str(ev.get("date_ymd") or "")[:10]
        if not date_ymd:
            continue
        try:
            ev_dt = datetime.strptime(date_ymd, "%Y-%m-%d").date()
        except ValueError:
            continue
        days_left = (ev_dt - today).days
        if days_left < 0:
            continue
        title = f"{ev.get('title') or ''} {ev.get('raw_title') or ''}"
        if _FOMC_PATTERN.search(title):
            fomc_candidates.append((days_left, ev))
        elif _INFL_PATTERN.search(title):
            other_candidates.append((days_left, ev))

    if fomc_candidates:
        fomc_candidates.sort(key=lambda x: x[0])
        days_left, ev = fomc_candidates[0]
        return {
            "kind": "FOMC",
            "title": ev.get("title") or "Quyết định Lãi suất Fed (FOMC)",
            "date_ymd": ev.get("date_ymd"),
            "date_vn": ev.get("date_vn") or datetime.strptime(ev["date_ymd"], "%Y-%m-%d").strftime("%d/%m/%Y"),
            "time_vn": ev.get("time_vn") or "02:00",
            "days_until": days_left,
            "source": "live_calendar",
        }

    # Official FOMC schedule fallback (when calendar feed only looks 7 days ahead)
    for ymd in OFFICIAL_FOMC_DATES_YMD:
        ev_dt = datetime.strptime(ymd, "%Y-%m-%d").date()
        days_left = (ev_dt - today).days
        if 0 <= days_left <= 45:
            return {
                "kind": "FOMC",
                "title": "Quyết định Lãi suất Fed (FOMC) & Dot Plot",
                "date_ymd": ymd,
                "date_vn": ev_dt.strftime("%d/%m/%Y"),
                "time_vn": "02:00",
                "days_until": days_left,
                "source": "official_fomc_schedule",
            }

    if other_candidates:
        other_candidates.sort(key=lambda x: x[0])
        days_left, ev = other_candidates[0]
        return {
            "kind": "INFLATION",
            "title": ev.get("title") or "Công bố Lạm phát Mỹ (CPI / Core PCE)",
            "date_ymd": ev.get("date_ymd"),
            "date_vn": ev.get("date_vn") or "",
            "time_vn": ev.get("time_vn") or "19:30",
            "days_until": days_left,
            "source": "live_calendar",
        }

    return {
        "kind": "NONE",
        "title": "Chưa có sự kiện FOMC trong 45 ngày tới",
        "date_ymd": None,
        "date_vn": "—",
        "time_vn": "—",
        "days_until": 99,
        "source": "none",
    }


def compute_event_shock_guard(
    fedwatch: dict[str, Any] | None,
    vn_money_fx: dict[str, Any] | None,
    calendar: dict[str, Any] | None,
    us_cpi: float = 2.8,
    us_core_pce: float = 2.6,
    now_vn: datetime | None = None,
) -> dict[str, Any]:
    """
    Tính toán Lá chắn Sốc Lãi suất & Đếm ngược FOMC:
      - Áp phạt phi tuyến khi xác suất nâng lãi suất Fed (`prob_hike`) cao và cận ngày FOMC (T-14 -> T-0).
      - Khuếch đại rủi ro nếu nội tại VN đồng thời căng (LSLNH ON >= 5.5% hoặc Chợ đen vênh >= 1.5%).
      - Trả về: `score_penalty`, `equity_cap_pct`, `severity`, `countdown`, `priced_in_warning`, `scenarios`.
    """
    ev = find_next_fomc_or_key_event(calendar, now_vn=now_vn)
    days_until = int(ev.get("days_until", 99))

    contracts = (fedwatch or {}).get("contracts") or []
    nxt = contracts[0] if contracts else {}
    prob_hike = float(nxt.get("prob_hike") or 0.0)
    prob_cut = float(nxt.get("prob_cut") or 0.0)
    prob_hold = float(nxt.get("prob_hold") or max(0.0, 100.0 - prob_hike - prob_cut))
    fed_bias = str(nxt.get("bias") or "Giữ nguyên")

    ib_latest = ((vn_money_fx or {}).get("interbank") or {}).get("latest") or {}
    fx_latest = ((vn_money_fx or {}).get("fx_tiers") or {}).get("latest") or {}
    ib_on = ib_latest.get("on")
    fx_spread_pct = fx_latest.get("spread_free_bank_pct")

    # 1. Urgency multiplier based on countdown window (T-14 -> T-0)
    if ev["kind"] == "FOMC":
        if days_until <= 3:
            urgency = "IMMINENT"
            time_mult = 1.35
        elif days_until <= 14:
            urgency = "PRE_FOMC"
            time_mult = 1.15
        elif days_until <= 21:
            urgency = "WATCH"
            time_mult = 0.75
        else:
            urgency = "CALM"
            time_mult = 0.40
    else:
        urgency = "WATCH" if days_until <= 7 else "CALM"
        time_mult = 0.50 if days_until <= 7 else 0.25

    # 2. Asymmetric Non-Linear Rate-Hike Penalty (Hike shock hurts VN stocks much harder than Cut helps)
    base_hike_pen = 0.0
    reasons: list[str] = []
    infl_hot = (us_cpi >= 3.2) or (us_core_pce >= 3.0)

    if prob_hike >= 60.0:
        base_hike_pen = 7.0 + (prob_hike - 60.0) * 0.10
        reasons.append(f"Xác suất Fed nâng lãi rất cao ({prob_hike:.0f}%)")
    elif prob_hike >= 35.0:
        base_hike_pen = 3.5 + (prob_hike - 35.0) * 0.14
        reasons.append(f"Xác suất Fed nâng lãi tăng ({prob_hike:.0f}%)")
    elif prob_hike >= 18.0 and infl_hot:
        base_hike_pen = 2.5
        reasons.append(f"Rủi ro diều hâu (Hike {prob_hike:.0f}% · Core PCE {us_core_pce:.2f}%)")
    elif infl_hot and ev["kind"] == "FOMC" and days_until <= 14:
        base_hike_pen = 2.0
        reasons.append(f"Cận FOMC ({days_until} ngày) khi lạm phát Mỹ còn nóng (Core PCE {us_core_pce:.2f}%)")

    # 3. Domestic Vietnam Resonance Amplifier (Fed Hike + Tight VN Liquidity = Double Shock)
    resonance_pen = 0.0
    if base_hike_pen > 0:
        if ib_on is not None and float(ib_on) >= 5.5:
            resonance_pen += 3.0
            reasons.append(f"Cộng hưởng LSLNH ON căng ({float(ib_on):.2f}%)")
        if fx_spread_pct is not None and float(fx_spread_pct) >= 1.5:
            resonance_pen += 2.0
            reasons.append(f"Cộng hưởng Chợ đen vênh NHTM (+{float(fx_spread_pct):.2f}%)")

    raw_penalty = (base_hike_pen + resonance_pen) * time_mult
    score_penalty = round(_clamp(raw_penalty, 0.0, 14.0), 1)

    # 4. Dynamic Equity Budget Cap before FOMC
    equity_cap_pct: int | None = None
    if score_penalty >= 10.0:
        severity = "CRITICAL"
        tone = "rose"
        label = f"🔴 CẢNH BÁO ĐỎ FOMC ({ev['date_vn']} · Còn {days_until} ngày)"
        equity_cap_pct = 20
    elif score_penalty >= 5.5:
        severity = "HIGH"
        tone = "rose"
        label = f"🟠 PHÒNG THỦ TRƯỚC FOMC ({ev['date_vn']} · Còn {days_until} ngày)"
        equity_cap_pct = 25
    elif score_penalty >= 2.0:
        severity = "ELEVATED"
        tone = "amber"
        label = f"🟡 THEO DÕI SÁT FOMC ({ev['date_vn']} · Còn {days_until} ngày)"
        equity_cap_pct = 35 if days_until <= 5 else None
    else:
        severity = "LOW"
        tone = "emerald"
        label = f"🟢 Chế độ Bình thường · FOMC kế tiếp {ev['date_vn']}"
        equity_cap_pct = None

    # 5. Anti-Panic "Sell the Rumor, Buy the News" Guard
    if prob_hike >= 65.0 and days_until <= 14:
        priced_in_note = (
            "LƯU Ý BẪY 'SELL THE RUMOR, BUY THE NEWS': Thị trường đã chiết khấu trước rủi ro nâng lãi khá sâu trước ngày G. "
            "Không dùng margin & không bắt đáy sớm trước khi tin ra, nhưng cũng KHÔNG bán tháo hoảng loạn đúng đêm công bố nếu Fed không diều hâu vượt dự báo."
        )
    elif score_penalty >= 2.0:
        priced_in_note = (
            "Giai đoạn đếm ngược trước FOMC thường xảy ra rút vốn ngoại & co thanh khoản. "
            "Ưu tiên giữ cổ phiếu tiền mặt/cổ tức cao (SAB, VNM) và đợi xác nhận sau giờ G để mở vị thế mới."
        )
    else:
        priced_in_note = "Áp lực sốc lãi suất FOMC ngắn hạn đang ở mức kiểm soát — tuân thủ phân bổ theo La bàn Vĩ mô."

    # 6. Actionable 3-Scenario FOMC Matrix
    scenarios = [
        {
            "code": "HAWKISH_SHOCK",
            "tone": "rose",
            "title": "Kịch bản A · Sốc Diều hâu (Nâng lãi / Dot Plot cứng hơn dự báo)",
            "eq_target": "15% – 20% CP · 0% Margin",
            "action": "Giữ phòng thủ tối đa, ưu tiên Tiền mặt / Vàng / Cổ tức cao (SAB, VNM). Khóa mua mới nhóm Chứng khoán, BĐS, Công nghệ cho tới khi LSLNH ON hạ nhiệt.",
        },
        {
            "code": "IN_LINE",
            "tone": "amber",
            "title": "Kịch bản B · Đúng dự báo / Giữ nguyên mềm giọng (Buy the News)",
            "eq_target": "30% – 40% CP",
            "action": "Cú ép trước ngày G có thể tạo đáy Spring ngắn hạn → giải ngân chia 3 đợt vào nhóm Hội tụ 3 Trụ & Bluechip chiết khấu sâu (CTG, SAB, MBB, FPT).",
        },
        {
            "code": "DOVISH_SURPRISE",
            "tone": "emerald",
            "title": "Kịch bản C · Dovish / Hạ lãi bất ngờ",
            "eq_target": "50% – 60% CP (Risk-On)",
            "action": "DXY & US 10Y hạ nhanh, khối ngoại quay đầu mua ròng → mở rộng tỷ trọng cổ phiếu, bổ sung nhóm Beta cao (Ngân hàng, Thép, Bán lẻ, Chứng khoán).",
        },
    ]

    return {
        "active": score_penalty >= 2.0 or (ev["kind"] == "FOMC" and days_until <= 14),
        "severity": severity,
        "tone": tone,
        "label": label,
        "urgency": urgency,
        "event": ev,
        "prob_hike": round(prob_hike, 1),
        "prob_cut": round(prob_cut, 1),
        "prob_hold": round(prob_hold, 1),
        "fed_bias": fed_bias,
        "score_penalty": score_penalty,
        "equity_cap_pct": equity_cap_pct,
        "reasons": reasons or ["Chưa ghi nhận xung lực sốc nâng lãi suất bất thường"],
        "priced_in_note": priced_in_note,
        "scenarios": scenarios,
    }
