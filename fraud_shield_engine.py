"""
VĨ MÔ PULSE — Bộ não Liêm chính Doanh nghiệp & Radar Dự báo Sớm Rò rỉ Tin xấu
(Corporate Integrity Shield & Early Leak Detection Engine)

Triết lý cốt lõi (hoainguyen):
  1. TUYỆT ĐỐI TRÁNH XA doanh nghiệp có gian lận kinh doanh, hàng giả/kém chất lượng,
     thao túng, sai phạm pháp lý hoặc gian lận BCTC — bất kể chart hay định giá đẹp đến đâu.
  2. DỰ BÁO SỚM TRƯỚC KHI TIN XẤU LÊN BÁO: Quét dấu chân xả hàng bất thường của dòng tiền
     thông tin nội bộ (Abnormal Volume Dump, Stealth Distribution, Gap Down thanh khoản lớn,
     Gãy nền riêng lẻ ngược thị trường) để cảnh báo sớm cho nhà đầu tư.
  3. SỔ ĐEN CÁ NHÂN (Persistent Blacklist trên SQLite + Turso Cloud): Veto CẤM MUA xuyên suốt
     Hội tụ 3-in-1, Trading Ngắn hạn, Wyckoff và BCTC Pro.
"""

from __future__ import annotations

import email.utils
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from typing import Any

import db_store
from security_utils import build_pooled_session, get_logger, validate_ticker

logger = get_logger("fraud_shield")

VN_TZ = timezone(timedelta(hours=7))
BLACKLIST_STATE_KEY = "integrity_blacklist_v1"

_HTTP = build_pooled_session(pool_connections=8, pool_maxsize=16)
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8",
}

_NEWS_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_NEWS_LOCK = threading.Lock()
_NEWS_TTL_SEC = 900  # 15 minutes

_INTEGRITY_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_INTEGRITY_LOCK = threading.Lock()
_INTEGRITY_TTL_SEC = 300  # 5 minutes

# Default seed blacklist reflecting user's business-integrity rule (editable/removable anytime)
DEFAULT_BLACKLIST: list[dict[str, Any]] = [
    {
        "ticker": "PNJ",
        "category": "PRODUCT_FRAUD",
        "category_label": "Gian lận sản phẩm / Uy tín kinh doanh",
        "reason": "Quy tắc Liêm chính (hoainguyen): Tránh xa doanh nghiệp có nghi vấn chất lượng sản phẩm / gian lận kinh doanh — KHÔNG MUA.",
        "added_at_vn": "05/12/2026",
        "added_by": "hoainguyen",
    },
]

CATEGORY_LABELS: dict[str, str] = {
    "PRODUCT_FRAUD": "Gian lận sản phẩm / Hàng giả / Kém chất lượng",
    "LEGAL_INVESTIGATION": "Điều tra / Khởi tố / Thanh tra pháp lý",
    "MARKET_MANIPULATION": "Thao túng giá / Bán chui / Xử phạt UBCKNN",
    "ACCOUNTING_FRAUD": "Gian lận BCTC / Kiểm toán ngoại trừ / Trái phiếu",
    "INSIDER_EXODUS": "Lãnh đạo thoái vốn / Từ nhiệm bất thường",
    "BUSINESS_FRAUD": "Gian lận kinh doanh / Đạo đức lãnh đạo",
}

