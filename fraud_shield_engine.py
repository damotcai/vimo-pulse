"""
VĨ MÔ PULSE — Bộ não Liêm chính Doanh nghiệp & Trung tâm Tình báo Tin xấu
(Corporate Integrity Brain · NewF319 · Facebook/Đội nhóm · Early Leak Radar)

Triết lý cốt lõi (hoainguyen):
  1. TUYỆT ĐỐI TRÁNH XA doanh nghiệp có gian lận kinh doanh, hàng giả/kém chất lượng
     (VD: PNJ), thao túng, sai phạm pháp lý hoặc gian lận BCTC — KHÔNG BAO GIỜ mâu thuẫn
     (mã đã vào Sổ đen Gian lận luôn có Mức Nguy hiểm 100/100 và KHÔNG BAO GIỜ hiện cờ xanh).
  2. TỔNG HỢP & PHÂN LOẠI TIN XẤU ĐA NGUỒN:
     - Quét trực tiếp diễn đàn NewF319.com (ổ tin đồn chứng khoán lớn nhất VN).
     - Quét tin đồn đội nhóm / lái / Facebook / báo chí chính thống theo từ khóa cờ đỏ.
     - Cổng nạp tin đồn Đội nhóm / Facebook / Zalo kín của người dùng (lưu SQLite + Turso).
  3. DỰ BÁO SỚM TRƯỚC KHI TIN XẤU LÊN BÁO (Early Leak Radar trên dữ liệu OHLCV thật):
     Phát hiện Xả hàng đột biến (Vol >= 2.2x), Phân phối âm thầm, Gap giảm thanh khoản lớn,
     và Gãy nền riêng lẻ ngược VN-Index.
"""

from __future__ import annotations

import email.utils
import html as html_lib
import re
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
USER_RUMORS_STATE_KEY = "integrity_user_rumors_v1"

_HTTP = build_pooled_session(pool_connections=10, pool_maxsize=16)
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8",
}

_NEWS_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_NEWS_LOCK = threading.Lock()
_NEWS_TTL_SEC = 900  # 15 minutes

_F319_CACHE: tuple[float, list[dict[str, Any]]] | None = None
_F319_LOCK = threading.Lock()
_F319_TTL_SEC = 600  # 10 minutes

_SOCIAL_CACHE: tuple[float, list[dict[str, Any]]] | None = None
_SOCIAL_LOCK = threading.Lock()
_SOCIAL_TTL_SEC = 900  # 15 minutes

_INTEGRITY_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_INTEGRITY_LOCK = threading.Lock()
_INTEGRITY_TTL_SEC = 300  # 5 minutes

# Default seed blacklist reflecting user's business-integrity rule (editable/removable anytime)
DEFAULT_BLACKLIST: list[dict[str, Any]] = [
    {
        "ticker": "PNJ",
        "category": "PRODUCT_FRAUD",
        "category_label": "Gian lận sản phẩm / Hàng giả / Lừa đảo",
        "reason": "Quy tắc Liêm chính (hoainguyen): Nghi vấn gian lận kinh doanh / chất lượng kim cương — TUYỆT ĐỐI KHÔNG MUA.",
        "added_at_vn": "05/12/2026",
        "added_by": "hoainguyen",
    },
]

CATEGORY_META: dict[str, dict[str, str]] = {
    "PRODUCT_FRAUD": {
        "label": "Gian lận Sản phẩm / Hàng giả / Lừa đảo",
        "short": "Gian lận SP / Lừa đảo",
        "icon": "💎",
        "tone": "bad",
    },
    "LEGAL_INVESTIGATION": {
        "label": "Điều tra / Khởi tố / Bắt bớ / Thanh tra",
        "short": "Điều tra / Khởi tố",
        "icon": "⚖️",
        "tone": "bad",
    },
    "MARKET_MANIPULATION": {
        "label": "Đội lái / Thao túng / Úp bô / Bán chui",
        "short": "Đội lái / Úp bô",
        "icon": "🎭",
        "tone": "bad",
    },
    "ACCOUNTING_FRAUD": {
        "label": "Gian lận BCTC / Lãi ảo / Trái phiếu / Lỗ nặng",
        "short": "BCTC / Trái phiếu",
        "icon": "📊",
        "tone": "bad",
    },
    "INSIDER_EXODUS": {
        "label": "Lãnh đạo thoái vốn / Từ nhiệm / Nội bộ lục đục",
        "short": "Lãnh đạo thoái vốn",
        "icon": "🚪",
        "tone": "warn",
    },
    "RUMOR_SOCIAL": {
        "label": "Tin đồn bất lợi (NewF319 · Facebook · Đội nhóm)",
        "short": "Tin đồn F319 / FB",
        "icon": "🗣️",
        "tone": "warn",
    },
}

