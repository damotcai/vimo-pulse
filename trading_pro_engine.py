"""
VĨ MÔ PULSE — Short-Term Trading Pro Engine (v20 — EMA 34/89/100/200 & Extreme Danger Radar)
Combines 5 independent technical methods on daily OHLCV bars (up to 420 sessions for true EMA 200):
  1. Institutional EMA Wave Stack (EMA 34 / 89 / 100 / 200 — Sonic R & Bull/Bear regime)
  2. MACD (12, 26, 9) Momentum & Histogram
  3. RSI (14) & Bollinger Bands (20, 2σ) + Squeeze
  4. Volume Surge, Distribution Day Counter (15D) & Candlestick Patterns (Pinbar / Engulfing / Bull-Trap)
  5. Support / Resistance & ATR(14) Risk-Reward Plan
Plus a dedicated 6-flag Extreme Danger / Crash Radar to warn immediately when conditions turn critically bearish.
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
import fraud_shield_engine

logger = get_logger("trading_pro_engine")
_HTTP = build_pooled_session(pool_connections=8, pool_maxsize=8)
VN_TZ = timezone(timedelta(hours=7))

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
}

# 20 high-liquidity Vietnam stocks across Banking, Real Estate, Steel, Retail, Tech, Energy, Consumer
TRADING_UNIVERSE = [
    "SAB", "CTG", "MBB", "TPB", "VCB", "VNM", "FPT",
    "HPG", "GAS", "DPM", "KDH", "SSI", "VIC", "VJC",
    "TCB", "ACB", "MWG", "STB", "VPB", "VHM",
]

_SCAN_LOCK = threading.Lock()
_SCAN_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}
_SCAN_TTL_SEC = 180.0


def fetch_ohlcv_bars(symbol: str, days: int = 460) -> list[dict[str, Any]]:
    """Fetch daily OHLCV bars (up to ~300+ trading sessions for accurate EMA 200) from VNDirect -> DNSE -> BCTC fallback."""
    sym = validate_ticker(symbol)
    to_ts = int(time.time())
    from_ts = to_ts - max(180, days) * 86400
    providers = [
        (
            "VNDirect",
            f"https://dchart-api.vndirect.com.vn/dchart/history"
            f"?resolution=D&symbol={sym}&from={from_ts}&to={to_ts}",
        ),
        (
            "DNSE",
            f"https://services.entrade.com.vn/chart-api/v2/ohlcs/stock"
            f"?from={from_ts}&to={to_ts}&symbol={sym}&resolution=1D",
        ),
    ]
    for pname, url in providers:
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
            logger.debug("%s OHLCV fetch failed for %s: %s", pname, sym, type(exc).__name__)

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


def _detect_candle_pattern(bars: list[dict[str, Any]], atr14: float) -> dict[str, Any]:
    """Detect key short-term reversal / trap candlestick patterns on the latest bar."""
    cur = bars[-1]
    prev = bars[-2]
    o, h, l, c = float(cur["open"]), float(cur["high"]), float(cur["low"]), float(cur["close"])
    po, pc = float(prev["open"]), float(prev["close"])
    body = abs(c - o)
    upper_wick = h - max(o, c)
    lower_wick = min(o, c) - l
    rng = max(h - l, 1e-6)

    if c < o and pc > po and o >= pc * 0.998 and c <= po * 1.002 and body > abs(pc - po) * 0.9:
        return {"code": "BEAR_ENGULFING", "label": "Bearish Engulfing (Nhấn chìm giảm)", "tone": "rose", "is_bear": True}
    if upper_wick >= max(body * 1.8, atr14 * 0.45) and upper_wick / rng >= 0.55 and c <= o * 1.005:
        return {"code": "SHOOTING_STAR", "label": "Shooting Star / Rút đầu (Bẫy Bull-Trap)", "tone": "rose", "is_bear": True}
    if c > o and pc < po and c >= po * 0.998 and o <= pc * 1.002 and body > abs(pc - po) * 0.9:
        return {"code": "BULL_ENGULFING", "label": "Bullish Engulfing (Nhấn chìm tăng)", "tone": "emerald", "is_bear": False}
    if lower_wick >= max(body * 1.7, atr14 * 0.4) and lower_wick / rng >= 0.52 and c >= o * 0.995:
        return {"code": "HAMMER", "label": "Hammer / Rút chân hấp thụ cung", "tone": "emerald", "is_bear": False}
    return {"code": "NONE", "label": "Nến trung tính", "tone": "amber", "is_bear": False}


def _count_distribution_days(bars: list[dict[str, Any]], window: int = 15) -> int:
    """Count O'Neil-style distribution days (close down > 1.0% on higher volume than prior session)."""
    if len(bars) < 3:
        return 0
    sub = bars[-(window + 1):]
    cnt = 0
    for i in range(1, len(sub)):
        pc = float(sub[i - 1]["close"])
        cc = float(sub[i]["close"])
        pv = float(sub[i - 1].get("volume") or 0.0)
        cv = float(sub[i].get("volume") or 0.0)
        if pc > 0 and ((cc / pc) - 1.0) <= -0.01 and cv > pv and cv > 0:
            cnt += 1
    return cnt


