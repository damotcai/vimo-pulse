"""
VĨ MÔ PULSE — Short-Term Trading Pro Engine (Multi-Method Confluence)
Combines 5 independent technical methods on daily OHLCV bars to find high-probability
confluence setups, quantitative Entry / Stop-Loss / TP1 / TP2 / R:R trade plans,
and scans the liquid Vietnam stock universe for top short-term setups:
  1. EMA Trend & Pullback (EMA 9 / 20 / 50)
  2. MACD (12, 26, 9) Momentum & Histogram
  3. RSI (14) & Bollinger Bands (20, 2σ) + Squeeze
  4. Volume Surge & Price Action (20D Breakout / Pinbar / VSA)
  5. Support / Resistance & ATR(14) Risk-Reward Plan
"""

from __future__ import annotations

import concurrent.futures
import math
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from bctc_macro_engine import load_company_bundle
from security_utils import build_pooled_session, get_logger, validate_ticker

logger = get_logger("trading_pro_engine")
_HTTP = build_pooled_session(pool_connections=8, pool_maxsize=8)
VN_TZ = timezone(timedelta(hours=7))

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
}


def fetch_ohlcv_bars(symbol: str, days: int = 260) -> list[dict[str, Any]]:
    """Fetch daily OHLCV bars from VNDirect dchart-api with local BCTC bundle fallback."""
    sym = validate_ticker(symbol)
    to_ts = int(time.time())
    from_ts = to_ts - max(120, days) * 86400
    url = (
        f"https://dchart-api.vndirect.com.vn/dchart/history"
        f"?resolution=D&symbol={sym}&from={from_ts}&to={to_ts}"
    )
    try:
        r = _HTTP.get(url, headers=_HEADERS, timeout=8)
        if r.status_code == 200:
            j = r.json()
            ts_l = j.get("t") or []
            o_l = j.get("o") or []
            h_l = j.get("h") or []
            l_l = j.get("l") or []
            c_l = j.get("c") or []
            v_l = j.get("v") or []
            bars: list[dict[str, Any]] = []
            for ts, o, h, lo, cl, vol in zip(ts_l, o_l, h_l, l_l, c_l, v_l):
                if cl is None or o is None:
                    continue
                dt = datetime.fromtimestamp(int(ts), tz=VN_TZ).strftime("%Y-%m-%d")
                bars.append({
                    "date": dt,
                    "open": float(o),
                    "high": float(h if h is not None else max(o, cl)),
                    "low": float(lo if lo is not None else min(o, cl)),
                    "close": float(cl),
                    "volume": float(vol or 0.0),
                })
            if len(bars) >= 35:
                return bars
    except Exception as exc:
        logger.debug("VNDirect OHLCV fetch failed for %s: %s", sym, type(exc).__name__)

    # Fallback: local BCTC cached prices
    try:
        bundle = load_company_bundle(sym)
        raw = (bundle or {}).get("prices") or []
        if len(raw) >= 35:
            out: list[dict[str, Any]] = []
            for p in raw[-days:]:
                cl = p.get("close")
                if cl is None:
                    continue
                o = p.get("open") if p.get("open") is not None else cl
                out.append({
                    "date": str(p.get("date") or "")[:10],
                    "open": float(o),
                    "high": float(p.get("high") if p.get("high") is not None else max(o, cl)),
                    "low": float(p.get("low") if p.get("low") is not None else min(o, cl)),
                    "close": float(cl),
                    "volume": float(p.get("volume") or 0.0),
                })
            return out
    except Exception:
        pass
    return []

TRADING_UNIVERSE = [
    "SAB", "CTG", "MBB", "TPB", "VCB", "VNM", "FPT",
    "HPG", "GAS", "DPM", "KDH", "SSI", "VIC", "VJC",
]

_SCAN_LOCK = threading.Lock()
_SCAN_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}
_SCAN_TTL_SEC = 180.0


def _ema(values: list[float], period: int) -> list[float | None]:
    n = len(values)
    out: list[float | None] = [None] * n
    if n < period or period <= 0:
        return out
    k = 2.0 / (period + 1.0)
    seed = sum(values[:period]) / period
    out[period - 1] = round(seed, 3)
    prev = seed
    for i in range(period, n):
        cur = values[i] * k + prev * (1.0 - k)
        out[i] = round(cur, 3)
        prev = cur
    return out