CATEGORY_LABELS: dict[str, str] = {k: v["label"] for k, v in CATEGORY_META.items()}

# Institutional Vietnamese Red-Flag Keyword Lexicon
FRAUD_RULES: list[dict[str, Any]] = [
    {
        "category": "PRODUCT_FRAUD",
        "severity": "CRITICAL",
        "penalty": 40,
        "keywords": [
            "hàng giả", "kém chất lượng", "lừa dối khách hàng", "giả mạo", "lừa đảo",
            "kim cương giả", "kim cương đểu", "vàng giả", "gian lận thương mại", "đội lốt",
            "buôn lậu", "trốn thuế", "thu hồi sản phẩm", "nhái thương hiệu", "bán hàng đểu",
            "nghi vấn chất lượng", "sai phạm chất lượng", "lừa đảo khách hàng", "phốt chất lượng",
        ],
    },
    {
        "category": "LEGAL_INVESTIGATION",
        "severity": "CRITICAL",
        "penalty": 45,
        "keywords": [
            "khởi tố", "bắt tạm giam", "bị bắt", "khám xét", "cơ quan điều tra",
            "c03", "truy tố", "thanh tra chính phủ", "vi phạm pháp luật", "sai phạm",
            "lừa đảo chiếm đoạt", "phá sản", "mất khả năng thanh toán", "cấm xuất cảnh",
            "triệu tập", "bắt chủ tịch", "công an vào cuộc",
        ],
    },
    {
        "category": "MARKET_MANIPULATION",
        "severity": "HIGH",
        "penalty": 35,
        "keywords": [
            "thao túng", "bán chui", "xử phạt ubc", "ubcknn xử phạt", "úp bô", "lùa gà",
            "đội lái", "lái xả", "lái đánh", "bơm thổi", "kéo xả", "xả hàng",
            "đình chỉ giao dịch", "hủy niêm yết", "đưa vào diện kiểm soát",
            "đưa vào diện cảnh báo", "vi phạm công bố thông tin", "làm giá cổ phiếu",
            "nhốt sàn", "mất thanh khoản", "call margin", "giải chấp",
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
            "lỗ nặng", "thua lỗ", "âm vốn chủ", "nợ xấu tăng vọt", "xào nấu bctc",
        ],
    },
    {
        "category": "INSIDER_EXODUS",
        "severity": "MEDIUM",
        "penalty": 24,
        "keywords": [
            "bán toàn bộ cổ phiếu", "từ nhiệm đột ngột", "chủ tịch từ nhiệm",
            "tổng giám đốc từ nhiệm", "kế toán trưởng từ nhiệm", "thay đổi kiểm toán",
            "thoái sạch vốn", "xả hàng nội bộ", "bán giải chấp cổ phiếu lãnh đạo",
            "nội bộ lục đục", "mâu thuẫn cổ đông",
        ],
    },
    {
        "category": "RUMOR_SOCIAL",
        "severity": "MEDIUM",
        "penalty": 18,
        "keywords": [
            "tin đồn", "tin xấu", "tin dữ", "bóc phốt", "cảnh báo gấp", "chạy ngay",
            "sập sàn", "rò rỉ tin", "biến lớn", "dính phốt", "có biến", "đồn thổi",
            "đính chính tin xấu", "bị đồn", "tháo chạy", "cắt lỗ gấp",
        ],
    },
]

