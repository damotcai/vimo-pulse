"""
Multi-Bank Vietnam USD/VND Exchange Rate Engine (Authoritative VCB Anchor + SBV Band Filter).
=============================================================================================
- Uses official Vietcombank XML (`portal.vietcombank.com.vn/.../pXML.aspx`) as the 100%
  authoritative live anchor for VCB.
- Fetches live USD Buy Cash / Buy Transfer / Sell rates across major VN banks in parallel.
- Applies a strict SBV-Band Staleness & Outlier Filter (`abs(sell - vcb_sell) / vcb_sell <= 1.0%`)
  so any stale/unmaintained bank quote (e.g. old 2024/2025 rate) is AUTOMATICALLY REJECTED
  and NEVER pollutes the comparison table or "Best Bank" summary.
"""
from __future__ import annotations

import concurrent.futures
import re
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import Any

import db_store
from security_utils import build_pooled_session, get_logger

logger = get_logger("vn_multibank_fx")

VN_TZ = timezone(timedelta(hours=7))
STATE_KEY = "vn_multibank_usd_v2"
CACHE_TTL_SEC = 600  # 10 minutes

_HTTP = build_pooled_session(pool_connections=8, pool_maxsize=12)
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
}
_CACHE_LOCK = threading.Lock()
_MEM_CACHE: tuple[float, dict[str, Any]] | None = None

VN_BANKS: list[tuple[str, str, str, str]] = [
    ("BIDV", "BIDV", "bidv", "Big4"),
    ("CTG", "VietinBank", "vietinbank", "Big4"),
    ("AGRI", "Agribank", "agribank", "Big4"),
    ("TCB", "Techcombank", "techcombank", "TMCP"),
    ("ACB", "ACB", "acb", "TMCP"),
    ("STB", "Sacombank", "sacombank", "TMCP"),
    ("TPB", "TPBank", "tpbank", "TMCP"),
    ("EIB", "Eximbank", "eximbank", "TMCP"),
    ("VIB", "VIB", "vib", "TMCP"),
    ("SHB", "SHB", "shbbank", "TMCP"),
    ("HSBC", "HSBC VN", "hsbc", "Nước ngoài"),
]


def _parse_vnd(s: str) -> float | None:
    try:
        v = float(s.replace(",", "").strip())
        return v if 22000 <= v <= 30000 else None
    except Exception:
        return None


def _fetch_vcb_official() -> dict[str, Any] | None:
    """Fetch 100% authoritative live USD/VND from Vietcombank official XML."""
    try:
        r = _HTTP.get(
            "https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx",
            headers=_HEADERS,
            timeout=6.0,
        )
        if r.status_code != 200 or not r.text:
            return None
        root = ET.fromstring(r.text)
        for ex in root.findall("Exrate"):
            if (ex.attrib.get("CurrencyCode") or "").upper() == "USD":
                buy_c = _parse_vnd(ex.attrib.get("Buy") or "")
                buy_t = _parse_vnd(ex.attrib.get("Transfer") or "")
                sell = _parse_vnd(ex.attrib.get("Sell") or "")
                if buy_c and sell:
                    bt = buy_t or buy_c
                    return {
                        "code": "VCB",
                        "name": "Vietcombank",
                        "group": "Big4",
                        "buy_cash": round(buy_c, 0),
                        "buy_transfer": round(bt, 0),
                        "sell": round(sell, 0),
                        "spread": round(sell - buy_c, 0),
                        "source": "VCB Official XML",
                    }
    except Exception as exc:
        logger.debug("VCB official XML fetch failed: %s", exc)
    return None