def _sma(values: list[float], period: int) -> list[float | None]:
    n = len(values)
    out: list[float | None] = [None] * n
    if n < period or period <= 0:
        return out
    acc = sum(values[:period])
    out[period - 1] = round(acc / period, 3)
    for i in range(period, n):
        acc += values[i] - values[i - period]
        out[i] = round(acc / period, 3)
    return out


def _rsi(closes: list[float], period: int = 14) -> list[float | None]:
    n = len(closes)
    out: list[float | None] = [None] * n
    if n <= period:
        return out
    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, period + 1):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    avg_g = sum(gains) / period
    avg_l = sum(losses) / period
    out[period] = 100.0 if avg_l == 0 else round(100.0 - (100.0 / (1.0 + avg_g / avg_l)), 2)
    for i in range(period + 1, n):
        d = closes[i] - closes[i - 1]
        g = max(d, 0.0)
        l = max(-d, 0.0)
        avg_g = (avg_g * (period - 1) + g) / period
        avg_l = (avg_l * (period - 1) + l) / period
        out[i] = 100.0 if avg_l == 0 else round(100.0 - (100.0 / (1.0 + avg_g / avg_l)), 2)
    return out


def _bollinger(closes: list[float], period: int = 20, mult: float = 2.0) -> tuple[list[float | None], list[float | None], list[float | None]]:
    n = len(closes)
    mid = _sma(closes, period)
    upper: list[float | None] = [None] * n
    lower: list[float | None] = [None] * n
    for i in range(period - 1, n):
        m = mid[i]
        if m is None:
            continue
        win = closes[i - period + 1 : i + 1]
        var = sum((x - m) ** 2 for x in win) / period
        sd = math.sqrt(var)
        upper[i] = round(m + mult * sd, 3)
        lower[i] = round(m - mult * sd, 3)
    return upper, mid, lower


def _macd(closes: list[float]) -> tuple[list[float | None], list[float | None], list[float | None]]:
    e12 = _ema(closes, 12)
    e26 = _ema(closes, 26)
    n = len(closes)
    macd_line: list[float | None] = [None] * n
    valid_vals: list[float] = []
    valid_idx: list[int] = []
    for i in range(n):
        if e12[i] is not None and e26[i] is not None:
            v = round(e12[i] - e26[i], 3)
            macd_line[i] = v
            valid_vals.append(v)
            valid_idx.append(i)
    sig_raw = _ema(valid_vals, 9)
    signal: list[float | None] = [None] * n
    hist: list[float | None] = [None] * n
    for idx_pos, orig_i in enumerate(valid_idx):
        s = sig_raw[idx_pos]
        if s is not None and macd_line[orig_i] is not None:
            signal[orig_i] = round(s, 3)
            hist[orig_i] = round(macd_line[orig_i] - s, 3)
    return macd_line, signal, hist


def _atr(bars: list[dict[str, Any]], period: int = 14) -> float:
    if len(bars) < period + 1:
        last_c = float(bars[-1]["close"]) if bars else 10.0
        return round(last_c * 0.025, 3)
    trs: list[float] = []
    for i in range(1, len(bars)):
        h = float(bars[i]["high"])
        l = float(bars[i]["low"])
        pc = float(bars[i - 1]["close"])
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    recent = trs[-period:]
    return round(sum(recent) / len(recent), 3)