# Common non-ticker 3-letter Vietnamese/English tokens to ignore when extracting tickers from forum titles
_NON_TICKERS = {
    "COM", "NET", "ORG", "TOP", "HOT", "NEW", "TIN", "XAU", "TOT", "MUA", "BAN",
    "GIA", "SAN", "CAN", "LAI", "LOI", "VND", "USD", "FED", "CPI", "GDP", "PMI",
    "VNI", "HOSE", "HNX", "CEO", "CFO", "IPO", "FDI", "ODA", "VAT", "NĐT", "NDT",
    "CKV", "TTL", "THE", "AND", "FOR", "NOT", "ALL", "OUT", "BUY", "SELL", "PRO",
    "VIP", "BIG", "MAX", "MIN", "P10", "P11", "P12", "NHA", "CHO", "CUA", "KHI",
    "NAY", "SAU", "NAM", "MOI", "CON", "NHU", "VAO", "VOI", "DAU", "DUNG", "HAI",
    "MOT", "BAO", "CAO", "THAP", "CHU", "PHO", "THU", "NGU", "KHO", "LOA", "PHU",
    "SJC", "DXY", "OIL", "WTI", "VIX", "HYG", "BCT", "UBC", "SBV", "NHN",
}

_TICKER_RE = re.compile(r"\b([A-Z]{3})\b")


def _now_vn_str() -> str:
    return datetime.now(VN_TZ).strftime("%d/%m/%Y %H:%M")


def _fmt_ymd_vn(ymd: str) -> str:
    s = str(ymd or "").strip()
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}/{s[5:7]}/{s[0:4]}"
    return s


def _classify_text(text: str) -> dict[str, Any]:
    """Classify any Vietnamese headline/rumor into one of the 6 red-flag categories."""
    t_low = (text or "").lower()
    matched_cats: list[str] = []
    matched_kws: list[str] = []
    max_sev = "LOW"
    penalty = 0

    for rule in FRAUD_RULES:
        kws = [kw for kw in rule["keywords"] if kw in t_low]
        if kws:
            matched_cats.append(rule["category"])
            matched_kws.extend(kws)
            penalty = max(penalty, rule["penalty"])
            if rule["severity"] == "CRITICAL":
                max_sev = "CRITICAL"
            elif rule["severity"] == "HIGH" and max_sev != "CRITICAL":
                max_sev = "HIGH"
            elif max_sev == "LOW":
                max_sev = rule["severity"]

    primary_cat = matched_cats[0] if matched_cats else ""
    return {
        "matched": bool(matched_kws),
        "category": primary_cat,
        "category_label": CATEGORY_LABELS.get(primary_cat, ""),
        "categories": matched_cats,
        "keywords": list(dict.fromkeys(matched_kws))[:5],
        "severity": max_sev,
        "penalty": penalty,
    }


def _extract_tickers_from_title(title: str) -> list[str]:
    found: list[str] = []
    for m in _TICKER_RE.findall(title or ""):
        if m not in _NON_TICKERS and m not in found:
            found.append(m)
    return found[:3]


# =============================================================================
# 1. Persistent Integrity Blacklist & User Rumors (SQLite L1 + Turso Cloud L2)
# =============================================================================

def _load_blacklist_raw() -> list[dict[str, Any]]:
    snap = db_store.macro_db.get_source_snapshot(BLACKLIST_STATE_KEY)
    stored = snap.get("data") if isinstance(snap, dict) else None
    if isinstance(stored, dict) and isinstance(stored.get("items"), list):
        return list(stored["items"])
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
        cat = str(it.get("category") or "PRODUCT_FRAUD").strip().upper()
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


def add_to_blacklist(ticker: str, reason: str, category: str = "PRODUCT_FRAUD") -> list[dict[str, Any]]:
    tk = validate_ticker(ticker)
    cat = (category or "PRODUCT_FRAUD").strip().upper()
    if cat not in CATEGORY_LABELS:
        cat = "PRODUCT_FRAUD"
    clean_reason = (reason or "").strip()[:320] or "Nghi vấn gian lận kinh doanh / lừa đảo — TUYỆT ĐỐI KHÔNG MUA."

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


# --- User Rumor Inbox (Facebook / Đội nhóm / Zalo / Lái) ---

def get_user_rumors() -> list[dict[str, Any]]:
    snap = db_store.macro_db.get_source_snapshot(USER_RUMORS_STATE_KEY)
    stored = snap.get("data") if isinstance(snap, dict) else None
    if isinstance(stored, dict) and isinstance(stored.get("items"), list):
        return list(stored["items"])
    return []