def analyze_trading_bars(
    ticker: str,
    bars: list[dict[str, Any]],
    macro_score: float | None = None,
    brain_max_equity: float | None = None,
) -> dict[str, Any]:
    """Pure quantitative multi-method short-term trading analysis with EMA 34/89/100/200 & Extreme Danger Radar."""
    if not bars or len(bars) < 40:
        return {"available": False, "ticker": ticker, "error": f"Không đủ dữ liệu nến (cần >= 40 phiên) cho {ticker}."}

    closes = [float(b["close"]) for b in bars]
    highs = [float(b["high"]) for b in bars]
    lows = [float(b["low"]) for b in bars]
    vols = [float(b.get("volume") or 0.0) for b in bars]

    ema34 = _ema(closes, 34)
    ema89 = _ema(closes, 89)
    ema200 = _ema(closes, 200)
    rsi14 = _rsi(closes, 14)
    bb_up, bb_mid, bb_lo = _bollinger(closes, 20, 2.0)
    macd_l, macd_s, macd_h = _macd(closes)
    vol_ma20 = _sma(vols, 20)
    atr14 = _atr(bars, 14)

    c = closes[-1]
    pc = closes[-2]
    chg_1d = round(((c / pc) - 1.0) * 100.0, 2) if pc > 0 else 0.0
    chg_5d = round(((c / closes[-6]) - 1.0) * 100.0, 2) if len(closes) >= 6 and closes[-6] > 0 else 0.0

    e34 = ema34[-1]
    e89 = ema89[-1]
    e200 = ema200[-1]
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

    prev20_high = max(highs[-21:-1]) if len(highs) >= 21 else max(highs[:-1])
    prev20_low = min(lows[-21:-1]) if len(lows) >= 21 else min(lows[:-1])
    support_20 = min(lows[-20:])
    resist_20 = max(highs[-20:])

    candle_pat = _detect_candle_pattern(bars, atr14)
    dist_days_15 = _count_distribution_days(bars, 15)

    def _dist_pct(ref: float | None) -> float | None:
        if ref is None or ref <= 0:
            return None
        return round(((c / ref) - 1.0) * 100.0, 2)

    ema_snapshot = {
        "ema34": round(e34, 2) if e34 is not None else None,
        "ema89": round(e89, 2) if e89 is not None else None,
        "ema200": round(e200, 2) if e200 is not None else None,
        "dist34_pct": _dist_pct(e34),
        "dist89_pct": _dist_pct(e89),
        "dist200_pct": _dist_pct(e200),
    }

    # Determine 3-Line EMA 34 / 89 / 200 wave stack
    perfect_bull = bool(e34 and e89 and e200 and c > e34 > e89 and e89 >= e200 * 0.995)
    bull_wave = bool(e34 and (e89 is None or (c > e34 and e34 > e89)))
    full_bear = bool(
        e34 and c < e34
        and (e89 is None or (c < e89 and e34 < e89))
        and (e200 is None or c < e200)
    )
    if perfect_bull:
        ema_stack_label = "PERFECT BULL (Giá > 34 > 89 > 200)"
    elif bull_wave:
        ema_stack_label = "SÓNG TĂNG (Giá > EMA34 > EMA89)"
    elif full_bear:
        ema_stack_label = "FULL BEAR (Dưới cả EMA 34/89/200)"
    else:
        ema_stack_label = "CHUYỂN PHA / GIẰNG CO EMA 34–89"
    ema_snapshot["stack_label"] = ema_stack_label

    methods: list[dict[str, Any]] = []
    bull_count = 0
    bear_count = 0
    total_pts = 0.0
    tags: list[str] = []

    # 1. Institutional EMA Wave Stack (34 / 89 / 100 / 200)
    if perfect_bull or (e34 and e89 and c > e34 and e34 > e89):
        sig, tone, pts = "BUY", "emerald", 20.0
        bull_count += 1
        tags.append("EMA34_89_BULL")
        reason = f"{ema_stack_label} — EMA34={e34:.2f}, EMA89={e89:.2f}" + (f", EMA200={e200:.2f}." if e200 else ".")
        if e34 and abs(c - e34) / e34 <= 0.025:
            tags.append("PULLBACK_EMA34")
            reason += " Đang test sát EMA34 — vùng kéo ngược đẹp."
        elif e89 and abs(c - e89) / e89 <= 0.025:
            tags.append("PULLBACK_EMA89")
            reason += " Đang tựa sát EMA89 — phòng tuyến trung hạn."
    elif full_bear or (e34 and c < e34 and (e89 is None or e34 < e89)):
        sig, tone, pts = "SELL", "rose", 3.0
        bear_count += 1
        reason = f"{ema_stack_label} — Giá ({c:.2f}) nằm dưới EMA34 ({e34:.2f})" + (f" & EMA89 ({e89:.2f})." if e89 else ".")
    else:
        sig, tone, pts = "NEUTRAL", "amber", 11.0
        reason = f"Đang giằng co giữa EMA34 ({e34 or 0:.2f}) và EMA89 ({e89 or 0:.2f}) — chờ xác nhận hướng."
    total_pts += pts
    methods.append({"id": "ema", "name": "EMA Sóng (34/89/200)", "signal": sig, "tone": tone, "reason": reason})

    # 2. MACD (12, 26, 9) Momentum
    if m_now is not None and ms_now is not None and mh_now is not None:
        if m_now > ms_now and (mh_prev is None or mh_now >= mh_prev):
            sig, tone, pts = "BUY", "emerald", 20.0
            bull_count += 1
            reason = f"MACD ({m_now:.2f}) trên Signal ({ms_now:.2f}), Histogram mở rộng dương (+{mh_now:.2f})."
        elif m_now < ms_now and (mh_prev is None or mh_now <= mh_prev):
            sig, tone, pts = "SELL", "rose", 4.0
            bear_count += 1
            reason = f"MACD ({m_now:.2f}) cắt xuống Signal ({ms_now:.2f}), động lượng suy yếu."
        else:
            sig, tone, pts = "NEUTRAL", "amber", 11.0
            reason = f"MACD đang hội tụ/chờ xác nhận ({m_now:.2f} vs Signal {ms_now:.2f})."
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
            reason = f"RSI(14)={r_now:.1f} trong vùng động lượng khỏe (48–68), chưa quá mua."
        elif r_now < 35.0 and (b_lo is None or c <= b_lo * 1.03) and chg_1d > -2.5:
            sig, tone, pts = "BUY", "emerald", 17.0
            bull_count += 1
            tags.append("OVERSOLD_RSI")
            reason = f"RSI(14)={r_now:.1f} quá bán sát dải dưới BB ({b_lo or 0:.2f}) và đã chững đà rơi — tiềm năng hồi T+."
        elif r_now < 35.0 and chg_1d <= -2.5:
            sig, tone, pts = "SELL", "rose", 3.0
            bear_count += 1
            reason = f"RSI(14)={r_now:.1f} quá bán nhưng đang rơi mạnh ({chg_1d:.2f}%) — CẤM bắt dao rơi!"
        elif r_now > 72.0:
            sig, tone, pts = "SELL", "rose", 6.0
            bear_count += 1
            reason = f"RSI(14)={r_now:.1f} quá mua (>72) — rủi ro chỉnh ngắn hạn, không mua đuổi."
        elif r_now < 45.0:
            sig, tone, pts = "SELL", "rose", 6.0
            bear_count += 1
            reason = f"RSI(14)={r_now:.1f} suy yếu dưới 45, bên bán kiểm soát."
        else:
            sig, tone, pts = "NEUTRAL", "amber", 12.0
            reason = f"RSI(14)={r_now:.1f} trung tính (45–48)."
    else:
        sig, tone, pts, reason = "NEUTRAL", "amber", 10.0, "Chưa đủ dữ liệu RSI."
    total_pts += pts
    methods.append({"id": "rsi_bb", "name": "RSI(14) & Bollinger Bands", "signal": sig, "tone": tone, "reason": reason})

    # 4. Volume Surge, Distribution Days & Candlestick Patterns
    is_breakout = c > prev20_high and vol_ratio >= 1.25
    if is_breakout:
        sig, tone, pts = "BUY", "emerald", 20.0
        bull_count += 1
        tags.append("BREAKOUT_20D")
        reason = f"Breakout vượt đỉnh 20p ({prev20_high:.2f}) kèm Vol {vol_ratio:.2f}x MA20 · {candle_pat['label']}."
    elif vol_ratio >= 1.4 and chg_1d > 0.5 and not candle_pat["is_bear"]:
        sig, tone, pts = "BUY", "emerald", 18.0
        bull_count += 1
        tags.append("VOL_SURGE")
        reason = f"Dòng tiền lớn nhập cuộc (+{chg_1d:.2f}%, Vol {vol_ratio:.2f}x MA20) · {candle_pat['label']}."
    elif candle_pat["code"] in ("HAMMER", "BULL_ENGULFING"):
        sig, tone, pts = "BUY", "emerald", 16.0
        bull_count += 1
        reason = f"{candle_pat['label']} (Vol {vol_ratio:.2f}x MA20 · {dist_days_15} phiên phân phối/15p)."
    elif (vol_ratio >= 1.4 and chg_1d < -1.0) or candle_pat["is_bear"] or dist_days_15 >= 4:
        sig, tone, pts = "SELL", "rose", 3.0
        bear_count += 1
        reason = f"Áp lực bán/phân phối: {candle_pat['label']} · Vol {vol_ratio:.2f}x · {dist_days_15} phiên phân phối/15p."
    else:
        sig, tone, pts = "NEUTRAL", "amber", 11.0
        reason = f"Thanh khoản bình thường ({vol_ratio:.2f}x MA20 · {dist_days_15} phiên phân phối/15p)."
    total_pts += pts
    methods.append({"id": "vol_pa", "name": "Volume · Phân phối & Nến", "signal": sig, "tone": tone, "reason": reason})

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
    in_breakdown = bool((e34 is not None and c < e34 and chg_1d <= -2.0) or c < prev20_low)
    if rr_ratio >= 1.8 and dist_to_sup <= 8.0 and not in_breakdown:
        sig, tone, pts = "BUY", "emerald", 20.0
        bull_count += 1
        reason = f"Tỷ lệ R:R hấp dẫn ({rr_ratio:.1f}:1), cách hỗ trợ 20p ({support_20:.2f}) chỉ +{dist_to_sup:.1f}%."
    elif in_breakdown or rr_ratio < 1.2 or dist_to_sup > 14.0:
        sig, tone, pts = "SELL", "rose", 4.0
        bear_count += 1
        reason = f"Đang thủng đáy/đè giá dưới EMA34 hoặc R:R kém ({rr_ratio:.1f}:1) — không bắt đáy sớm."
    else:
        sig, tone, pts = "NEUTRAL", "amber", 12.0
        reason = f"Hỗ trợ {support_20:.2f} · Kháng cự {resist_20:.2f} · R:R={rr_ratio:.1f}:1 (ATR14={atr14:.2f})."
    total_pts += pts
    methods.append({"id": "rr_sr", "name": "Hỗ trợ/Kháng cự & ATR R:R", "signal": sig, "tone": tone, "reason": reason})

    # ── 6-Flag Extreme Danger / Crash Radar (Nhận biết tình hình CỰC XẤU) ──
    danger_flags: list[dict[str, str]] = []
    if full_bear:
        danger_flags.append({
            "code": "FULL_BEAR_EMA",
            "title": "Gãy toàn bộ phòng tuyến EMA 34/89/200",
            "detail": f"Giá ({c:.2f}) nằm dưới tất cả 3 đường EMA chủ chốt — cấu trúc Gấu toàn phần.",
        })
    if (chg_1d <= -3.0 and vol_ratio >= 1.5) or dist_days_15 >= 4:
        danger_flags.append({
            "code": "HEAVY_DISTRIBUTION",
            "title": f"Xả phân phối mạnh ({dist_days_15} phiên phân phối/15p)",
            "detail": f"Phiên gần nhất {chg_1d:+.2f}% với Vol {vol_ratio:.2f}x MA20 — dòng tiền lớn đang rút ra.",
        })
    if c < prev20_low:
        danger_flags.append({
            "code": "BREAKDOWN_20D",
            "title": f"Thủng đáy 20 phiên ({prev20_low:.2f})",
            "detail": "Phá vỡ vùng hỗ trợ ngắn hạn, dễ kích hoạt lệnh cắt lỗ và bán giải chấp dây chuyền.",
        })
    if m_now is not None and ms_now is not None and m_now < 0 and m_now < ms_now and r_now is not None and r_now < 40.0:
        danger_flags.append({
            "code": "BEAR_MOMENTUM",
            "title": f"Động lượng lao dốc (MACD<0 · RSI {r_now:.1f})",
            "detail": "Đà giảm đang gia tốc, mọi nhịp nảy nhẹ trong phiên đều rất dễ là Bull-Trap.",
        })
    if candle_pat["is_bear"] and vol_ratio >= 1.25:
        danger_flags.append({
            "code": "BEAR_CANDLE_TRAP",
            "title": f"Mẫu hình nến xấu: {candle_pat['label']}",
            "detail": f"Áp lực bán chủ động đè ngược kèm thanh khoản cao ({vol_ratio:.2f}x MA20).",
        })
    macro_storm = (macro_score is not None and macro_score < 35.0) or (
        brain_max_equity is not None and brain_max_equity <= 20.0
    )
    if macro_storm:
        danger_flags.append({
            "code": "MACRO_RED_RESONANCE",
            "title": (
                f"Bộ Não Vĩ mô Khóa Phòng thủ (Trần CP ≤ {int(brain_max_equity)}%)"
                if brain_max_equity is not None and brain_max_equity <= 20.0 and (macro_score is None or macro_score >= 35.0)
                else f"Cộng hưởng Vĩ mô Báo Đỏ ({macro_score:.0f}/100)"
            ),
            "detail": "Rủi ro vĩ mô/tỷ giá/lãi suất đang ở vùng nguy hiểm, xác suất gãy sóng ngắn hạn rất cao.",
        })

    d_cnt = len(danger_flags)
    is_extreme = d_cnt >= 3
    if is_extreme:
        tags.append("EXTREME_DANGER")
        danger_level, danger_tone = "CRITICAL", "rose"
        danger_headline = f"🔴 BÁO ĐỘNG CỰC XẤU ({d_cnt}/6 CỜ ĐỎ) — ĐỨNG NGOÀI, CẤM BẮT ĐÁY & CẤM MARGIN!"
    elif d_cnt == 2:
        danger_level, danger_tone = "WARNING", "amber"
        danger_headline = f"🟠 CẢNH BÁO RỦI RO CAO ({d_cnt}/6 CỜ ĐỎ) — HẠ TỶ TRỌNG, KHÔNG MUA ĐUỔI"
    else:
        danger_level, danger_tone = "SAFE", "emerald"
        danger_headline = f"🟢 CHƯA CÓ DẤU HIỆU SẬP NẶNG ({d_cnt}/6 CỜ ĐỎ)"

    extreme_danger = {
        "active": is_extreme,
        "level": danger_level,
        "tone": danger_tone,
        "flags_count": d_cnt,
        "total_flags": 6,
        "headline": danger_headline,
        "flags": danger_flags,
        "clear_condition": (
            f"Chỉ giải trừ báo động khi giá ngừng tạo đáy thấp hơn trong 3 phiên liên tiếp và đóng cửa vượt lại EMA34 ({e34 or 0:.2f})."
        ),
    }

    score = round(min(100.0, max(0.0, total_pts)), 1)
    integrity = fraud_shield_engine.analyze_corporate_integrity(ticker, bars=bars, fetch_news=False)
    if integrity.get("veto_buy"):
        action = "🚫 CẤM MUA · VETO LIÊM CHÍNH" if integrity.get("blacklisted") else "🚨 NGHI RÒ RỈ / GIAN LẬN · CẤM MUA"
        action_tone = "rose"
    elif is_extreme:
        action, action_tone = "🛑 CỰC XẤU · CẤM BẮT ĐÁY", "rose"
    elif macro_storm:
        if bear_count >= 3 or score < 40:
            action, action_tone = "🛑 TRÁNH / HẠ TỶ TRỌNG (BÃO VĨ MÔ)", "rose"
        else:
            action, action_tone = "🛡️ QUAN SÁT · CHỜ VĨ MÔ ĐỔI PHA (CẤM MUA ĐUỔI)", "amber"
    elif bull_count >= 4 and score >= 75:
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
            "ema34": ema34[i],
            "ema89": ema89[i],
            "ema200": ema200[i],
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
        "integrity": integrity,
        "price": {
            "close": round(c, 2),
            "chg_1d_pct": chg_1d,
            "chg_5d_pct": chg_5d,
            "vol_ratio": vol_ratio,
            "rsi14": r_now,
            "atr14": atr14,
            "bb_width_pct": bb_width_pct,
            "distribution_days_15": dist_days_15,
            "candle_pattern": candle_pat,
        },
        "emas": ema_snapshot,
        "extreme_danger": extreme_danger,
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


