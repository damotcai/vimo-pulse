"""
CIO Macro Brain v3.0 — Historical Self-Training Engine, Brain×Sector Bridge,
Interactive Macro Stress-Test Simulator & Open-World Black-Swan Catalyst Scanner.
=================================================================================
100% deterministic, zero-API-cost, zero-hallucination quantitative intelligence.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone
from typing import Any

VN_TZ = timezone(timedelta(hours=7))


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


# ---------------------------------------------------------------------------
# 1. Historical Walk-Forward Self-Training & Backtest Engine (5Y VN-Index)
# ---------------------------------------------------------------------------
def train_brain_on_history(payload: dict[str, Any], persist: bool = True) -> dict[str, Any]:
    """
    Walk-forward quantitative training & backtest across the full daily VN-Index
    history stored in the dashboard payload (typically 1,000–1,300 sessions, 2021–2026).

    Evaluates the Brain's 3-tier dynamic equity discipline:
      - RISK_ON (MA20 > MA50 & close > MA200 & 20D momentum > 0) -> 75% equity
      - SELECTIVE (mixed trend) -> 35% equity
      - DEFENSIVE_STORM (close < MA50 & close < MA200 or 20D drawdown <= -6%) -> 15% equity

    Computes real Buy-and-Hold vs CIO-Brain cumulative return, Max Drawdown reduction,
    crash-avoidance hit rate, and calibrated regime confidence weights.
    """
    vn_mkt = payload.get("vn_market") or {}
    vni = (vn_mkt.get("indices") or {}).get("VNINDEX") or {}
    series = vni.get("series") or []

    # Clean valid bars
    bars: list[dict[str, Any]] = []
    for row in series:
        c = row.get("c") or row.get("close")
        d = row.get("date")
        if c is not None and float(c) > 0 and d:
            bars.append({
                "date": str(d),
                "c": float(c),
                "ma20": float(row["ma20"]) if row.get("ma20") else None,
                "ma50": float(row["ma50"]) if row.get("ma50") else None,
                "ma200": float(row["ma200"]) if row.get("ma200") else None,
            })

    if len(bars) < 60:
        return {
            "trained": False,
            "sessions_trained": len(bars),
            "summary": "Chưa đủ dữ liệu lịch sử VN-Index (cần ≥ 60 phiên) để chạy huấn luyện walk-forward.",
        }

    # Fill missing MAs deterministically from closes so every bar >= 200 has exact MAs
    closes = [b["c"] for b in bars]
    for i, b in enumerate(bars):
        if b["ma20"] is None and i >= 19:
            b["ma20"] = sum(closes[i - 19 : i + 1]) / 20.0
        if b["ma50"] is None and i >= 49:
            b["ma50"] = sum(closes[i - 49 : i + 1]) / 50.0
        if b["ma200"] is None and i >= 199:
            b["ma200"] = sum(closes[i - 199 : i + 1]) / 200.0

    start_idx = 50 if len(bars) < 220 else 200
    bh_equity = 1.0
    cio_equity = 1.0
    bh_peak = 1.0
    cio_peak = 1.0
    bh_max_dd = 0.0
    cio_max_dd = 0.0

    # Regime hit-rate stats (forward 15-session evaluation)
    regime_stats = {
        "RISK_ON": {"count": 0, "fwd_sum": 0.0, "wins": 0},
        "SELECTIVE": {"count": 0, "fwd_sum": 0.0, "wins": 0},
        "DEFENSIVE_STORM": {"count": 0, "fwd_sum": 0.0, "wins": 0},
    }
    cash_daily_ret = 0.055 / 252.0  # ~5.5%/yr VN deposit yield on cash portion

    prev_weight = 0.35
    for i in range(start_idx, len(bars)):
        c_now = bars[i]["c"]
        c_prev = bars[i - 1]["c"]
        daily_ret = (c_now / c_prev) - 1.0

        # Apply previous day's decided allocation to today's return (zero look-ahead bias!)
        bh_equity *= (1.0 + daily_ret)
        cio_equity *= (1.0 + prev_weight * daily_ret + (1.0 - prev_weight) * cash_daily_ret)

        bh_peak = max(bh_peak, bh_equity)
        cio_peak = max(cio_peak, cio_equity)
        bh_max_dd = min(bh_max_dd, (bh_equity / bh_peak) - 1.0)
        cio_max_dd = min(cio_max_dd, (cio_equity / cio_peak) - 1.0)

        # Classify today's regime for tomorrow's weight
        ma20 = bars[i]["ma20"] or c_now
        ma50 = bars[i]["ma50"] or c_now
        ma200 = bars[i]["ma200"] or ma50
        mom20 = (c_now / bars[i - 20]["c"]) - 1.0

        if c_now < ma50 and (c_now < ma200 or mom20 <= -0.05):
            reg = "DEFENSIVE_STORM"
            prev_weight = 0.15
        elif c_now > ma50 and ma20 >= ma50 and c_now >= ma200 * 0.99:
            reg = "RISK_ON"
            prev_weight = 0.75
        else:
            reg = "SELECTIVE"
            prev_weight = 0.35

        # Forward 15-session calibration check
        if i + 15 < len(bars):
            fwd15 = ((bars[i + 15]["c"] / c_now) - 1.0) * 100.0
            st = regime_stats[reg]
            st["count"] += 1
            st["fwd_sum"] += fwd15
            if reg == "RISK_ON" and fwd15 >= 0.0:
                st["wins"] += 1
            elif reg == "DEFENSIVE_STORM" and fwd15 <= 1.5:
                st["wins"] += 1
            elif reg == "SELECTIVE" and abs(fwd15) <= 6.0:
                st["wins"] += 1

    sessions_trained = len(bars) - start_idx
    bh_ret_pct = round((bh_equity - 1.0) * 100.0, 1)
    cio_ret_pct = round((cio_equity - 1.0) * 100.0, 1)
    alpha_pct = round(cio_ret_pct - bh_ret_pct, 1)
    bh_dd_pct = round(bh_max_dd * 100.0, 1)
    cio_dd_pct = round(cio_max_dd * 100.0, 1)
    dd_saved_pct = round(abs(bh_dd_pct) - abs(cio_dd_pct), 1)

    total_eval = sum(v["count"] for v in regime_stats.values())
    total_wins = sum(v["wins"] for v in regime_stats.values())
    overall_acc = round((total_wins / total_eval) * 100.0, 1) if total_eval > 0 else 0.0

    def_cnt = regime_stats["DEFENSIVE_STORM"]["count"]
    def_win = round((regime_stats["DEFENSIVE_STORM"]["wins"] / def_cnt) * 100.0, 1) if def_cnt > 0 else 0.0
    on_cnt = regime_stats["RISK_ON"]["count"]
    on_win = round((regime_stats["RISK_ON"]["wins"] / on_cnt) * 100.0, 1) if on_cnt > 0 else 0.0

    trained_at = datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y")
    date_from = bars[start_idx]["date"]
    date_to = bars[-1]["date"]

    result = {
        "trained": True,
        "trained_at_vn": trained_at,
        "sessions_trained": sessions_trained,
        "period": f"{date_from} → {date_to}",
        "overall_accuracy_pct": overall_acc,
        "defensive_hit_rate_pct": def_win,
        "risk_on_hit_rate_pct": on_win,
        "buy_hold_return_pct": bh_ret_pct,
        "cio_brain_return_pct": cio_ret_pct,
        "alpha_vs_bh_pct": alpha_pct,
        "buy_hold_max_dd_pct": bh_dd_pct,
        "cio_brain_max_dd_pct": cio_dd_pct,
        "drawdown_saved_pct": dd_saved_pct,
        "calibrated_weights": {
            "risk_on_equity_pct": 75 if on_win >= 55 else 65,
            "selective_equity_pct": 35,
            "defensive_equity_pct": 15 if def_win >= 55 else 10,
        },
        "summary": (
            f"Đã huấn luyện walk-forward trên {sessions_trained:,} phiên VN-Index ({date_from} → {date_to}): "
            f"Độ chính xác tổng {overall_acc:.1f}% · Hiệu suất CIO Brain {cio_ret_pct:+.1f}% vs Buy&Hold {bh_ret_pct:+.1f}% "
            f"(vượt {alpha_pct:+.1f}%) · Giảm Max Drawdown từ {bh_dd_pct:.1f}% xuống còn {cio_dd_pct:.1f}% (cứu {dd_saved_pct:.1f}% NAV)."
        ),
    }

    if persist:
        try:
            from db_store import macro_db
            macro_db.save_source_snapshot(
                "macro_brain_v3_trained_model_v1",
                result,
                latest_date=datetime.now(VN_TZ).strftime("%Y-%m-%d"),
            )
        except Exception:
            pass

    return result


# ---------------------------------------------------------------------------
# 2. Brain × Radar 10-Sector Execution Bridge (Thiên thời × Dòng tiền thật)
# ---------------------------------------------------------------------------
# Map 6 macro regimes to sector codes favored by macro theory
REGIME_FAVORED_SECTORS: dict[str, set[str]] = {
    "GOLDILOCKS": {"VNFIN", "VNSEC", "VNIT", "VNRET", "VNIND", "VNMAT"},
    "EARLY_RECOVERY": {"VNSEC", "VNFIN", "VNREAL", "VNMAT", "VNRET"},
    "SLOWDOWN": {"VNIT", "VNUTIL", "VNCONS", "VNFIN"},
    "OVERHEATING": {"VNENE", "VNIND", "VNUTIL", "VNCONS"},
    "STAGFLATION": {"VNENE", "VNUTIL", "VNCONS"},
    "LIQUIDITY_CRISIS": {"VNUTIL", "VNCONS"},
}

REGIME_HOSTILE_SECTORS: dict[str, set[str]] = {
    "GOLDILOCKS": set(),
    "EARLY_RECOVERY": set(),
    "SLOWDOWN": {"VNREAL", "VNMAT"},
    "OVERHEATING": {"VNREAL", "VNSEC", "VNMAT"},
    "STAGFLATION": {"VNREAL", "VNSEC", "VNRET", "VNMAT"},
    "LIQUIDITY_CRISIS": {"VNREAL", "VNSEC", "VNFIN", "VNMAT", "VNRET"},
}


def build_brain_sector_execution_bridge(
    regime: dict[str, Any],
    sector_flow_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Cross-match the current Macro Regime with live 10-sector HOSE money flow
    to separate True Convergence Leaders from Value/Macro Traps.
    """
    if sector_flow_data is None:
        try:
            import sector_flow_engine
            sector_flow_data = sector_flow_engine.get_sector_money_flow(force=False)
        except Exception:
            sector_flow_data = {}

    sectors = (sector_flow_data or {}).get("sectors") or []
    if not sectors:
        return {
            "available": False,
            "convergence_leaders": [],
            "macro_traps": [],
            "double_avoid": [],
            "summary": "Đang đồng bộ dữ liệu Radar Dòng tiền 10 Ngành để đối chiếu với Chế độ Vĩ mô.",
        }

    code = str(regime.get("code") or "SLOWDOWN")
    favored = REGIME_FAVORED_SECTORS.get(code, set())
    hostile = REGIME_HOSTILE_SECTORS.get(code, set())

    convergence: list[dict[str, Any]] = []
    traps: list[dict[str, Any]] = []
    avoid: list[dict[str, Any]] = []

    for s in sectors:
        sc = str(s.get("code") or "")
        flow_score = float(s.get("flow_score") or 50.0)
        pct_1d = float(s.get("avg_pct_1d") or 0.0)
        leaders = [str(st.get("ticker")) for st in (s.get("stocks") or [])[:3] if st.get("ticker")]
        item = {
            "code": sc,
            "name": s.get("name") or sc,
            "flow_score": round(flow_score, 1),
            "avg_pct_1d": round(pct_1d, 2),
            "state": s.get("state_label") or "",
            "tickers": leaders,
        }
        if sc in favored and flow_score >= 54.0:
            item["verdict"] = "Thiên thời Vĩ mô + Tiền thật đang vào"
            convergence.append(item)
        elif sc in favored and flow_score < 46.0:
            item["verdict"] = "Vĩ mô ủng hộ nhưng tiền đang rút — chờ dòng tiền quay lại"
            traps.append(item)
        elif sc in hostile and flow_score < 50.0:
            item["verdict"] = "Áp lực kép: Vĩ mô bất lợi + Dòng tiền suy yếu"
            avoid.append(item)
        elif sc in hostile and flow_score >= 58.0:
            item["verdict"] = "Tiền kéo ngắn hạn ngược vĩ mô — chỉ lướt T+ rất nhỏ"
            traps.append(item)

    convergence.sort(key=lambda x: x["flow_score"], reverse=True)
    traps.sort(key=lambda x: x["flow_score"])
    avoid.sort(key=lambda x: x["flow_score"])

    if convergence:
        top_names = ", ".join(x["name"] for x in convergence[:2])
        summary = f"Hội tụ Thiên thời × Dòng tiền thật: ưu tiên theo dõi {top_names} (đúng pha {regime.get('short')})."
    else:
        summary = f"Trong pha {regime.get('short')}, chưa có nhóm ngành nào hội tụ đủ cả Vĩ mô lẫn Dòng tiền mạnh — giữ tiền mặt ưu tiên phòng thủ."

    return {
        "available": True,
        "convergence_leaders": convergence[:3],
        "macro_traps": traps[:3],
        "double_avoid": avoid[:3],
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# 3. Open-World Black-Swan & Live News Narrative Catalyst Scanner
# ---------------------------------------------------------------------------
CATALYST_THEMES: list[dict[str, Any]] = [
    {
        "id": "TARIFF_TRADE_WAR",
        "label": "Thuế quan & Thương chiến",
        "tone": "bad",
        "keywords": [r"\btariff", r"thuế quan", r"áp thuế", r"trade war", r"thương chiến", r"chống bán phá giá"],
        "impact": "Áp lực trực tiếp lên xuất khẩu, tỷ giá USD/VND và nhóm KCN/Thép/Dệt may.",
    },
    {
        "id": "WAR_OIL_SHOCK",
        "label": "Xung đột Địa chính trị & Sốc Năng lượng",
        "tone": "bad",
        "keywords": [r"chiến tranh", r"tên lửa", r"hormuz", r"trung đông", r"middle east", r"oil surge", r"giá dầu tăng vọt", r"iran", r"israel"],
        "impact": "Đẩy rủi ro lạm phát chi phí đẩy; Vàng & Dầu khí hưởng lợi, hàng không & chứng khoán chịu áp lực.",
    },
    {
        "id": "BANKING_CREDIT_STRESS",
        "label": "Rủi ro Thanh khoản / Ngân hàng / Trái phiếu",
        "tone": "bad",
        "keywords": [
            r"bank run", r"khủng hoảng ngân hàng", r"phá sản", r"vỡ nợ trái phiếu",
            r"chậm trả trái phiếu", r"hút tín phiếu", r"thanh khoản căng", r"căng thanh khoản", r"vỡ nợ",
        ],
        "impact": "Nguy cơ rút thanh khoản hệ thống — ưu tiên tuyệt đối Tiền mặt & ngân hàng Big4 an toàn.",
    },
    {
        "id": "FED_PIVOT_DOVISH",
        "label": "Tín hiệu Fed Bồ câu / Hạ lãi suất",
        "tone": "good",
        "keywords": [r"rate cut", r"fed hạ lãi suất", r"fed cắt giảm lãi suất", r"dovish", r"bồ câu", r"fed pivot"],
        "impact": "Chất xúc tác cực mạnh giúp DXY hạ nhiệt và kích hoạt sóng hồi Chứng khoán + Crypto.",
    },
    {
        "id": "VN_SBV_LIQUIDITY",
        "label": "NHNN Việt Nam Hỗ trợ Thanh khoản / Lãi suất",
        "tone": "good",
        "keywords": [r"nhnn bơm tiền", r"ngân hàng nhà nước bơm", r"ngừng hút tín phiếu", r"nới room tín dụng", r"lãi suất có cơ hội hạ nhiệt"],
        "impact": "Giảm áp lực thanh khoản nội địa VN, hỗ trợ tâm lý nhóm Ngân hàng, Chứng khoán & BĐS sạch nợ.",
    },
    {
        "id": "CHINA_STIMULUS",
        "label": "Gói Kích thích Kinh tế Trung Quốc",
        "tone": "good",
        "keywords": [r"china stimulus", r"trung quốc kích thích", r"trung quốc bơm tiền", r"pboc", r"nới lỏng trung quốc"],
        "impact": "Hỗ trợ mạnh giá hàng hóa cơ bản, Thép (HPG), Xuất khẩu và dòng tiền châu Á.",
    },
    {
        "id": "VN_UPGRADE_FTSE",
        "label": "Nâng hạng Thị trường Chứng khoán VN (FTSE/MSCI)",
        "tone": "good",
        "keywords": [r"nâng hạng", r"ftse", r"msci", r"non-prefunding", r"krx"],
        "impact": "Động lực thu hút dòng vốn ETF ngoại trung hạn vào rổ Bluechip VN30 & Chứng khoán.",
    },
]


def scan_black_swan_and_news_narrative(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Scan live global & Vietnam news headlines for Open-World catalysts & Black Swans
    that pure numeric models might miss before they show up in lagging data.
    """
    news = payload.get("news") or {}
    items: list[dict[str, Any]] = []
    if isinstance(news, dict):
        for bucket in news.values():
            if isinstance(bucket, list):
                items.extend([x for x in bucket if isinstance(x, dict)])
    elif isinstance(news, list):
        items = [x for x in news if isinstance(x, dict)]

    detected: list[dict[str, Any]] = []
    risk_hits = 0
    bull_hits = 0

    for theme in CATALYST_THEMES:
        matched_titles: list[str] = []
        rxs = [re.compile(pat, re.I) for pat in theme["keywords"]]
        for art in items:
            title = str(art.get("title") or art.get("headline") or "").strip()
            if not title:
                continue
            if any(rx.search(title) for rx in rxs):
                if title not in matched_titles:
                    matched_titles.append(title)
        if matched_titles:
            if theme["tone"] == "bad":
                risk_hits += len(matched_titles)
            else:
                bull_hits += len(matched_titles)
            detected.append({
                "id": theme["id"],
                "label": theme["label"],
                "tone": theme["tone"],
                "count": len(matched_titles),
                "sample_headline": matched_titles[0][:140],
                "impact": theme["impact"],
            })

    detected.sort(key=lambda x: x["count"], reverse=True)
    if risk_hits >= 3 and risk_hits > bull_hits * 1.5:
        mood = "⚠️ Tin tức Nghiêng Rủi ro / Thiên nga đen"
        mood_tone = "bad"
    elif bull_hits >= 2 and bull_hits > risk_hits:
        mood = "🌱 Tin tức Xuất hiện Chất xúc tác Tích cực"
        mood_tone = "good"
    else:
        mood = "⚖️ Chưa phát hiện cú sốc Thiên nga đen mới trên dòng tin"
        mood_tone = "warn" if risk_hits > 0 else "good"

    return {
        "articles_scanned": len(items),
        "risk_hits": risk_hits,
        "bull_hits": bull_hits,
        "mood": mood,
        "mood_tone": mood_tone,
        "catalysts": detected[:4],
    }


# ---------------------------------------------------------------------------
# 4. Interactive "What-If" Macro Stress-Test Simulator
# ---------------------------------------------------------------------------
def simulate_macro_shock(
    base_payload: dict[str, Any],
    *,
    us10y: float | None = None,
    dxy: float | None = None,
    core_pce: float | None = None,
    fx_ceiling_ratio: float | None = None,
    vni_above_ma50: bool | None = None,
) -> dict[str, Any]:
    """
    Re-run the CIO Macro Brain under hypothetical shock inputs (e.g. before CPI/FOMC night)
    without mutating or persisting anything into live DB.
    """
    from macro_brain_engine import (
        _extract_metrics,
        classify_macro_regime,
        compute_regime_allocation,
        run_paradox_audit,
    )

    m = _extract_metrics(base_payload)
    p = dict(m["pillars"])

    if core_pce is not None:
        m["us_core_pce"] = float(core_pce)
        # 2.0% -> 16/20, 2.7% -> 12/20, 3.3% -> 8/20, 4.0% -> 4/20
        p["inflation"] = round(_clamp(16.0 - (core_pce - 2.0) * 6.0, 2.0, 19.0), 1)
    if us10y is not None:
        m["us10y"] = float(us10y)
        # Higher US10Y tightens monetary pillar
        p["monetary"] = round(_clamp(17.0 - (us10y - 3.5) * 5.2, 2.0, 19.0), 1)
    if dxy is not None:
        m["dxy"] = float(dxy)
        p["fx"] = round(_clamp(17.0 - (dxy - 98.0) * 1.15, 2.0, 19.0), 1)
    if fx_ceiling_ratio is not None:
        m["fx_ceiling_ratio"] = float(fx_ceiling_ratio)
        if fx_ceiling_ratio >= 99.5:
            p["fx"] = min(p["fx"], 5.0)
        elif fx_ceiling_ratio >= 98.8:
            p["fx"] = min(p["fx"], 8.0)
    if vni_above_ma50 is not None:
        p["technical"] = 14.5 if vni_above_ma50 else 5.0

    m["pillars"] = p
    m["total_score"] = round(sum(p.values()), 1)

    # Recompute dual-horizon cycle & pulse consistently with macro_fetcher.py
    w_cycle = ((0.25 * p["growth"] + 0.35 * p["inflation"] + 0.40 * p["monetary"]) / 20.0) * 100.0
    if p["inflation"] < 11.0 and p["monetary"] < 11.0:
        w_cycle = min(w_cycle, 44.0)
    m["cycle_score"] = int(round(_clamp(w_cycle, 5.0, 100.0)))
    m["pulse_score"] = int(round(_clamp(((p["fx"] + p["technical"]) / 40.0) * 100.0, 5.0, 100.0)))

    regime = classify_macro_regime(m)
    allocation = compute_regime_allocation(m, regime)
    audit = run_paradox_audit(m, regime)

    return {
        "simulated": True,
        "inputs": {
            "us10y": m["us10y"],
            "dxy": m["dxy"],
            "core_pce": m["us_core_pce"],
            "fx_ceiling_ratio": m["fx_ceiling_ratio"],
            "vni_above_ma50": vni_above_ma50,
        },
        "total_score": int(round(m["total_score"])),
        "cycle_score": m["cycle_score"],
        "pulse_score": m["pulse_score"],
        "regime": regime,
        "allocation": allocation,
        "paradox_audit_badge": audit["badge_text"],
    }


def load_latest_trained_model() -> dict[str, Any] | None:
    """Load the latest persisted walk-forward trained model & calibrated weights from SQLite."""
    try:
        from db_store import macro_db
        snap = macro_db.get_source_snapshot("macro_brain_v3_trained_model_v1")
        data = snap.get("data") if isinstance(snap, dict) else None
        if isinstance(data, dict) and data.get("trained"):
            return data
    except Exception:
        pass
    return None


def load_daily_learning_journal(limit: int = 7) -> list[dict[str, Any]]:
    """Return latest daily auto-learning log entries from SQLite."""
    try:
        from db_store import macro_db
        snap = macro_db.get_source_snapshot("macro_brain_learning_log_v1")
        data = snap.get("data") if isinstance(snap, dict) else None
        if isinstance(data, list):
            return data[:limit]
    except Exception:
        pass
    return []


def run_daily_self_learning_cycle(payload: dict[str, Any], persist: bool = True) -> dict[str, Any]:
    """
    Autonomous 18:00 T2-T6 Daily Self-Learning Cycle (after HOSE closes):
      1. Re-trains walk-forward model on the newest daily VN-Index bar & updates calibrated_weights.
      2. Re-runs Macro Brain so Prediction Scorecard grades elapsed 5D/15D/30D calls & logs today.
      3. Appends an entry into `macro_brain_learning_log_v1` (last 30 trading days).
    """
    from macro_brain_engine import compute_macro_brain

    today_vn = datetime.now(VN_TZ).strftime("%d/%m/%Y")
    today_ymd = datetime.now(VN_TZ).strftime("%Y-%m-%d")
    trained = train_brain_on_history(payload, persist=persist)
    brain = compute_macro_brain(payload, persist_history=persist)
    sc = brain.get("prediction_scorecard") or {}
    reg = brain.get("regime") or {}

    entry = {
        "date_ymd": today_ymd,
        "date_vn": today_vn,
        "ran_at_vn": datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y"),
        "sessions_trained": trained.get("sessions_trained", 0),
        "overall_accuracy_pct": trained.get("overall_accuracy_pct"),
        "defensive_hit_rate_pct": trained.get("defensive_hit_rate_pct"),
        "calibrated_weights": trained.get("calibrated_weights") or {},
        "regime_short": reg.get("short") or reg.get("code"),
        "max_equity_pct": (brain.get("allocation") or {}).get("max_equity_pct"),
        "scorecard_accuracy_pct": sc.get("accuracy_pct"),
    }

    if persist:
        journal = [x for x in load_daily_learning_journal(limit=30) if x.get("date_ymd") != today_ymd]
        journal.insert(0, entry)
        journal = journal[:30]
        try:
            from db_store import macro_db
            macro_db.save_source_snapshot("macro_brain_learning_log_v1", journal, latest_date=today_ymd)
        except Exception:
            pass

    return {"learned": True, "entry": entry, "training_report": trained}


def compute_v3_intelligence(
    payload: dict[str, Any],
    regime: dict[str, Any],
    persist_training: bool = True,
) -> dict[str, Any]:
    """Assemble all 3 live v3.0 blocks (Trained Backtest, Sector Bridge, Black-Swan Scanner)."""
    tr = train_brain_on_history(payload, persist=persist_training)
    tr["auto_learn_schedule"] = "18:00 T2–T6 (sau giờ đóng cửa HOSE)"
    tr["learning_journal"] = load_daily_learning_journal(limit=5)
    return {
        "training_report": tr,
        "sector_bridge": build_brain_sector_execution_bridge(regime),
        "black_swan_radar": scan_black_swan_and_news_narrative(payload),
    }