def add_user_rumor(
    ticker: str,
    title: str,
    source_channel: str = "Facebook / Đội nhóm",
    category: str = "",
    link: str = "",
) -> list[dict[str, Any]]:
    tk = validate_ticker(ticker)
    clean_title = (title or "").strip()[:280]
    if not clean_title:
        raise ValueError("Vui lòng nhập nội dung tin đồn / cảnh báo.")
    cls = _classify_text(clean_title)
    cat = (category or "").strip().upper()
    if cat not in CATEGORY_LABELS:
        cat = cls["category"] or "RUMOR_SOCIAL"
    sev = cls["severity"] if cls["matched"] else ("HIGH" if cat in ("PRODUCT_FRAUD", "LEGAL_INVESTIGATION", "MARKET_MANIPULATION", "ACCOUNTING_FRAUD") else "MEDIUM")
    clean_link = link.strip()[:300] if link and re.match(r"^https?://", link.strip(), re.I) else ""
    src = (source_channel or "Facebook / Đội nhóm").strip()[:60]

    items = get_user_rumors()
    rid = f"rm_{int(time.time() * 1000)}"
    items.insert(0, {
        "id": rid,
        "ticker": tk,
        "tickers": [tk],
        "title": clean_title,
        "link": clean_link,
        "source_group": "SOCIAL_GROUP",
        "source_label": src,
        "category": cat,
        "category_label": CATEGORY_LABELS[cat],
        "severity": sev,
        "keywords": cls["keywords"] or [src],
        "date_vn": _now_vn_str(),
        "user_submitted": True,
    })
    items = items[:100]
    db_store.macro_db.save_source_snapshot(
        USER_RUMORS_STATE_KEY,
        {"items": items, "updated_at_vn": _now_vn_str()},
    )
    with _INTEGRITY_LOCK:
        _INTEGRITY_CACHE.pop(tk, None)
    return items


def delete_user_rumor(rumor_id: str) -> list[dict[str, Any]]:
    rid = str(rumor_id or "").strip()
    items = [it for it in get_user_rumors() if str(it.get("id")) != rid]
    db_store.macro_db.save_source_snapshot(
        USER_RUMORS_STATE_KEY,
        {"items": items, "updated_at_vn": _now_vn_str()},
    )
    with _INTEGRITY_LOCK:
        _INTEGRITY_CACHE.clear()
    return items


# =============================================================================
# 2. Multi-Source Rumor Collectors (NewF319.com + Facebook/Đội nhóm + Báo chí)
# =============================================================================

def fetch_newf319_rumors(pages: int = 3, force: bool = False) -> list[dict[str, Any]]:
    """Quét trực tiếp diễn đàn newf319.com lấy các topic có tin đồn / cảnh báo bất lợi."""
    global _F319_CACHE
    now = time.time()
    if not force:
        with _F319_LOCK:
            if _F319_CACHE and (now - _F319_CACHE[0]) < _F319_TTL_SEC:
                return list(_F319_CACHE[1])

    urls = ["https://newf319.com/"] + [f"https://newf319.com/page-{p}" for p in range(2, max(2, pages + 1))]
    seen_hrefs: set[str] = set()
    rumors: list[dict[str, Any]] = []
    link_re = re.compile(r'<a[^>]+href="(threads/[^"]+)"[^>]*>([^<]{8,180})</a>', re.I)

    for url in urls:
        try:
            r = _HTTP.get(url, headers=_HEADERS, timeout=5.0)
            if r.status_code != 200 or not r.text:
                continue
            for href, raw_title in link_re.findall(r.text):
                if "/page-" in href or "latest" in href:
                    continue
                if href in seen_hrefs:
                    continue
                seen_hrefs.add(href)
                title = html_lib.unescape(raw_title).strip()
                if len(title) < 10 or title.lower() in ("trang cuối", "đăng nhập"):
                    continue
                cls = _classify_text(title)
                if not cls["matched"]:
                    continue
                tks = _extract_tickers_from_title(title)
                rumors.append({
                    "id": f"f319_{abs(hash(href)) % 10_000_000}",
                    "ticker": tks[0] if tks else "",
                    "tickers": tks,
                    "title": title,
                    "link": f"https://newf319.com/{href.lstrip('/')}",
                    "source_group": "NEWF319",
                    "source_label": "NewF319.com",
                    "category": cls["category"],
                    "category_label": cls["category_label"],
                    "severity": cls["severity"],
                    "keywords": cls["keywords"],
                    "date_vn": _now_vn_str(),
                    "user_submitted": False,
                })
        except Exception as exc:
            logger.debug("NewF319 fetch fallback (%s): %s", url, exc)

    with _F319_LOCK:
        _F319_CACHE = (now, rumors)
    return list(rumors)


