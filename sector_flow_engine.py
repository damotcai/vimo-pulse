"""
VĨ MÔ PULSE — Radar Dòng tiền Luân chuyển Theo 10 Ngành Chứng khoán Việt Nam
(Sector Money Flow Rotation Engine — Smart Live 15s Market Hours / EOD Cache)

Đo trực tiếp dòng tiền thực tế đang chảy vào / rút ra ở 10 ngành cốt lõi trên sàn VN
dựa trên rổ 34 cổ phiếu đầu ngành thanh khoản lớn nhất:
  - Giá trị giao dịch (Tỷ VNĐ) & Tỷ trọng % dòng tiền từng ngành
  - Tỷ lệ đột biến thanh khoản so với trung bình 20 phiên (Vol Ratio)
  - Biến động giá 1 phiên · 5 phiên · 20 phiên & Điểm Hút tiền (0–100)
  - Tự động nhận diện Giờ giao dịch HOSE (09:00–14:45 T2–T6 → cache 15s LIVE) vs Đóng cửa (EOD)
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from typing import Any

import db_store
from security_utils import get_logger

logger = get_logger("sector_flow")

VN_TZ = timezone(timedelta(hours=7))
CACHE_KEY = "sector_flow_v1"

_MEM_LOCK = threading.Lock()
_MEM_CACHE: tuple[float, dict[str, Any]] | None = None

# 10 Core Vietnam Stock Market Sectors (34 high-liquidity bellwether tickers)
SECTOR_BASKETS: list[dict[str, Any]] = [
    {"id": "BANK", "name": "Ngân hàng", "icon": "🏛️", "tickers": ["VCB", "CTG", "MBB", "TCB"]},
    {"id": "BROKER", "name": "Chứng khoán", "icon": "📈", "tickers": ["SSI", "VCI", "HCM", "VND"]},
    {"id": "BDS", "name": "Bất động sản", "icon": "🏢", "tickers": ["VHM", "KDH", "DXG", "DIG"]},
    {"id": "STEEL", "name": "Thép & VLXD", "icon": "🏗️", "tickers": ["HPG", "HSG", "NKG"]},
    {"id": "TECH", "name": "Công nghệ IT", "icon": "💻", "tickers": ["FPT", "CMG", "ELC"]},
    {"id": "RETAIL", "name": "Bán lẻ", "icon": "🛒", "tickers": ["MWG", "FRT", "DGW"]},
    {"id": "OIL", "name": "Dầu khí & Năng lượng", "icon": "⛽", "tickers": ["GAS", "PVS", "PVD", "PLX"]},
    {"id": "CONS", "name": "Tiêu dùng & Thực phẩm", "icon": "🥛", "tickers": ["VNM", "SAB", "MSN"]},
    {"id": "CHEM", "name": "Phân bón & Hóa chất", "icon": "🧪", "tickers": ["DGC", "DPM", "DCM"]},
    {"id": "PORT_IP", "name": "Cảng biển & KCN", "icon": "🚢", "tickers": ["GMD", "HAH", "KBC", "SZC"]},
]


def _now_vn() -> datetime:
    return datetime.now(VN_TZ)


def is_vn_market_open(now: datetime | None = None) -> bool:
    """Kiểm tra có đang trong khung giờ khớp lệnh HOSE/HNX (09:00–14:45 T2–T6) hay không."""
    dt = now or _now_vn()
    if dt.weekday() >= 5:  # Sat/Sun
        return False
    hhmm = dt.strftime("%H:%M")
    return ("09:00" <= hhmm <= "11:30") or ("13:00" <= hhmm <= "14:45")


def _compute_stock_flow(ticker: str) -> dict[str, Any] | None:
    try:
        import trading_pro_engine
        bars = trading_pro_engine.fetch_ohlcv_bars(ticker, days=45)
        if not bars or len(bars) < 6:
            return None
        last = bars[-1]
        prev1 = bars[-2]
        prev5 = bars[-6] if len(bars) >= 6 else bars[0]
        prev20 = bars[-21] if len(bars) >= 21 else bars[0]

        c = float(last.get("close") or 0)
        v = float(last.get("volume") or 0)
        if c <= 0:
            return None

        # VNDirect dchart prices are in thousands of VND (e.g. 28.5 = 28,500 VND)
        price_vnd = c * 1000.0 if c < 1000.0 else c
        val_bn = round((price_vnd * v) / 1e9, 2)

        vols = [float(b.get("volume") or 0) for b in bars[-21:-1]]
        vol_ma20 = (sum(vols) / len(vols)) if vols else 0.0
        vol_ratio = round(v / vol_ma20, 2) if vol_ma20 > 0 else 1.0

        c1 = float(prev1.get("close") or 0)
        c5 = float(prev5.get("close") or 0)
        c20 = float(prev20.get("close") or 0)
        chg_1d = round(((c - c1) / c1) * 100.0, 2) if c1 > 0 else 0.0
        chg_5d = round(((c - c5) / c5) * 100.0, 2) if c5 > 0 else 0.0
        chg_20d = round(((c - c20) / c20) * 100.0, 2) if c20 > 0 else 0.0

        return {
            "ticker": ticker,
            "price": round(c, 2),
            "price_vnd": round(price_vnd),
            "val_bn": val_bn,
            "vol_ratio": vol_ratio,
            "chg_1d_pct": chg_1d,
            "chg_5d_pct": chg_5d,
            "chg_20d_pct": chg_20d,
            "date": str(last.get("date") or ""),
        }
    except Exception as exc:
        logger.debug("Stock flow fetch error (%s): %s", ticker, exc)
        return None


def _classify_sector_flow(flow_score: float, chg_5d: float, vol_ratio: float) -> tuple[str, str, str]:
    if flow_score >= 66.0 or (chg_5d >= 2.0 and vol_ratio >= 1.15):
        return "STRONG_INFLOW", "🟢 Hút tiền mạnh", "good"
    if flow_score >= 52.0:
        return "ACCUMULATING", "🔵 Luân chuyển vào", "accent"
    if flow_score >= 38.0:
        return "NEUTRAL", "🟡 Phân hóa / Đi ngang", "warn"
    return "OUTFLOW", "🔴 Rút tiền / Phân phối", "bad"


def build_sector_money_flow(stock_map: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Tổng hợp dòng tiền 10 ngành từ dữ liệu cổ phiếu đại diện.

    Tự động chống méo số liệu khi một mã tạm ngừng giao dịch để chuyển sàn (VD: PVS chuyển HNX -> HSX):
    nếu ngày giao dịch cuối của mã cũ hơn ngày mới nhất toàn thị trường, mã đó được gắn cờ
    `suspended_transfer=True`, giá trị giao dịch ngày hôm nay tính = 0 và không kéo lệch trung bình ngành.
    """
    now = _now_vn()
    market_open = is_vn_market_open(now)
    sectors: list[dict[str, Any]] = []
    grand_val_bn = 0.0

    # Ngày giao dịch mới nhất trên toàn bộ rổ 34 mã
    all_dates = [str(m.get("date") or "")[:10] for m in stock_map.values() if m.get("date")]
    market_latest_date = max(all_dates) if all_dates else ""
    latest_date = market_latest_date

    for basket in SECTOR_BASKETS:
        raw_members = [stock_map[t] for t in basket["tickers"] if t in stock_map]
        if not raw_members:
            continue

        members: list[dict[str, Any]] = []
        active_members: list[dict[str, Any]] = []
        for m in raw_members:
            m_date = str(m.get("date") or "")[:10]
            is_stale_transfer = bool(market_latest_date and m_date and m_date < market_latest_date)
            if is_stale_transfer:
                m_adj = {
                    **m,
                    "val_bn": 0.0,
                    "chg_1d_pct": 0.0,
                    "vol_ratio": 1.0,
                    "suspended_transfer": True,
                }
                members.append(m_adj)
            else:
                m_adj = {**m, "suspended_transfer": False}
                members.append(m_adj)
                active_members.append(m_adj)

        calc_pool = active_members if active_members else members
        sec_val_bn = round(sum(m["val_bn"] for m in calc_pool), 1)
        grand_val_bn += sec_val_bn
        avg_1d = round(sum(m["chg_1d_pct"] for m in calc_pool) / len(calc_pool), 2)
        avg_5d = round(sum(m["chg_5d_pct"] for m in calc_pool) / len(calc_pool), 2)
        avg_20d = round(sum(m["chg_20d_pct"] for m in calc_pool) / len(calc_pool), 2)
        avg_vr = round(sum(m["vol_ratio"] for m in calc_pool) / len(calc_pool), 2)
        if not latest_date and calc_pool[0].get("date"):
            latest_date = calc_pool[0]["date"]

        # Flow Score (0–100): 35% 1D momentum + 35% 5D trend + 20% 20D trend + 10% volume surge direction
        vol_boost = (avg_vr - 1.0) * 14.0 * (1.0 if avg_1d >= 0 else -1.0)
        raw_score = 50.0 + avg_1d * 7.5 + avg_5d * 3.8 + avg_20d * 1.1 + vol_boost
        flow_score = round(max(5.0, min(98.0, raw_score)), 1)
        status_code, status_label, tone = _classify_sector_flow(flow_score, avg_5d, avg_vr)

        members_sorted = sorted(members, key=lambda x: (x["val_bn"], x["chg_1d_pct"]), reverse=True)
        sectors.append({
            "id": basket["id"],
            "name": basket["name"],
            "icon": basket["icon"],
            "val_bn": sec_val_bn,
            "val_share_pct": 0.0,  # filled below
            "vol_ratio": avg_vr,
            "chg_1d_pct": avg_1d,
            "chg_5d_pct": avg_5d,
            "chg_20d_pct": avg_20d,
            "flow_score": flow_score,
            "status_code": status_code,
            "status_label": status_label,
            "tone": tone,
            "leaders": members_sorted[:3],
        })

    for s in sectors:
        s["val_share_pct"] = round((s["val_bn"] / grand_val_bn) * 100.0, 1) if grand_val_bn > 0 else 0.0

    # Sort by Flow Score descending (strongest money-attracting sectors first)
    sectors.sort(key=lambda x: (x["flow_score"], x["val_bn"]), reverse=True)

    top_in = sectors[0] if sectors else None
    top_out = sectors[-1] if sectors else None
    inflow_count = sum(1 for s in sectors if s["status_code"] in ("STRONG_INFLOW", "ACCUMULATING"))
    outflow_count = sum(1 for s in sectors if s["status_code"] == "OUTFLOW")

    summary = ""
    if top_in and top_out:
        summary = (
            f"Dòng tiền đang ưu tiên {top_in['name']} (Điểm {top_in['flow_score']} · {top_in['val_share_pct']}% GTGD · 5P {top_in['chg_5d_pct']:+.1f}%) "
            f"và đang rút mạnh nhất khỏi {top_out['name']} (Điểm {top_out['flow_score']} · 5P {top_out['chg_5d_pct']:+.1f}%)."
        )

    return {
        "available": bool(sectors),
        "market_open": market_open,
        "mode_label": "LIVE 15s (Trong phiên)" if market_open else "EOD (Đóng cửa)",
        "updated_at_vn": now.strftime("%H:%M:%S · %d/%m/%Y"),
        "latest_session": latest_date,
        "total_val_bn": round(grand_val_bn, 1),
        "inflow_sectors_count": inflow_count,
        "outflow_sectors_count": outflow_count,
        "top_inflow": top_in,
        "top_outflow": top_out,
        "summary": summary,
        "sectors": sectors,
    }