def _fetch_one_bank(item: tuple[str, str, str, str]) -> dict[str, Any] | None:
    code, name, slug, group = item
    try:
        r = _HTTP.get(f"https://tygiausd.org/nganhang/{slug}", headers=_HEADERS, timeout=5.0)
        if r.status_code != 200 or not r.text:
            return None
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", r.text, re.S)
        for row in rows:
            low = row.lower()
            if ("chợ đen" in low) or ("tự do" in low):
                continue
            if re.search(r"ĐÔ LA MỸ|Đ&#212; LA MỸ|USD\s*</td>", row, re.I):
                nums = re.findall(r"2[4-7],\d{3}", row)
                if len(nums) >= 2:
                    vals = [_parse_vnd(n) for n in nums[:3]]
                    vals = [v for v in vals if v is not None]
                    if len(vals) >= 2:
                        buy_cash = vals[0]
                        buy_transfer = vals[1] if len(vals) >= 3 else vals[0]
                        sell = vals[2] if len(vals) >= 3 else vals[1]
                        if buy_cash >= sell or (sell - buy_cash) > 850:
                            continue
                        return {
                            "code": code,
                            "name": name,
                            "group": group,
                            "buy_cash": round(buy_cash, 0),
                            "buy_transfer": round(buy_transfer, 0),
                            "sell": round(sell, 0),
                            "spread": round(sell - buy_cash, 0),
                            "source": "tygiausd.org",
                        }
    except Exception as exc:
        logger.debug("Bank FX fetch failed (%s): %s", code, exc)
    return None


def _filter_stale_outliers(banks: list[dict[str, Any]], anchor_sell: float | None) -> tuple[list[dict[str, Any]], list[str]]:
    """
    Reject any bank whose USD sell rate deviates > 1.0% from the authoritative VCB
    anchor (or median across banks). Under SBV ±5% rules, legitimate VN commercial
    banks always cluster tightly within ~0.7–1.0% of Vietcombank.
    """
    if not banks:
        return [], []
    if anchor_sell is None:
        sells = sorted(b["sell"] for b in banks)
        anchor_sell = sells[len(sells) // 2]

    clean: list[dict[str, Any]] = []
    dropped: list[str] = []
    for b in banks:
        dev_pct = abs(b["sell"] - anchor_sell) / anchor_sell
        if b["code"] == "VCB" or dev_pct <= 0.010:
            clean.append(b)
        else:
            dropped.append(f"{b['name']} ({int(b['sell']):,}₫ · lệch {dev_pct * 100:.1f}%)")
    return clean, dropped


def get_multibank_usd_rates(force: bool = False) -> dict[str, Any]:
    global _MEM_CACHE
    now = time.time()
    if not force:
        with _CACHE_LOCK:
            if _MEM_CACHE and (now - _MEM_CACHE[0]) < CACHE_TTL_SEC:
                return _MEM_CACHE[1]

    vcb_item = _fetch_vcb_official()
    anchor_sell = vcb_item["sell"] if vcb_item else None

    raw_banks: list[dict[str, Any]] = [vcb_item] if vcb_item else []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for res in ex.map(_fetch_one_bank, VN_BANKS):
            if res:
                raw_banks.append(res)

    banks, dropped_stale = _filter_stale_outliers(raw_banks, anchor_sell=anchor_sell)

    if not banks:
        snap = db_store.macro_db.get_source_snapshot(STATE_KEY)
        stored = snap.get("data") if isinstance(snap, dict) else None
        if isinstance(stored, dict) and stored.get("banks"):
            return stored
        return {"available": False, "banks": [], "updated_at_vn": datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y")}

    best_buy = max(banks, key=lambda x: x["buy_transfer"])
    lowest_sell = min(banks, key=lambda x: x["sell"])
    highest_sell = max(banks, key=lambda x: x["sell"])

    payload = {
        "available": True,
        "updated_at_vn": datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y"),
        "count": len(banks),
        "banks": banks,
        "dropped_stale_banks": dropped_stale,
        "summary": {
            "best_buy_bank": best_buy["name"],
            "best_buy_rate": best_buy["buy_transfer"],
            "lowest_sell_bank": lowest_sell["name"],
            "lowest_sell_rate": lowest_sell["sell"],
            "highest_sell_bank": highest_sell["name"],
            "highest_sell_rate": highest_sell["sell"],
        },
    }
    with _CACHE_LOCK:
        _MEM_CACHE = (now, payload)
    try:
        db_store.macro_db.save_source_snapshot(
            STATE_KEY,
            payload,
            latest_date=datetime.now(VN_TZ).strftime("%Y-%m-%d"),
        )
    except Exception:
        pass
    return payload