# Institutional Vietnamese Red-Flag Keyword Lexicon
FRAUD_RULES: list[dict[str, Any]] = [
    {
        "category": "PRODUCT_FRAUD",
        "severity": "CRITICAL",
        "penalty": 38,
        "keywords": [
            "hàng giả", "kém chất lượng", "lừa dối khách hàng", "giả mạo",
            "kim cương giả", "vàng giả", "gian lận thương mại", "đội lốt",
            "buôn lậu", "trốn thuế", "thu hồi sản phẩm", "nhái thương hiệu",
            "nghi vấn chất lượng", "sai phạm chất lượng", "lừa đảo khách hàng",
        ],
    },
    {
        "category": "LEGAL_INVESTIGATION",
        "severity": "CRITICAL",
        "penalty": 45,
        "keywords": [
            "khởi tố", "bắt tạm giam", "bị bắt", "khám xét", "cơ quan điều tra",
            "c03", "truy tố", "thanh tra chính phủ", "vi phạm pháp luật",
            "lừa đảo chiếm đoạt", "phá sản", "mất khả năng thanh toán",
        ],
    },
    {
        "category": "MARKET_MANIPULATION",
        "severity": "HIGH",
        "penalty": 35,
        "keywords": [
            "thao túng", "bán chui", "xử phạt ubc", "ubcknn xử phạt",
            "đình chỉ giao dịch", "hủy niêm yết", "đưa vào diện kiểm soát",
            "đưa vào diện cảnh báo", "vi phạm công bố thông tin", "làm giá cổ phiếu",
        ],
    },
    {
        "category": "ACCOUNTING_FRAUD",
        "severity": "HIGH",
        "penalty": 40,
        "keywords": [
            "ý kiến ngoại trừ", "từ chối đưa ra ý kiến", "sai sót trọng yếu",
            "chậm trả trái phiếu", "vỡ nợ trái phiếu", "lãi ảo", "rút ruột",
            "sân sau", "báo cáo tài chính sai lệch", "thổi phồng lợi nhuận",
        ],
    },
    {
        "category": "INSIDER_EXODUS",
        "severity": "MEDIUM",
        "penalty": 22,
        "keywords": [
            "bán toàn bộ cổ phiếu", "từ nhiệm đột ngột", "chủ tịch từ nhiệm",
            "tổng giám đốc từ nhiệm", "kế toán trưởng từ nhiệm", "thay đổi kiểm toán",
            "thoái sạch vốn", "xả hàng nội bộ",
        ],
    },
]


def _now_vn_str() -> str:
    return datetime.now(VN_TZ).strftime("%d/%m/%Y %H:%M")


def _fmt_ymd_vn(ymd: str) -> str:
    s = str(ymd or "").strip()
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}/{s[5:7]}/{s[0:4]}"
    return s


# =============================================================================
# 1. Persistent Integrity Blacklist (SQLite L1 + Turso Cloud L2)
# =============================================================================

def _load_blacklist_raw() -> list[dict[str, Any]]:
    snap = db_store.macro_db.get_source_snapshot(BLACKLIST_STATE_KEY)
    stored = snap.get("data") if isinstance(snap, dict) else None
    if isinstance(stored, dict) and isinstance(stored.get("items"), list):
        return list(stored["items"])
    # Initialize default seed once
    db_store.macro_db.save_source_snapshot(
        BLACKLIST_STATE_KEY,
        {"items": DEFAULT_BLACKLIST, "updated_at_vn": _now_vn_str()},
    )
    return list(DEFAULT_BLACKLIST)


def get_blacklist() -> list[dict[str, Any]]:
    items = _load_blacklist_raw()
    out: list[dict[str, Any]] = []
    for it in items:
        tk = str(it.get("ticker") or "").strip().upper()
        if not tk:
            continue
        cat = str(it.get("category") or "BUSINESS_FRAUD").strip().upper()
        out.append({
            "ticker": tk,
            "category": cat,
            "category_label": it.get("category_label") or CATEGORY_LABELS.get(cat, "Gian lận kinh doanh"),
            "reason": str(it.get("reason") or "Tránh xa theo quy tắc liêm chính.").strip(),
            "added_at_vn": str(it.get("added_at_vn") or _now_vn_str()),
            "added_by": str(it.get("added_by") or "hoainguyen"),
        })
    return out


def get_blacklist_map() -> dict[str, dict[str, Any]]:
    return {it["ticker"]: it for it in get_blacklist()}