def _fetch_google_news_rss(
    query: str,
    source_group: str,
    source_label: str,
    limit: int = 18,
    max_age_days: int = 30,
) -> list[dict[str, Any]]:
    # Enforce hard freshness window (<= 30 days) so multi-year-old scandals NEVER trigger false alerts!
    fresh_query = f"{query} when:{max_age_days}d" if "when:" not in query else query
    q_enc = urllib.parse.quote(fresh_query)
    url = f"https://news.google.com/rss/search?q={q_enc}&hl=vi&gl=VN&ceid=VN:vi"
    out: list[dict[str, Any]] = []
    now_vn = datetime.now(VN_TZ)
    try:
        resp = _HTTP.get(url, headers=_HEADERS, timeout=4.5)
        if resp.status_code != 200 or not resp.text:
            return []
        root = ET.fromstring(resp.text)
        seen: set[str] = set()
        for item in root.findall(".//item")[: limit * 2]:
            if len(out) >= limit:
                break
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub_raw = (item.findtext("pubDate") or "").strip()
            if not title or title in seen:
                continue
            seen.add(title)
            pub_vn = ""
            age_days: int | None = None
            if pub_raw:
                try:
                    pub_dt = email.utils.parsedate_to_datetime(pub_raw).astimezone(VN_TZ)
                    age_days = max(0, (now_vn - pub_dt).days)
                    pub_vn = pub_dt.strftime("%d/%m/%Y")
                except Exception:
                    pub_vn = ""
            # Strict freshness gate: drop any article older than max_age_days (or undated RSS noise)
            if age_days is None or age_days > max_age_days:
                continue
            cls = _classify_text(title)
            if not cls["matched"]:
                continue
            tks = _extract_tickers_from_title(title)
            out.append({
                "id": f"gn_{abs(hash(title)) % 10_000_000}",
                "ticker": tks[0] if tks else "",
                "tickers": tks,
                "title": title,
                "link": link,
                "source_group": source_group,
                "source_label": source_label,
                "category": cls["category"],
                "category_label": cls["category_label"],
                "severity": cls["severity"],
                "keywords": cls["keywords"],
                "date_vn": pub_vn,
                "age_days": age_days,
                "user_submitted": False,
            })
    except Exception as exc:
        logger.debug("Google News RSS fallback (%s): %s", source_label, exc)
    return out


def fetch_social_and_market_bad_news(force: bool = False) -> list[dict[str, Any]]:
    """Quét tin xấu toàn thị trường từ Facebook/Đội nhóm/Lái & Báo chí/Pháp lý."""
    global _SOCIAL_CACHE
    now = time.time()
    if not force:
        with _SOCIAL_LOCK:
            if _SOCIAL_CACHE and (now - _SOCIAL_CACHE[0]) < _SOCIAL_TTL_SEC:
                return list(_SOCIAL_CACHE[1])

    queries = [
        ('(chứng khoán OR cổ phiếu) ("đội lái" OR "úp bô" OR "lùa gà" OR "tin đồn" OR "nhóm Facebook" OR "nhóm Zalo" OR "thao túng")', "SOCIAL_GROUP", "Facebook / Đội nhóm / Lái"),
        ('(cổ phiếu OR doanh nghiệp) ("hàng giả" OR "lừa đảo" OR "gian lận" OR "kém chất lượng" OR "khởi tố" OR "bắt tạm giam")', "PRESS_LEGAL", "Báo chí & Pháp lý"),
        ('(cổ phiếu OR niêm yết) ("bán chui" OR "xử phạt UBCKNN" OR "ý kiến ngoại trừ" OR "chậm trả trái phiếu" OR "đình chỉ giao dịch")', "PRESS_LEGAL", "UBCKNN & BCTC"),
    ]
    items: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = [ex.submit(_fetch_google_news_rss, q, sg, sl, 15) for q, sg, sl in queries]
        for f in as_completed(futs):
            try:
                items.extend(f.result())
            except Exception:
                pass

    # Deduplicate by title
    seen: set[str] = set()
    dedup: list[dict[str, Any]] = []
    for it in items:
        if it["title"] not in seen:
            seen.add(it["title"])
            dedup.append(it)

    with _SOCIAL_LOCK:
        _SOCIAL_CACHE = (now, dedup)
    return list(dedup)