def analyze_trading_bars(
    ticker: str,
    bars: list[dict[str, Any]],
    macro_score: float | None = None,
) -> dict[str, Any]:
    """Pure quantitative multi-method short-term trading analysis on OHLCV bars."""
    if not bars or len(bars) < 35:
        return {"available": False, "ticker": ticker, "error": f"Không đủ dữ liệu nến (cần >= 35 phiên) cho {ticker}."}

    closes = [float(b["close"]) for b in bars]
    highs = [float(b["high"]) for b in bars]
    lows = [float(b["low"]) for b in bars]
    opens = [float(b["open"]) for b in bars]
    vols = [float(b.get("volume") or 0.0) for b in bars]

    ema9 = _ema(closes, 9)
    ema20 = _ema(closes, 20)
    ema50 = _ema(closes, 50)
    rsi14 = _rsi(closes, 14)
    bb_up, bb_mid, bb_lo = _bollinger(closes, 20, 2.0)
    macd_l, macd_s, macd_h = _macd(closes)
    vol_ma20 = _sma(vols, 20)
    atr14 = _atr(bars, 14)

    c = closes[-1]
    pc = closes[-2]
    chg_1d = round(((c / pc) - 1.0) * 100.0, 2) if pc > 0 else 0.0
    chg_5d = round(((c / closes[-6]) - 1.0) * 100.0, 2) if len(closes) >= 6 and closes[-6] > 0 else 0.0
    e9 = ema9[-1]
    e20 = ema20[-1]
    e50 = ema50[-1]
    r_now = rsi14[-1]
    b_up = bb_up[-1]
    b_lo = bb_lo[-1]
    m_now = macd_l[-1]
    ms_now = macd_s[-1]
    mh_now = macd_h[-1]
    mh_prev = macd_h[-2] if len(macd_h) >= 2 else None
    v_now = vols[-1]
    v_avg = vol_ma20[-1] or (sum(vols[-20:]) / max(1, len(vols[-20:])))
    vol_ratio = round(v_now / v_avg, 2) if v_avg and v_avg > 0 else 1.0

    # Swing support/resistance over last 20 sessions (excluding today for breakout check)
    prev20_high = max(highs[-21:-1]) if len(highs) >= 21 else max(highs[:-1])
    support_20 = min(lows[-20:])
    resist_20 = max(highs[-20:])

    methods: list[dict[str, Any]] = []
    bull_count = 0
    bear_count = 0
    total_pts = 0.0
    tags: list[str] = []

    # 1. EMA Trend & Pullback (9/20/50)
    if e9 and e20 and e50 and c > e20 and e9 > e20 and e20 >= e50:
        sig, tone, pts = "BUY", "emerald", 20.0
        bull_count += 1
        reason = f"Cấu trúc tăng ngắn hạn chuẩn (Giá {c:.2f} > EMA20 {e20:.2f} > EMA50 {e50:.2f})."
        if abs(c - e20) / e20 <= 0.02:
            tags.append("PULLBACK_EMA20")
            reason += " Đang test sát EMA20 — điểm kéo ngược đẹp."
    elif e20 and e50 and c < e20 and e20 < e50:
        sig, tone, pts = "SELL", "rose", 4.0
        bear_count += 1
        reason = f"Xu hướng ngắn hạn yếu (Giá {c:.2f} dưới cả EMA20 {e20:.2f} và EMA50 {e50:.2f})."
    else:
        sig, tone, pts = "NEUTRAL", "amber", 11.0
        reason = f"Đang đi ngang/chuyển pha quanh EMA20 ({e20 or 0:.2f}) & EMA50 ({e50 or 0:.2f})."
    total_pts += pts
    methods.append({"id": "ema", "name": "EMA Trend (9/20/50)", "signal": sig, "tone": tone, "reason": reason})

    # 2. MACD (12, 26, 9) Momentum
    if m_now is not None and ms_now is not None and mh_now is not None:
        if m_now > ms_now and (mh_prev is None or mh_now >= mh_prev):
            sig, tone, pts = "BUY", "emerald", 20.0
            bull_count += 1
            reason = f"MACD ({m_now:.2f}) nằm trên Signal ({ms_now:.2f}), Histogram mở rộng dương (+{mh_now:.2f})."
        elif m_now < ms_now and (mh_prev is None or mh_now <= mh_prev):
            sig, tone, pts = "SELL", "rose", 4.0
            bear_count += 1
            reason = f"MACD ({m_now:.2f}) cắt xuống dưới Signal ({ms_now:.2f}), động lượng giảm."
        else:
            sig, tone, pts = "NEUTRAL", "amber", 11.0
            reason = f"MACD đang hội tụ/chờ xác nhận cắt ({m_now:.2f} vs Signal {ms_now:.2f})."
    else:
        sig, tone, pts, reason = "NEUTRAL", "amber", 10.0, "Đang tích lũy dữ liệu MACD."
    total_pts += pts
    methods.append({"id": "macd", "name": "MACD Momentum (12,26,9)", "signal": sig, "tone": tone, "reason": reason})

    # 3. RSI (14) & Bollinger Bands (20, 2σ)
    bb_width_pct = round(((b_up - b_lo) / bb_mid[-1]) * 100.0, 2) if (b_up and b_lo and bb_mid[-1]) else None
    if bb_width_pct is not None and bb_width_pct <= 7.5:
        tags.append("BB_SQUEEZE")
    if r_now is not None:
        if 48.0 <= r_now <= 68.0 and (b_up is None or c <= b_up * 1.01):
            sig, tone, pts = "BUY", "emerald", 20.0
            bull_count += 1
            reason = f"RSI(14)={r_now:.1f} nằm trong vùng động lượng khỏe (48–68), chưa quá mua."
        elif r_now < 35.0 and (b_lo is None or c <= b_lo * 1.03) and chg_1d > -2.5:
            sig, tone, pts = "BUY", "emerald", 17.0
            bull_count += 1
            tags.append("OVERSOLD_RSI")
            reason = f"RSI(14)={r_now:.1f} quá bán sát dải dưới BB ({b_lo or 0:.2f}) và đã chững đà rơi — tiềm năng hồi kỹ thuật T+."
        elif r_now < 35.0 and chg_1d <= -2.5:
            sig, tone, pts = "SELL", "rose", 4.0
            bear_count += 1
            reason = f"RSI(14)={r_now:.1f} quá bán nhưng đang giảm mạnh ({chg_1d:.2f}%) — tránh bắt dao rơi!"
        elif r_now > 72.0:
            sig, tone, pts = "SELL", "rose", 6.0
            bear_count += 1
            reason = f"RSI(14)={r_now:.1f} quá mua (>72) — rủi ro chỉnh ngắn hạn, không mua đuổi."
        elif r_now < 45.0:
            sig, tone, pts = "SELL", "rose", 6.0
            bear_count += 1
            reason = f"RSI(14)={r_now:.1f} suy yếu dưới 45, bên bán đang kiểm soát."
        else:
            sig, tone, pts = "NEUTRAL", "amber", 12.0
            reason = f"RSI(14)={r_now:.1f} trung tính (45–48)."
    else:
        sig, tone, pts, reason = "NEUTRAL", "amber", 10.0, "Chưa đủ dữ liệu RSI."
    total_pts += pts
    methods.append({"id": "rsi_bb", "name": "RSI(14) & Bollinger Bands", "signal": sig, "tone": tone, "reason": reason})

    # 4. Volume Surge & Price Action (Breakout / Pinbar)
    body = abs(c - opens[-1])
    lower_wick = min(c, opens[-1]) - lows[-1]
    is_breakout = c > prev20_high and vol_ratio >= 1.25
    is_pinbar = lower_wick >= max(body * 1.6, atr14 * 0.4) and c >= opens[-1] * 0.995
    if is_breakout:
        sig, tone, pts = "BUY", "emerald", 20.0
        bull_count += 1
        tags.append("BREAKOUT_20D")
        reason = f"Breakout vượt đỉnh 20 phiên ({prev20_high:.2f}) kèm Volume bùng nổ {vol_ratio:.2f}x MA20!"
    elif vol_ratio >= 1.4 and chg_1d > 0.5:
        sig, tone, pts = "BUY", "emerald", 18.0
        bull_count += 1
        tags.append("VOL_SURGE")
        reason = f"Dòng tiền lớn nhập cuộc: tăng +{chg_1d:.2f}% với Volume {vol_ratio:.2f}x bình quân 20 phiên."
    elif is_pinbar:
        sig, tone, pts = "BUY", "emerald", 16.0
        bull_count += 1
        reason = f"Nến rút chân hấp thụ cung (Pinbar/Hammer) quanh hỗ trợ, Vol {vol_ratio:.2f}x MA20."
    elif vol_ratio >= 1.4 and chg_1d < -1.0:
        sig, tone, pts = "SELL", "rose", 3.0
        bear_count += 1
        reason = f"Áp lực phân phối/xả mạnh: giảm {chg_1d:.2f}% kèm Volume lớn {vol_ratio:.2f}x MA20."
    else:
        sig, tone, pts = "NEUTRAL", "amber", 11.0
        reason = f"Thanh khoản bình thường ({vol_ratio:.2f}x MA20), chưa có nến bứt phá rõ."
    total_pts += pts
    methods.append({"id": "vol_pa", "name": "Volume & Price Action", "signal": sig, "tone": tone, "reason": reason})

    # 5. Structure / Support-Resistance & Risk:Reward
    entry = round(c, 2)
    stop_loss = round(max(support_20 * 0.985, c - 1.5 * atr14), 2)
    if stop_loss >= entry:
        stop_loss = round(entry * 0.95, 2)
    risk = max(entry - stop_loss, entry * 0.02)
    tp1 = round(max(resist_20, entry + 1.8 * risk), 2)
    tp2 = round(entry + 2.8 * risk, 2)
    sl_pct = round(((stop_loss / entry) - 1.0) * 100.0, 2)
    tp1_pct = round(((tp1 / entry) - 1.0) * 100.0, 2)
    tp2_pct = round(((tp2 / entry) - 1.0) * 100.0, 2)
    rr_ratio = round((tp1 - entry) / risk, 2) if risk > 0 else 1.0

    dist_to_sup = round(((c / support_20) - 1.0) * 100.0, 2) if support_20 > 0 else 5.0
    in_breakdown = (e20 is not None and c < e20 and chg_1d <= -2.0)
    if rr_ratio >= 1.8 and dist_to_sup <= 8.0 and not in_breakdown:
        sig, tone, pts = "BUY", "emerald", 20.0
        bull_count += 1
        reason = f"Tỷ lệ R:R hấp dẫn ({rr_ratio:.1f}:1), cách hỗ trợ 20p ({support_20:.2f}) chỉ +{dist_to_sup:.1f}%."
    elif in_breakdown or rr_ratio < 1.2 or dist_to_sup > 14.0:
        sig, tone, pts = "SELL", "rose", 5.0
        bear_count += 1
        reason = f"Giá đang phá đáy/đè giá dưới EMA20 hoặc R:R kém ({rr_ratio:.1f}:1) — không bắt đáy sớm."
    else:
        sig, tone, pts = "NEUTRAL", "amber", 12.0
        reason = f"Hỗ trợ {support_20:.2f} · Kháng cự {resist_20:.2f} · R:R={rr_ratio:.1f}:1 (ATR14={atr14:.2f})."
    total_pts += pts
    methods.append({"id": "rr_sr", "name": "Hỗ trợ/Kháng cự & ATR R:R", "signal": sig, "tone": tone, "reason": reason})

    score = round(min(100.0, max(0.0, total_pts)), 1)

    if bull_count >= 4 and score >= 75:
        action, action_tone = "MUA MẠNH (HỘI TỤ CAO)", "emerald"
    elif bull_count >= 3 and score >= 62:
        action, action_tone = "CANH MUA T+ (ĐỒNG THUẬN)", "emerald"
    elif bear_count >= 3 or score < 40:
        action, action_tone = "TRÁNH / HẠ TỶ TRỌNG", "rose"
    else:
        action, action_tone = "THEO DÕI (CHỜ ĐIỂM CHUNG)", "amber"

    macro_guard = None
    if macro_score is not None and macro_score < 45:
        macro_guard = (
            f"La bàn Vĩ mô đang ở mức thấp ({macro_score:.0f}/100): chỉ đánh T+ thăm dò tỷ trọng nhỏ, "
            "tuyệt đối không dùng margin và cắt lỗ kỷ luật nếu gãy Stop-Loss."
        )

    # Return last 120 bars with indicator series for Candlestick multi-pane chart
    win = min(120, len(bars))
    chart_bars = []
    start_i = len(bars) - win
    for i in range(start_i, len(bars)):
        b = bars[i]
        chart_bars.append({
            "date": b["date"],
            "open": round(float(b["open"]), 2),
            "high": round(float(b["high"]), 2),
            "low": round(float(b["low"]), 2),
            "close": round(float(b["close"]), 2),
            "volume": round(float(b.get("volume") or 0.0)),
            "ema9": ema9[i],
            "ema20": ema20[i],
            "ema50": ema50[i],
            "bb_up": bb_up[i],
            "bb_lo": bb_lo[i],
            "rsi14": rsi14[i],
            "macd": macd_l[i],
            "macd_sig": macd_s[i],
            "macd_hist": macd_h[i],
            "vol_ma20": round(vol_ma20[i]) if vol_ma20[i] is not None else None,
        })

    return {
        "available": True,
        "ticker": ticker,
        "updated_at_vn": datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y"),
        "price": {
            "close": round(c, 2),
            "chg_1d_pct": chg_1d,
            "chg_5d_pct": chg_5d,
            "vol_ratio": vol_ratio,
            "rsi14": r_now,
            "atr14": atr14,
            "bb_width_pct": bb_width_pct,
        },
        "confluence": {
            "score": score,
            "bull_count": bull_count,
            "bear_count": bear_count,
            "total_methods": 5,
            "action": action,
            "tone": action_tone,
            "tags": tags,
            "macro_guard": macro_guard,
        },
        "trade_plan": {
            "entry": entry,
            "stop_loss": stop_loss,
            "sl_pct": sl_pct,
            "tp1": tp1,
            "tp1_pct": tp1_pct,
            "tp2": tp2,
            "tp2_pct": tp2_pct,
            "rr_ratio": rr_ratio,
            "support_20": round(support_20, 2),
            "resist_20": round(resist_20, 2),
        },
        "methods": methods,
        "chart": chart_bars,
    }