def is_blacklisted(ticker: str) -> dict[str, Any] | None:
    tk = str(ticker or "").strip().upper()
    if not tk:
        return None
    return get_blacklist_map().get(tk)


def add_to_blacklist(ticker: str, reason: str, category: str = "BUSINESS_FRAUD") -> list[dict[str, Any]]:
    tk = validate_ticker(ticker)
    cat = (category or "BUSINESS_FRAUD").strip().upper()
    if cat not in CATEGORY_LABELS:
        cat = "BUSINESS_FRAUD"
    clean_reason = (reason or "").strip()[:320] or "Nghi vấn gian lận kinh doanh / rủi ro đạo đức — KHÔNG MUA."

    items = [it for it in get_blacklist() if it["ticker"] != tk]
    items.insert(0, {
        "ticker": tk,
        "category": cat,
        "category_label": CATEGORY_LABELS[cat],
        "reason": clean_reason,
        "added_at_vn": _now_vn_str(),
        "added_by": "hoainguyen",
    })
    db_store.macro_db.save_source_snapshot(
        BLACKLIST_STATE_KEY,
        {"items": items, "updated_at_vn": _now_vn_str()},
    )
    with _INTEGRITY_LOCK:
        _INTEGRITY_CACHE.pop(tk, None)
    return items


def remove_from_blacklist(ticker: str) -> list[dict[str, Any]]:
    tk = validate_ticker(ticker)
    items = [it for it in get_blacklist() if it["ticker"] != tk]
    db_store.macro_db.save_source_snapshot(
        BLACKLIST_STATE_KEY,
        {"items": items, "updated_at_vn": _now_vn_str()},
    )
    with _INTEGRITY_LOCK:
        _INTEGRITY_CACHE.pop(tk, None)
    return items


# =============================================================================
# 2. Layer 1 — Live News Fraud & Scandal Scanner
# =============================================================================

def scan_ticker_fraud_news(ticker: str, force: bool = False) -> dict[str, Any]:
    tk = validate_ticker(ticker)
    now = time.time()
    if not force:
        with _NEWS_LOCK:
            cached = _NEWS_CACHE.get(tk)
            if cached and (now - cached[0]) < _NEWS_TTL_SEC:
                return cached[1]

    query = urllib.parse.quote(f'"{tk}" (cổ phiếu OR chứng khoán OR doanh nghiệp)')
    url = f"https://news.google.com/rss/search?q={query}&hl=vi&gl=VN&ceid=VN:vi"

    hits: list[dict[str, Any]] = []
    total_checked = 0
    news_penalty = 0
    source_ok = False

    try:
        resp = _HTTP.get(url, headers=_HEADERS, timeout=4.5)
        if resp.status_code == 200 and resp.text:
            source_ok = True
            root = ET.fromstring(resp.text)
            items = root.findall(".//item")[:25]
            total_checked = len(items)
            seen_titles: set[str] = set()
            for item in items:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub_raw = (item.findtext("pubDate") or "").strip()
                if not title or title in seen_titles:
                    continue
                seen_titles.add(title)
                t_low = title.lower()

                # Ensure headline actually mentions the ticker token
                if tk.lower() not in t_low:
                    continue

                pub_vn = ""
                if pub_raw:
                    try:
                        dt = email.utils.parsedate_to_datetime(pub_raw).astimezone(VN_TZ)
                        pub_vn = dt.strftime("%d/%m/%Y")
                    except Exception:
                        pub_vn = ""

                matched_cats: list[str] = []
                matched_kws: list[str] = []
                max_sev = "LOW"
                hit_penalty = 0

                for rule in FRAUD_RULES:
                    kws = [kw for kw in rule["keywords"] if kw in t_low]
                    if kws:
                        matched_cats.append(rule["category"])
                        matched_kws.extend(kws)
                        hit_penalty = max(hit_penalty, rule["penalty"])
                        if rule["severity"] == "CRITICAL":
                            max_sev = "CRITICAL"
                        elif rule["severity"] == "HIGH" and max_sev != "CRITICAL":
                            max_sev = "HIGH"
                        elif max_sev == "LOW":
                            max_sev = rule["severity"]

                if matched_kws:
                    news_penalty = min(65, news_penalty + hit_penalty)
                    hits.append({
                        "title": title,
                        "link": link,
                        "date_vn": pub_vn,
                        "severity": max_sev,
                        "categories": matched_cats,
                        "category_label": CATEGORY_LABELS.get(matched_cats[0], "Cảnh báo rủi ro"),
                        "keywords": list(dict.fromkeys(matched_kws))[:4],
                    })
    except Exception as exc:
        logger.debug("News fraud scan fallback for %s: %s", tk, exc)

    res = {
        "ticker": tk,
        "source_ok": source_ok,
        "checked_count": total_checked,
        "hits": hits[:6],
        "hit_count": len(hits),
        "news_penalty": news_penalty,
    }
    with _NEWS_LOCK:
        _NEWS_CACHE[tk] = (now, res)
    return res