def get_sector_money_flow(force: bool = False) -> dict[str, Any]:
    """Lấy Radar Dòng tiền 10 Ngành (cache 15s khi sàn mở cửa, 300s khi đóng cửa, fallback SQLite)."""
    global _MEM_CACHE
    now_ts = time.time()
    ttl = 15 if is_vn_market_open() else 300
    if not force:
        with _MEM_LOCK:
            if _MEM_CACHE and (now_ts - _MEM_CACHE[0]) < ttl:
                return _MEM_CACHE[1]

    all_tickers: list[str] = []
    for b in SECTOR_BASKETS:
        for t in b["tickers"]:
            if t not in all_tickers:
                all_tickers.append(t)

    stock_map: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(_compute_stock_flow, t): t for t in all_tickers}
        for f in as_completed(futs):
            res = f.result()
            if res:
                stock_map[res["ticker"]] = res

    if stock_map:
        out = build_sector_money_flow(stock_map)
        try:
            db_store.macro_db.save_source_snapshot(CACHE_KEY, out, record_count=len(out["sectors"]))
        except Exception:
            pass
        with _MEM_LOCK:
            _MEM_CACHE = (now_ts, out)
        return out

    # Fallback to SQLite snapshot if upstream unreachable
    snap = db_store.macro_db.get_source_snapshot(CACHE_KEY)
    if isinstance(snap, dict) and isinstance(snap.get("data"), dict):
        return snap["data"]
    return {"available": False, "sectors": [], "summary": "Chưa lấy được dữ liệu dòng tiền ngành."}
