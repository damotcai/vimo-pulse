"""
VĨ MÔ PULSE — Crypto & Exchange Tokens Engine (BTC · ETH · SOL · XRP · 7 Coin Sàn · USDT/VND)
Nguồn công khai miễn phí 100% (không cần API key), bọc cache SQLite L1 chống lỗi upstream:
  - CoinGecko Public API (/api/v3/coins/markets, /api/v3/global, /api/v3/simple/price)
  - Binance Public Ticker Fallback (nếu CoinGecko bị rate-limit tạm thời)
  - Alternative.me Crypto Fear & Greed Index (0–100)
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

import db_store
from security_utils import build_pooled_session, get_logger

logger = get_logger("crypto_engine")

VN_TZ = timezone(timedelta(hours=7))
CACHE_KEY = "crypto_overview_v1"
CACHE_TTL_SEC = 8  # 8-second real-time live ticks (Binance) while CoinGecko metadata caches 60s
_SLOW_META_TTL_SEC = 60

_HTTP = build_pooled_session(pool_connections=6, pool_maxsize=12)
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json",
}

_MEM_LOCK = threading.Lock()
_MEM_CACHE: tuple[float, dict[str, Any]] | None = None
_SLOW_LOCK = threading.Lock()
_SLOW_CACHE: tuple[float, dict[str, Any], dict[str, Any], dict[str, Any], float | None] | None = None

# 4 Majors + 7 Top Exchange Tokens
COIN_META: list[dict[str, str]] = [
    {"id": "bitcoin", "symbol": "BTC", "name": "Bitcoin", "group": "MAJOR", "exchange": "Mạng lưới Bitcoin"},
    {"id": "ethereum", "symbol": "ETH", "name": "Ethereum", "group": "MAJOR", "exchange": "Mạng lưới Ethereum"},
    {"id": "solana", "symbol": "SOL", "name": "Solana", "group": "MAJOR", "exchange": "Mạng lưới Solana"},
    {"id": "ripple", "symbol": "XRP", "name": "XRP", "group": "MAJOR", "exchange": "Ripple Network"},
    {"id": "binancecoin", "symbol": "BNB", "name": "BNB", "group": "EXCHANGE", "exchange": "Sàn Binance"},
    {"id": "okb", "symbol": "OKB", "name": "OKB", "group": "EXCHANGE", "exchange": "Sàn OKX"},
    {"id": "bitget-token", "symbol": "BGB", "name": "Bitget Token", "group": "EXCHANGE", "exchange": "Sàn Bitget"},
    {"id": "crypto-com-chain", "symbol": "CRO", "name": "Cronos", "group": "EXCHANGE", "exchange": "Sàn Crypto.com"},
    {"id": "kucoin-shares", "symbol": "KCS", "name": "KuCoin Token", "group": "EXCHANGE", "exchange": "Sàn KuCoin"},
    {"id": "gatechain-token", "symbol": "GT", "name": "GateToken", "group": "EXCHANGE", "exchange": "Sàn Gate.io"},
    {"id": "mx-token", "symbol": "MX", "name": "MX Token", "group": "EXCHANGE", "exchange": "Sàn MEXC"},
]

_BINANCE_PAIRS = {
    "BTC": "BTCUSDT",
    "ETH": "ETHUSDT",
    "SOL": "SOLUSDT",
    "XRP": "XRPUSDT",
    "BNB": "BNBUSDT",
}


def _now_vn_str() -> str:
    return datetime.now(VN_TZ).strftime("%H:%M:%S · %d/%m/%Y")


def _safe_float(v: Any) -> float | None:
    try:
        if v is None:
            return None
        f = float(v)
        return f if (f == f) else None
    except Exception:
        return None


def _fng_label_vi(val: int) -> tuple[str, str]:
    if val <= 24:
        return "Sợ hãi tột độ (Vùng chiết khấu)", "bad"
    if val <= 44:
        return "Sợ hãi (Thận trọng)", "warn"
    if val <= 55:
        return "Trung tính", "neutral"
    if val <= 74:
        return "Tham lam (Dòng tiền hưng phấn)", "good"
    return "Tham lam cực độ (Rủi ro chỉnh nóng)", "bad"


def _fetch_coingecko_markets() -> dict[str, dict[str, Any]]:
    ids = ",".join(c["id"] for c in COIN_META)
    url = (
        f"https://api.coingecko.com/api/v3/coins/markets"
        f"?vs_currency=usd&ids={ids}&order=market_cap_desc&per_page=20&page=1"
        f"&sparkline=false&price_change_percentage=24h,7d"
    )
    out: dict[str, dict[str, Any]] = {}
    try:
        r = _HTTP.get(url, headers=_HEADERS, timeout=6.0)
        if r.status_code == 200:
            rows = r.json()
            if isinstance(rows, list):
                for row in rows:
                    cid = str(row.get("id") or "")
                    if not cid:
                        continue
                    out[cid] = {
                        "price_usd": _safe_float(row.get("current_price")),
                        "chg_24h_pct": _safe_float(row.get("price_change_percentage_24h")),
                        "chg_7d_pct": _safe_float(row.get("price_change_percentage_7d_in_currency")),
                        "market_cap_usd": _safe_float(row.get("market_cap")),
                        "volume_24h_usd": _safe_float(row.get("total_volume")),
                        "high_24h": _safe_float(row.get("high_24h")),
                        "low_24h": _safe_float(row.get("low_24h")),
                    }
    except Exception as exc:
        logger.debug("CoinGecko markets fallback: %s", exc)
    return out


def _fetch_binance_fallback() -> dict[str, dict[str, Any]]:
    """Fallback nhanh từ Binance Public API nếu CoinGecko bị rate-limit."""
    out: dict[str, dict[str, Any]] = {}
    try:
        r = _HTTP.get("https://api.binance.com/api/v3/ticker/24hr", headers=_HEADERS, timeout=5.0)
        if r.status_code == 200:
            rows = r.json()
            by_pair = {str(x.get("symbol") or ""): x for x in rows if isinstance(x, dict)}
            for sym, pair in _BINANCE_PAIRS.items():
                x = by_pair.get(pair)
                if not x:
                    continue
                out[sym] = {
                    "price_usd": _safe_float(x.get("lastPrice")),
                    "chg_24h_pct": _safe_float(x.get("priceChangePercent")),
                    "volume_24h_usd": _safe_float(x.get("quoteVolume")),
                    "high_24h": _safe_float(x.get("highPrice")),
                    "low_24h": _safe_float(x.get("lowPrice")),
                }
    except Exception as exc:
        logger.debug("Binance fallback error: %s", exc)
    return out


def _fetch_coingecko_global() -> dict[str, Any]:
    try:
        r = _HTTP.get("https://api.coingecko.com/api/v3/global", headers=_HEADERS, timeout=5.0)
        if r.status_code == 200:
            d = (r.json() or {}).get("data") or {}
            mcap = _safe_float((d.get("total_market_cap") or {}).get("usd"))
            vol = _safe_float((d.get("total_volume") or {}).get("usd"))
            dom = d.get("market_cap_percentage") or {}
            return {
                "total_mcap_usd": mcap,
                "total_mcap_t": round(mcap / 1e12, 2) if mcap else None,
                "mcap_chg_24h_pct": _safe_float(d.get("market_cap_change_percentage_24h_usd")),
                "total_vol_24h_b": round(vol / 1e9, 1) if vol else None,
                "btc_dominance_pct": round(float(dom["btc"]), 2) if dom.get("btc") is not None else None,
                "eth_dominance_pct": round(float(dom["eth"]), 2) if dom.get("eth") is not None else None,
            }
    except Exception as exc:
        logger.debug("CoinGecko global fallback: %s", exc)
    return {}


def _fetch_usdt_vnd() -> float | None:
    try:
        r = _HTTP.get(
            "https://api.coingecko.com/api/v3/simple/price?ids=tether&vs_currencies=vnd",
            headers=_HEADERS,
            timeout=5.0,
        )
        if r.status_code == 200:
            val = ((r.json() or {}).get("tether") or {}).get("vnd")
            f = _safe_float(val)
            if f and 20000 <= f <= 35000:
                return round(f, 0)
    except Exception as exc:
        logger.debug("USDT/VND fetch fallback: %s", exc)
    return None


def _fetch_fear_greed() -> dict[str, Any]:
    try:
        r = _HTTP.get("https://api.alternative.me/fng/?limit=7", headers=_HEADERS, timeout=5.0)
        if r.status_code == 200:
            rows = (r.json() or {}).get("data") or []
            if rows:
                cur = rows[0]
                val = int(cur.get("value") or 50)
                prev = int(rows[1].get("value")) if len(rows) > 1 else val
                lbl_vi, tone = _fng_label_vi(val)
                return {
                    "value": val,
                    "prev_value": prev,
                    "delta": val - prev,
                    "label_vi": lbl_vi,
                    "tone": tone,
                    "classification_en": str(cur.get("value_classification") or ""),
                }
    except Exception as exc:
        logger.debug("Fear & Greed fetch fallback: %s", exc)
    return {}


def _get_vcb_usd_sell() -> float | None:
    try:
        snap = db_store.macro_db.get_source_snapshot("vcb")
        data = snap.get("data") if isinstance(snap, dict) else None
        usd = (data or {}).get("usd") or {}
        return _safe_float(usd.get("sell"))
    except Exception:
        return None


def get_crypto_overview(force: bool = False) -> dict[str, Any]:
    """Lấy toàn cảnh Crypto LIVE (tick giá thực 8s từ Binance + metadata 60s từ CoinGecko/Alternative.me)."""
    global _MEM_CACHE, _SLOW_CACHE
    now = time.time()
    if not force:
        with _MEM_LOCK:
            if _MEM_CACHE and (now - _MEM_CACHE[0]) < CACHE_TTL_SEC:
                return _MEM_CACHE[1]

    # Check if CoinGecko/Global/F&G slow metadata cache is still fresh (<60s)
    slow_hit = None
    if not force:
        with _SLOW_LOCK:
            if _SLOW_CACHE and (now - _SLOW_CACHE[0]) < _SLOW_META_TTL_SEC:
                slow_hit = _SLOW_CACHE

    if slow_hit is not None:
        _, cg_markets, glb, fng, usdt_vnd = slow_hit
        binance_live = _fetch_binance_fallback()
    else:
        with ThreadPoolExecutor(max_workers=5) as ex:
            f_bin = ex.submit(_fetch_binance_fallback)
            f_mkt = ex.submit(_fetch_coingecko_markets)
            f_glb = ex.submit(_fetch_coingecko_global)
            f_fng = ex.submit(_fetch_fear_greed)
            f_usdt = ex.submit(_fetch_usdt_vnd)
            binance_live = f_bin.result()
            cg_markets = f_mkt.result()
            glb = f_glb.result()
            fng = f_fng.result()
            usdt_vnd = f_usdt.result()
        if cg_markets or glb or fng:
            with _SLOW_LOCK:
                _SLOW_CACHE = (now, cg_markets, glb, fng, usdt_vnd)

    # Load previous SQLite snapshot for graceful field-level fallback
    prev_snap = db_store.macro_db.get_source_snapshot(CACHE_KEY)
    prev_data = prev_snap.get("data") if isinstance(prev_snap, dict) and isinstance(prev_snap.get("data"), dict) else {}
    prev_coins_map = {c["symbol"]: c for c in (prev_data.get("majors") or []) + (prev_data.get("exchanges") or []) if isinstance(c, dict) and c.get("symbol")}

    vcb_sell = _get_vcb_usd_sell()
    if usdt_vnd is None:
        usdt_vnd = _safe_float((prev_data.get("usdt_vnd") or {}).get("price_vnd")) or (round(vcb_sell * 1.008) if vcb_sell else 26300.0)

    majors: list[dict[str, Any]] = []
    exchanges: list[dict[str, Any]] = []
    live_hits = 0

    for meta in COIN_META:
        cid = meta["id"]
        sym = meta["symbol"]
        cg_row = cg_markets.get(cid) or {}
        bn_row = binance_live.get(sym) or {}
        # Prefer Binance real-time price & 24h % when available, keep CoinGecko for 7d/market_cap & non-Binance tokens
        raw = {**cg_row, **{k: v for k, v in bn_row.items() if v is not None}}
        old = prev_coins_map.get(sym) or {}
        price_usd = raw.get("price_usd") if raw.get("price_usd") is not None else old.get("price_usd")
        if raw.get("price_usd") is not None:
            live_hits += 1
        chg_24h = raw.get("chg_24h_pct") if raw.get("chg_24h_pct") is not None else old.get("chg_24h_pct")
        chg_7d = raw.get("chg_7d_pct") if raw.get("chg_7d_pct") is not None else old.get("chg_7d_pct")
        mcap = raw.get("market_cap_usd") if raw.get("market_cap_usd") is not None else old.get("market_cap_usd")
        vol24 = raw.get("volume_24h_usd") if raw.get("volume_24h_usd") is not None else old.get("volume_24h_usd")

        item = {
            "id": cid,
            "symbol": sym,
            "name": meta["name"],
            "group": meta["group"],
            "exchange": meta["exchange"],
            "price_usd": round(float(price_usd), 4 if float(price_usd) < 5 else 2) if price_usd is not None else None,
            "price_vnd": round(float(price_usd) * float(usdt_vnd)) if (price_usd is not None and usdt_vnd) else None,
            "chg_24h_pct": round(float(chg_24h), 2) if chg_24h is not None else None,
            "chg_7d_pct": round(float(chg_7d), 2) if chg_7d is not None else None,
            "market_cap_b": round(float(mcap) / 1e9, 2) if mcap else None,
            "volume_24h_m": round(float(vol24) / 1e6, 1) if vol24 else None,
        }
        if meta["group"] == "MAJOR":
            majors.append(item)
        else:
            exchanges.append(item)

    # Sort exchange tokens by 24h momentum (or market cap)
    exchanges.sort(key=lambda x: (x.get("market_cap_b") or 0.0), reverse=True)

    if not glb and prev_data.get("global"):
        glb = prev_data["global"]
    if not fng and prev_data.get("fear_greed"):
        fng = prev_data["fear_greed"]

    spread_vnd = round(usdt_vnd - vcb_sell) if (usdt_vnd and vcb_sell) else None
    spread_pct = round(((usdt_vnd - vcb_sell) / vcb_sell) * 100.0, 2) if (usdt_vnd and vcb_sell and vcb_sell > 0) else None

    result = {
        "available": live_hits > 0 or bool(prev_coins_map),
        "updated_at_vn": _now_vn_str(),
        "source": "CoinGecko · Alternative.me (Live 24/7)",
        "global": glb,
        "fear_greed": fng,
        "usdt_vnd": {
            "price_vnd": round(usdt_vnd) if usdt_vnd else None,
            "vcb_sell_vnd": round(vcb_sell) if vcb_sell else None,
            "spread_vnd": spread_vnd,
            "spread_pct": spread_pct,
        },
        "majors": majors,
        "exchanges": exchanges,
    }

    if live_hits > 0:
        try:
            db_store.macro_db.save_source_snapshot(CACHE_KEY, result, record_count=len(majors) + len(exchanges))
        except Exception:
            pass

    with _MEM_LOCK:
        _MEM_CACHE = (now, result)
    return result