# =============================================================================
# 3. Layer 2 — Early Leak Radar (Abnormal Price-Volume Footprint BEFORE News)
# =============================================================================

def detect_early_leak_signals(
    ticker: str,
    bars: list[dict[str, Any]] | None = None,
    vni_bars: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Phát hiện dấu chân xả hàng bất thường của dòng tiền nội bộ TRƯỚC KHI tin xấu ra báo:
      1. ABNORMAL_DUMP: Vol >= 2.2x MA20 + giảm >= 2.5% + đóng cửa sát đáy (CLV <= 0.30).
      2. STEALTH_DISTRIBUTION: >= 3/7 phiên gần nhất Vol >= 1.35x MA20 nhưng nến đỏ.
      3. GAP_DOWN_VOLUME: Mở Gap giảm <= -2% kèm Vol >= 1.6x MA20 trong 5 phiên gần nhất.
      4. DIVERGENT_BREAKDOWN: Gãy MA20 & MA50 và giảm >= 5.5% trong 5 phiên ngược thị trường.
    """
    tk = validate_ticker(ticker)
    if bars is None:
        try:
            import wyckoff_engine
            bars = wyckoff_engine.fetch_ohlcv_vndirect(tk, days=100)
        except Exception:
            bars = []

    if not bars or len(bars) < 25:
        return {
            "ticker": tk,
            "available": False,
            "leak_score": 0,
            "leak_level": "NONE",
            "signals": [],
            "summary": "Chưa đủ dữ liệu nến để quét dấu chân rò rỉ.",
        }

    closes = [float(b.get("close") or 0) for b in bars]
    opens = [float(b.get("open") or b.get("close") or 0) for b in bars]
    highs = [float(b.get("high") or b.get("close") or 0) for b in bars]
    lows = [float(b.get("low") or b.get("close") or 0) for b in bars]
    vols = [float(b.get("volume") or 0) for b in bars]
    dates = [str(b.get("date") or "") for b in bars]

    n = len(bars)
    signals: list[dict[str, Any]] = []
    leak_score = 0

    def _vol_ma20(idx: int) -> float:
        start = max(0, idx - 20)
        window = vols[start:idx] if idx > start else vols[: idx + 1]
        return (sum(window) / len(window)) if window else 0.0

    # 1. ABNORMAL_DUMP in last 5 sessions
    dump_found = None
    for i in range(max(20, n - 5), n):
        vma = _vol_ma20(i)
        if vma <= 0 or closes[i - 1] <= 0:
            continue
        vol_ratio = vols[i] / vma
        chg_pct = ((closes[i] - closes[i - 1]) / closes[i - 1]) * 100.0
        rng = max(highs[i] - lows[i], 1e-9)
        clv = (closes[i] - lows[i]) / rng
        if vol_ratio >= 2.2 and chg_pct <= -2.5 and clv <= 0.32:
            dump_found = {
                "date_vn": _fmt_ymd_vn(dates[i]),
                "vol_ratio": round(vol_ratio, 2),
                "chg_pct": round(chg_pct, 2),
            }
    if dump_found:
        leak_score += 38
        signals.append({
            "code": "ABNORMAL_DUMP",
            "severity": "HIGH",
            "title": f"Xả hàng đột biến nghi rò rỉ tin ({dump_found['date_vn']})",
            "detail": (
                f"Phiên {dump_found['date_vn']} giảm {dump_found['chg_pct']}% kèm khối lượng gấp "
                f"{dump_found['vol_ratio']}x trung bình 20 phiên và đóng cửa sát đáy — dấu hiệu điển hình của dòng tiền nội bộ thoát hàng trước tin xấu."
            ),
        })

    # 2. STEALTH_DISTRIBUTION (>= 3 heavy red sessions in last 7)
    dist_days = 0
    for i in range(max(20, n - 7), n):
        vma = _vol_ma20(i)
        if vma <= 0 or closes[i - 1] <= 0:
            continue
        vol_ratio = vols[i] / vma
        chg_pct = ((closes[i] - closes[i - 1]) / closes[i - 1]) * 100.0
        if vol_ratio >= 1.35 and (chg_pct <= -0.8 or closes[i] < opens[i]):
            dist_days += 1
    if dist_days >= 3:
        leak_score += 25
        signals.append({
            "code": "STEALTH_DISTRIBUTION",
            "severity": "MEDIUM",
            "title": f"Phân phối âm thầm ({dist_days}/7 phiên gần nhất)",
            "detail": (
                f"Có {dist_days} phiên trong 7 phiên gần đây xuất hiện thanh khoản cao (>1.35x MA20) nhưng giá đóng cửa đỏ — "
                "tay to có thể đang ra hàng từ từ trước khi thông tin bất lợi được công bố."
            ),
        })

    # 3. GAP_DOWN_VOLUME in last 5 sessions
    gap_found = None
    for i in range(max(20, n - 5), n):
        vma = _vol_ma20(i)
        if vma <= 0 or closes[i - 1] <= 0:
            continue
        gap_pct = ((opens[i] - closes[i - 1]) / closes[i - 1]) * 100.0
        vol_ratio = vols[i] / vma
        if gap_pct <= -2.0 and vol_ratio >= 1.6:
            gap_found = {
                "date_vn": _fmt_ymd_vn(dates[i]),
                "gap_pct": round(gap_pct, 2),
                "vol_ratio": round(vol_ratio, 2),
            }
    if gap_found:
        leak_score += 25
        signals.append({
            "code": "GAP_DOWN_VOLUME",
            "severity": "HIGH",
            "title": f"Mở Gap giảm bất thường ({gap_found['date_vn']})",
            "detail": (
                f"Mở cửa giảm {gap_found['gap_pct']}% kèm khối lượng gấp {gap_found['vol_ratio']}x MA20 — "
                "dấu hiệu lực bán tháo ngay từ ATO do tin rò rỉ ngoài giờ."
            ),
        })

    # 4. DIVERGENT_BREAKDOWN (breaks MA20 & MA50, drops >= 5.5% in 5d while VNI is steady)
    ma20 = sum(closes[-20:]) / 20.0
    ma50 = sum(closes[-50:]) / 50.0 if n >= 50 else ma20
    ret_5d = ((closes[-1] - closes[-6]) / closes[-6]) * 100.0 if n >= 6 and closes[-6] > 0 else 0.0
    vni_5d = 0.0
    if vni_bars and len(vni_bars) >= 6:
        vc_now = float(vni_bars[-1].get("close") or 0)
        vc_prev = float(vni_bars[-6].get("close") or 0)
        if vc_prev > 0:
            vni_5d = ((vc_now - vc_prev) / vc_prev) * 100.0
    rel_div = ret_5d - vni_5d
    if closes[-1] < ma20 and closes[-1] < ma50 and ret_5d <= -5.5 and rel_div <= -4.5:
        leak_score += 22
        signals.append({
            "code": "DIVERGENT_BREAKDOWN",
            "severity": "MEDIUM",
            "title": f"Gãy nền riêng lẻ ({ret_5d:.1f}% trong 5 phiên)",
            "detail": (
                f"Cổ phiếu rơi {ret_5d:.1f}% (yếu hơn VN-Index {rel_div:.1f}%), xuyên thủng cả MA20 & MA50 — "
                "cảnh báo rủi ro nội tại riêng của doanh nghiệp chưa phản ánh lên mặt báo."
            ),
        })

    leak_score = min(100, leak_score)
    if leak_score >= 55:
        leak_level = "HIGH_LEAK_RISK"
        summary = "🚨 CẢNH BÁO SỚM RÒ RỈ TIN XẤU: Dòng tiền nội bộ có dấu hiệu xả hàng bất thường — TUYỆT ĐỐI KHÔNG BẮT ĐÁY!"
    elif leak_score >= 25:
        leak_level = "EARLY_WARNING"
        summary = "⚠️ Dấu hiệu bán bất thường sớm: Cần kiểm tra tin đồn/nội bộ trước khi giải ngân."
    else:
        leak_level = "NONE"
        summary = "Chưa ghi nhận dấu chân xả hàng nội bộ bất thường trong 7 phiên gần nhất."

    return {
        "ticker": tk,
        "available": True,
        "leak_score": leak_score,
        "leak_level": leak_level,
        "signals": signals,
        "ret_5d_pct": round(ret_5d, 2),
        "latest_date_vn": _fmt_ymd_vn(dates[-1]) if dates else "",
        "summary": summary,
    }


# =============================================================================
# 4. Unified 3-Layer Corporate Integrity Assessment
# =============================================================================

def analyze_corporate_integrity(
    ticker: str,
    bctc_forensics: dict[str, Any] | None = None,
    bars: list[dict[str, Any]] | None = None,
    vni_bars: list[dict[str, Any]] | None = None,
    fetch_news: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    tk = validate_ticker(ticker)
    now = time.time()

    # Check blacklist first (always live, never stale)
    bl_entry = is_blacklisted(tk)

    if not force and bars is None and bctc_forensics is None:
        with _INTEGRITY_LOCK:
            cached = _INTEGRITY_CACHE.get(tk)
            if cached and (now - cached[0]) < _INTEGRITY_TTL_SEC:
                # Refresh blacklist flag dynamically in case user just toggled it
                out = dict(cached[1])
                if bool(out.get("blacklisted")) == bool(bl_entry):
                    return out

    news = scan_ticker_fraud_news(tk, force=force) if fetch_news else {
        "ticker": tk, "source_ok": False, "checked_count": 0, "hits": [], "hit_count": 0, "news_penalty": 0
    }
    leak = detect_early_leak_signals(tk, bars=bars, vni_bars=vni_bars)

    # Layer 3: BCTC Forensic penalty (if provided)
    bctc_flags: list[str] = []
    bctc_penalty = 0
    if isinstance(bctc_forensics, dict):
        if bctc_forensics.get("beneish_flag"):
            bctc_penalty += 25
            bctc_flags.append("Beneish M-Score > -1.78 (nghi vấn thao túng lợi nhuận)")
        if bctc_forensics.get("audit_qualified"):
            bctc_penalty += 30
            bctc_flags.append("Kiểm toán có ý kiến ngoại trừ / nhấn mạnh trọng yếu")
        if bctc_forensics.get("window_dressing"):
            bctc_penalty += 15
            bctc_flags.append("Lãi suất tiền gửi quá thấp — nghi vấn 'làm đẹp' số dư tiền mặt")
        if bctc_forensics.get("one_off_dominant"):
            bctc_penalty += 15
            bctc_flags.append("Lợi nhuận chủ yếu đến từ bán tài sản / thu nhập bất thường")

    score = 100
    if bl_entry:
        score = 0
    else:
        score = max(0, 100 - int(news.get("news_penalty") or 0) - int(round((leak.get("leak_score") or 0) * 0.7)) - bctc_penalty)

    if bl_entry:
        verdict_code = "VETO_BLACKLIST"
        verdict_label = "🚫 CẤM MUA — SỔ ĐEN LIÊM CHÍNH"
        tone = "bad"
        veto_buy = True
        action_note = bl_entry["reason"]
    elif score < 50 or leak.get("leak_level") == "HIGH_LEAK_RISK" or (news.get("news_penalty") or 0) >= 35:
        verdict_code = "DANGER"
        verdict_label = "🚨 CẢNH BÁO ĐỎ — TRÁNH XA / NGHI RÒ RỈ"
        tone = "bad"
        veto_buy = True
        action_note = (
            "Phát hiện rủi ro gian lận kinh doanh hoặc dấu hiệu rò rỉ tin xấu trước khi lên báo. "
            "Bộ não Liêm chính KÍCH HOẠT VETO — KHÔNG MUA!"
        )
    elif score < 78 or leak.get("leak_level") == "EARLY_WARNING" or (news.get("hit_count") or 0) > 0:
        verdict_code = "WATCH"
        verdict_label = "⚠️ THẬN TRỌNG — CÓ TÍN HIỆU BẤT THƯỜNG"
        tone = "warn"
        veto_buy = False
        action_note = "Có tín hiệu bán bất thường hoặc tin tức nhạy cảm — theo dõi kỹ, không mua đuổi."
    else:
        verdict_code = "SAFE"
        verdict_label = "✅ LIÊM CHÍNH SẠCH — CHƯA THẤY RÒ RỈ"
        tone = "good"
        veto_buy = False
        action_note = "Không nằm trong Sổ đen, chưa thấy tin gian lận hay dấu hiệu xả hàng nội bộ bất thường."

    result = {
        "ticker": tk,
        "updated_at_vn": _now_vn_str(),
        "integrity_score": score,
        "verdict_code": verdict_code,
        "verdict_label": verdict_label,
        "tone": tone,
        "veto_buy": veto_buy,
        "action_note": action_note,
        "blacklisted": bool(bl_entry),
        "blacklist_entry": bl_entry,
        "news_scan": news,
        "early_leak": leak,
        "bctc_flags": bctc_flags,
    }
    if bars is None and bctc_forensics is None:
        with _INTEGRITY_LOCK:
            _INTEGRITY_CACHE[tk] = (now, result)
    return result


def scan_watchlist_early_leaks(tickers: list[str], max_tickers: int = 12) -> list[dict[str, Any]]:
    """Quét nhanh song song Radar Rò rỉ + Sổ đen cho danh sách mã theo dõi."""
    clean_tks: list[str] = []
    for t in tickers:
        try:
            tk = validate_ticker(t)
            if tk not in clean_tks:
                clean_tks.append(tk)
        except Exception:
            continue
    clean_tks = clean_tks[:max_tickers]
    if not clean_tks:
        return []

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(analyze_corporate_integrity, tk, None, None, None, False, False): tk for tk in clean_tks}
        for fut in as_completed(futs):
            try:
                results.append(fut.result())
            except Exception as exc:
                logger.debug("Watchlist integrity scan error for %s: %s", futs[fut], exc)

    # Sort: VETO_BLACKLIST & DANGER first, then WATCH, then SAFE
    order = {"VETO_BLACKLIST": 0, "DANGER": 1, "WATCH": 2, "SAFE": 3}
    results.sort(key=lambda r: (order.get(r.get("verdict_code", "SAFE"), 3), r.get("integrity_score", 100)))
    return results