def analyze_trading_ticker(
    ticker: str,
    macro_score: float | None = None,
    brain_max_equity: float | None = None,
) -> dict[str, Any]:
    """Fetch live OHLCV bars (460 calendar days for accurate EMA 200) and run 5-method analysis."""
    tk = validate_ticker(ticker)
    bars = fetch_ohlcv_bars(tk, days=460)
    return analyze_trading_bars(tk, bars, macro_score=macro_score, brain_max_equity=brain_max_equity)


def scan_trading_universe(
    macro_score: float | None = None,
    brain_max_equity: float | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Scan 20 liquid Vietnam stocks in parallel and rank by multi-method confluence & danger flags."""
    now = time.time()
    with _SCAN_LOCK:
        if not force and _SCAN_CACHE["data"] and (now - _SCAN_CACHE["ts"]) < _SCAN_TTL_SEC:
            return _SCAN_CACHE["data"]

    items: list[dict[str, Any]] = []

    def _one(tk: str) -> dict[str, Any] | None:
        try:
            res = analyze_trading_ticker(tk, macro_score=macro_score, brain_max_equity=brain_max_equity)
            if not res.get("available"):
                return None
            return {
                "ticker": tk,
                "close": res["price"]["close"],
                "chg_1d_pct": res["price"]["chg_1d_pct"],
                "chg_5d_pct": res["price"]["chg_5d_pct"],
                "vol_ratio": res["price"]["vol_ratio"],
                "rsi14": res["price"]["rsi14"],
                "dist_days_15": res["price"]["distribution_days_15"],
                "ema_stack": res["emas"]["stack_label"],
                "danger_active": res["extreme_danger"]["active"],
                "danger_flags": res["extreme_danger"]["flags_count"],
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
        "danger_count": sum(1 for x in items if x["danger_active"]),
        "items": items,
    }
    with _SCAN_LOCK:
        _SCAN_CACHE["ts"] = now
        _SCAN_CACHE["data"] = out
    return out