def analyze_trading_ticker(ticker: str, macro_score: float | None = None) -> dict[str, Any]:
    """Fetch live OHLCV bars and run 5-method short-term confluence analysis for any VN ticker."""
    tk = validate_ticker(ticker)
    bars = fetch_ohlcv_bars(tk, days=260)
    return analyze_trading_bars(tk, bars, macro_score=macro_score)


def scan_trading_universe(
    macro_score: float | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Scan the liquid Vietnam stock universe in parallel and rank by multi-method confluence."""
    now = time.time()
    with _SCAN_LOCK:
        if not force and _SCAN_CACHE["data"] and (now - _SCAN_CACHE["ts"]) < _SCAN_TTL_SEC:
            return _SCAN_CACHE["data"]

    items: list[dict[str, Any]] = []

    def _one(tk: str) -> dict[str, Any] | None:
        try:
            res = analyze_trading_ticker(tk, macro_score=macro_score)
            if not res.get("available"):
                return None
            return {
                "ticker": tk,
                "close": res["price"]["close"],
                "chg_1d_pct": res["price"]["chg_1d_pct"],
                "chg_5d_pct": res["price"]["chg_5d_pct"],
                "vol_ratio": res["price"]["vol_ratio"],
                "rsi14": res["price"]["rsi14"],
                "score": res["confluence"]["score"],
                "bull_count": res["confluence"]["bull_count"],
                "total_methods": res["confluence"]["total_methods"],
                "action": res["confluence"]["action"],
                "tone": res["confluence"]["tone"],
                "tags": res["confluence"]["tags"],
                "entry": res["trade_plan"]["entry"],
                "stop_loss": res["trade_plan"]["stop_loss"],
                "sl_pct": res["trade_plan"]["sl_pct"],
                "tp1": res["trade_plan"]["tp1"],
                "tp1_pct": res["trade_plan"]["tp1_pct"],
                "rr_ratio": res["trade_plan"]["rr_ratio"],
                "methods_summary": [
                    {"name": m["name"], "signal": m["signal"], "tone": m["tone"]}
                    for m in res["methods"]
                ],
            }
        except Exception as exc:
            logger.debug("scan_trading_universe skipped %s: %s", tk, type(exc).__name__)
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(_one, tk) for tk in TRADING_UNIVERSE]
        for f in concurrent.futures.as_completed(futs):
            row = f.result()
            if row:
                items.append(row)

    items.sort(key=lambda x: (-x["bull_count"], -x["score"], -x["vol_ratio"]))
    out = {
        "available": bool(items),
        "updated_at_vn": datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y"),
        "macro_score": macro_score,
        "count": len(items),
        "strong_count": sum(1 for x in items if x["bull_count"] >= 3),
        "items": items,
    }
    with _SCAN_LOCK:
        _SCAN_CACHE["ts"] = now
        _SCAN_CACHE["data"] = out
    return out