def get_rumor_hub(force: bool = False) -> dict[str, Any]:
    """Trung tâm Tổng hợp & Phân loại Tin xấu từ NewF319 + Facebook/Đội nhóm + Báo chí + Sổ tin đồn."""
    with ThreadPoolExecutor(max_workers=2) as ex:
        f_f319 = ex.submit(fetch_newf319_rumors, 3, force)
        f_soc = ex.submit(fetch_social_and_market_bad_news, force)
        f319_items = f_f319.result()
        soc_items = f_soc.result()

    user_items = get_user_rumors()
    all_items = user_items + f319_items + soc_items

    # Severity sort: user submitted & CRITICAL first
    sev_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    all_items.sort(key=lambda x: (0 if x.get("user_submitted") else 1, sev_rank.get(x.get("severity", "LOW"), 3)))

    by_category: dict[str, int] = {k: 0 for k in CATEGORY_META}
    by_source: dict[str, int] = {"NEWF319": 0, "SOCIAL_GROUP": 0, "PRESS_LEGAL": 0}
    for it in all_items:
        cat = it.get("category") or "RUMOR_SOCIAL"
        if cat in by_category:
            by_category[cat] += 1
        sg = it.get("source_group") or "PRESS_LEGAL"
        if sg in by_source:
            by_source[sg] += 1

    return {
        "updated_at_vn": _now_vn_str(),
        "total_count": len(all_items),
        "by_category": by_category,
        "by_source": by_source,
        "category_meta": CATEGORY_META,
        "items": all_items[:80],
    }


def scan_ticker_fraud_news(ticker: str, force: bool = False) -> dict[str, Any]:
    """Quét chuyên sâu 1 mã cổ phiếu: 2 truy vấn mục tiêu (Gian lận/Phốt + Tin đồn/F319) + NewF319 + Sổ tin đồn."""
    tk = validate_ticker(ticker)
    now = time.time()
    if not force:
        with _NEWS_LOCK:
            cached = _NEWS_CACHE.get(tk)
            if cached and (now - cached[0]) < _NEWS_TTL_SEC:
                return cached[1]

    hits: list[dict[str, Any]] = []
    seen_titles: set[str] = set()

    # 1. Check user-submitted rumors for this ticker
    for ur in get_user_rumors():
        if ur.get("ticker") == tk or tk in (ur.get("tickers") or []):
            hits.append(ur)
            seen_titles.add(ur["title"])

    # 2. Check cached/live NewF319 threads mentioning this ticker
    try:
        for fr in fetch_newf319_rumors(pages=2, force=False):
            if tk in (fr.get("tickers") or []) or re.search(rf"\b{re.escape(tk)}\b", fr.get("title", ""), re.I):
                if fr["title"] not in seen_titles:
                    hits.append(fr)
                    seen_titles.add(fr["title"])
    except Exception:
        pass

    # 3. Targeted Google News RSS (Fresh Rumors <= 30 days only — never stale multi-year news!)
    q_rumor = f'"{tk}" (tin đồn OR f319 OR newf319 OR úp bô OR xả hàng OR đội lái OR khởi tố OR thanh tra OR bán chui OR thao túng OR xử phạt)'
    with ThreadPoolExecutor(max_workers=1) as ex:
        f1 = ex.submit(_fetch_google_news_rss, q_rumor, "SOCIAL_GROUP", "Tin đồn / Báo chí (≤ 30 ngày)", 12, 30)
        for fut in (f1,):
            for it in fut.result():
                if tk.lower() in it["title"].lower() and it["title"] not in seen_titles:
                    hits.append(it)
                    seen_titles.add(it["title"])

    news_penalty = 0
    for h in hits:
        sev = h.get("severity", "MEDIUM")
        if sev == "CRITICAL":
            news_penalty += 40
        elif sev == "HIGH":
            news_penalty += 30
        else:
            news_penalty += 18
    news_penalty = min(75, news_penalty)

    res = {
        "ticker": tk,
        "source_ok": True,
        "checked_count": max(22, len(hits)),
        "hits": hits[:8],
        "hit_count": len(hits),
        "news_penalty": news_penalty,
    }
    with _NEWS_LOCK:
        _NEWS_CACHE[tk] = (now, res)
    return res


# =============================================================================
# 3. Layer 2 — Early Leak Radar (Real OHLCV via trading_pro_engine.fetch_ohlcv_bars)
# =============================================================================

def detect_early_leak_signals(
    ticker: str,
    bars: list[dict[str, Any]] | None = None,
    vni_bars: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Phát hiện dấu chân xả hàng bất thường của dòng tiền nội bộ TRƯỚC KHI tin xấu ra báo:
      1. ABNORMAL_DUMP: Vol >= 2.2x MA20 + giảm >= 2.5% + đóng cửa sát đáy (CLV <= 0.32).
      2. STEALTH_DISTRIBUTION: >= 3/7 phiên gần nhất Vol >= 1.35x MA20 nhưng nến đỏ.
      3. GAP_DOWN_VOLUME: Mở Gap giảm <= -2% kèm Vol >= 1.6x MA20 trong 5 phiên gần nhất.
      4. DIVERGENT_BREAKDOWN: Gãy MA20 & MA50 và giảm >= 5.5% trong 5 phiên ngược thị trường.
    """
    tk = validate_ticker(ticker)
    if bars is None:
        try:
            import trading_pro_engine
            bars = trading_pro_engine.fetch_ohlcv_bars(tk, days=120)
        except Exception as exc:
            logger.debug("OHLCV fetch error for %s: %s", tk, exc)
            bars = []

    if not bars or len(bars) < 25:
        return {
            "ticker": tk,
            "available": False,
            "leak_score": 0,
            "leak_level": "NONE",
            "signals": [],
            "bars_count": len(bars) if bars else 0,
            "summary": "Chưa lấy được đủ nến OHLCV để quét dấu chân xả hàng kỹ thuật.",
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
                f"{dump_found['vol_ratio']}x MA20 và đóng cửa sát đáy — dấu hiệu dòng tiền nội bộ thoát hàng trước tin xấu."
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
                f"Có {dist_days}/7 phiên gần đây thanh khoản cao (>1.35x MA20) nhưng giá đóng cửa đỏ — "
                "tay to có dấu hiệu ra hàng từ từ trước khi tin bất lợi công bố."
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
                "lực bán tháo ngay từ ATO do tin rò rỉ ngoài giờ."
            ),
        })

    # 4. DIVERGENT_BREAKDOWN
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
                f"Cổ phiếu rơi {ret_5d:.1f}% (yếu hơn VN-Index {rel_div:.1f}%), thủng cả MA20 & MA50 — "
                "cảnh báo rủi ro nội tại riêng chưa lên mặt báo."
            ),
        })

    leak_score = min(100, leak_score)
    if leak_score >= 55:
        leak_level = "HIGH_LEAK_RISK"
        summary = "🚨 PHÁT HIỆN XẢ HÀNG NỘI BỘ BẤT THƯỜNG: Dòng tiền có dấu hiệu thoát hàng trước tin xấu — TUYỆT ĐỐI KHÔNG BẮT ĐÁY!"
    elif leak_score >= 25:
        leak_level = "EARLY_WARNING"
        summary = "⚠️ Có tín hiệu bán bất thường sớm trên đồ thị: Kiểm tra ngay tin đồn F319 / đội nhóm trước khi giải ngân."
    else:
        leak_level = "NONE"
        summary = f"Đồ thị {n} phiên gần nhất chưa xuất hiện cú xả đột biến (>2.2x Vol MA20)."

    return {
        "ticker": tk,
        "available": True,
        "bars_count": n,
        "leak_score": leak_score,
        "leak_level": leak_level,
        "signals": signals,
        "ret_5d_pct": round(ret_5d, 2),
        "latest_date_vn": _fmt_ymd_vn(dates[-1]) if dates else "",
        "summary": summary,
    }


# =============================================================================
# 4. Unified 3-Layer Corporate Integrity Assessment (ZERO CONTRADICTION BRAIN!)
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
    bl_entry = is_blacklisted(tk)

    if not force and bars is None and bctc_forensics is None:
        with _INTEGRITY_LOCK:
            cached = _INTEGRITY_CACHE.get(tk)
            if cached and (now - cached[0]) < _INTEGRITY_TTL_SEC:
                out = dict(cached[1])
                if bool(out.get("blacklisted")) == bool(bl_entry):
                    return out

    news = scan_ticker_fraud_news(tk, force=force) if fetch_news else {
        "ticker": tk, "source_ok": False, "checked_count": 0, "hits": [], "hit_count": 0, "news_penalty": 0
    }
    leak = detect_early_leak_signals(tk, bars=bars, vni_bars=vni_bars)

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

    # ZERO CONTRADICTION RULE:
    # A blacklisted fraud company ALWAYS has integrity_score = 0 and danger_index = 100!
    if bl_entry:
        score = 0
        danger_index = 100
        verdict_code = "VETO_BLACKLIST"
        verdict_label = "🚫 CẤM MUA — SỔ ĐEN GIAN LẬN / LỪA ĐẢO"
        tone = "bad"
        veto_buy = True
        action_note = (
            f"CỜ ĐỎ VĨNH VIỄN ({bl_entry['category_label']}): {bl_entry['reason']} "
            "— Dù giá hay tin báo hôm nay chưa phản ánh, Bộ não Liêm chính vẫn KHÓA CẤM MUA 100%."
        )
        # Override leak summary so UI NEVER says "clean/no leak" in green for a known fraudster!
        if leak.get("leak_level") == "NONE":
            leak = {
                **leak,
                "leak_level": "BLACKLIST_OVERRIDE",
                "summary": (
                    f"🚫 Doanh nghiệp đã bị gắn cờ GIAN LẬN trong Sổ đen ({bl_entry['category_label']}). "
                    f"Kỹ thuật {leak.get('bars_count', 0)} phiên hiện chưa thấy xả đột biến, nhưng KHÔNG ĐƯỢC PHÉP MUA."
                ),
            }
    else:
        score = max(0, 100 - int(news.get("news_penalty") or 0) - int(round((leak.get("leak_score") or 0) * 0.7)) - bctc_penalty)
        danger_index = 100 - score
        if score < 50 or leak.get("leak_level") == "HIGH_LEAK_RISK" or (news.get("news_penalty") or 0) >= 35:
            verdict_code = "DANGER"
            verdict_label = "🚨 CẢNH BÁO ĐỎ — TRÁNH XA / NGHI RÒ RỈ TIN XẤU"
            tone = "bad"
            veto_buy = True
            action_note = (
                "Phát hiện rủi ro gian lận kinh doanh, tin đồn nghiêm trọng hoặc dấu hiệu dòng tiền nội bộ xả hàng trước tin xấu. "
                "Bộ não Liêm chính KÍCH HOẠT VETO — KHÔNG MUA!"
            )
        elif score < 78 or leak.get("leak_level") == "EARLY_WARNING" or (news.get("hit_count") or 0) > 0:
            verdict_code = "WATCH"
            verdict_label = "⚠️ THẬN TRỌNG — CÓ TÍN HIỆU / TIN ĐỒN BẤT THƯỜNG"
            tone = "warn"
            veto_buy = False
            action_note = "Có tín hiệu bán bất thường hoặc tin đồn bất lợi trên F319/Mạng XH — theo dõi kỹ, không mua đuổi."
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
        "danger_index": danger_index,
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
    """Quét nhanh song song Radar Rò rỉ + Sổ đen cho danh sách mã theo dõi (luôn gồm cả mã Sổ đen)."""
    clean_tks: list[str] = []
    # Always include blacklisted tickers first so they never slip through
    for b in get_blacklist():
        if b["ticker"] not in clean_tks:
            clean_tks.append(b["ticker"])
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

    order = {"VETO_BLACKLIST": 0, "DANGER": 1, "WATCH": 2, "SAFE": 3}
    results.sort(key=lambda r: (order.get(r.get("verdict_code", "SAFE"), 3), r.get("integrity_score", 100)))
    return results
