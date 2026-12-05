"""
VĨ MÔ PULSE v16 — Geopolitics, War Risk & Petrodollar Stress Engine
Tách module độc lập (ECC Modular Architecture) đo tác động địa chính trị & Petrodollar
bằng 4 chỉ báo thị trường sống (100% dữ liệu thật từ Yahoo Finance, 0đ, không đoán cảm tính):
  1. Dầu Brent & WTI (BZ=F, CL=F) — Sốc nguồn cung chiến tranh & lạm phát vòng 2.
  2. Phân kỳ Vàng × DXY (GC=F vs DX-Y.NYB) — Tín hiệu xói mòn Petrodollar / trú ẩn địa chính trị khi cả hai cùng tăng.
  3. Tỷ lệ Đồng / Vàng (HG=F / GC=F) — Thước đo Tăng trưởng thực vs Sợ hãi chiến tranh/suy thoái.
  4. Cổ phiếu Quốc phòng & Năng lượng Mỹ (ITA, XLE) — Dòng tiền tổ chức Mỹ đặt cược leo thang chiến sự.
"""

from __future__ import annotations

import concurrent.futures
from datetime import datetime, timedelta, timezone
from typing import Any

from security_utils import build_pooled_session, get_logger

logger = get_logger("geopolitics_engine")
_HTTP = build_pooled_session(pool_connections=8, pool_maxsize=8)
VN_TZ = timezone(timedelta(hours=7))

YAHOO_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept": "application/json",
}


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _fetch_yahoo_quote_20d(symbol: str) -> dict[str, Any] | None:
    """Lấy giá đóng cửa mới nhất và biến động 1D / 20D từ Yahoo Finance chart API."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=3mo&interval=1d"
    try:
        r = _HTTP.get(url, headers=YAHOO_HEADERS, timeout=8)
        if r.status_code != 200:
            return None
        res = ((r.json().get("chart") or {}).get("result") or [None])[0]
        if not res:
            return None
        closes = [
            float(c)
            for c in (((res.get("indicators") or {}).get("quote") or [{}])[0].get("close") or [])
            if c is not None
        ]
        if len(closes) < 5:
            return None
        last = closes[-1]
        prev1 = closes[-2]
        prev20 = closes[-21] if len(closes) >= 21 else closes[0]
        chg_1d = round(((last / prev1) - 1.0) * 100.0, 2) if prev1 else 0.0
        chg_20d = round(((last / prev20) - 1.0) * 100.0, 2) if prev20 else 0.0
        return {
            "symbol": symbol,
            "price": round(last, 2),
            "pct_1d": chg_1d,
            "pct_20d": chg_20d,
        }
    except Exception as exc:
        logger.debug("Yahoo geopolitics fetch %s failed: %s", symbol, type(exc).__name__)
        return None


def compute_geopolitics_assessment(quotes: dict[str, dict[str, Any] | None]) -> dict[str, Any]:
    """
    Chấm điểm Căng thẳng Địa chính trị & Petrodollar (0–100: điểm cao = yên ổn, điểm thấp = sốc chiến tranh/Petrodollar).
    Hàm thuần (pure function) để unit test 100% không cần gọi mạng.
    """
    brent = quotes.get("brent") or {}
    wti = quotes.get("wti") or {}
    gold = quotes.get("gold") or {}
    dxy = quotes.get("dxy") or {}
    copper = quotes.get("copper") or {}
    ita = quotes.get("ita") or {}
    xle = quotes.get("xle") or {}

    oil_px = brent.get("price") or wti.get("price")
    oil_20d = brent.get("pct_20d") if brent.get("pct_20d") is not None else wti.get("pct_20d")
    gold_px = gold.get("price")
    gold_20d = gold.get("pct_20d")
    dxy_px = dxy.get("price")
    dxy_20d = dxy.get("pct_20d")
    cop_px = copper.get("price")
    cop_20d = copper.get("pct_20d")
    ita_20d = ita.get("pct_20d")
    xle_20d = xle.get("pct_20d")

    # Derived structural ratios
    gold_oil_ratio = round(float(gold_px) / float(oil_px), 1) if (gold_px and oil_px and float(oil_px) > 0) else None
    copper_gold_chg = round(float(cop_20d) - float(gold_20d), 2) if (cop_20d is not None and gold_20d is not None) else None

    score = 82.0  # Calm baseline
    signals: list[dict[str, str]] = []

    # 1. Oil War Supply Shock — 2-Layer Logic: Absolute Level x 20-Session Momentum
    if oil_px is not None:
        px = float(oil_px)
        m20 = float(oil_20d) if oil_20d is not None else None
        if px >= 85.0 and m20 is not None and m20 <= -8.0:
            score -= 10.0
            signals.append({
                "code": "OIL_COOLING_HIGH",
                "tone": "amber",
                "title": f"Dầu thô còn cao nhưng ĐANG HẠ NHIỆT mạnh (Brent {px:.1f}$ · 20p {m20:+.1f}%)",
                "detail": "Mặt bằng giá dầu vẫn cao (>85$) nhưng đà giảm sâu 20 phiên cho thấy rủi ro sốc lạm phát năng lượng đang dịu xuống — không đánh đồng với cú sốc chiến tranh mới.",
            })
        elif (px >= 90.0 and (m20 is None or m20 > -8.0)) or (m20 is not None and m20 >= 12.0):
            score -= 26.0
            signals.append({
                "code": "OIL_SHOCK",
                "tone": "rose",
                "title": f"Sốc Dầu thô chiến tranh (Brent {px:.1f}$ · 20p {m20:+.1f}%)" if m20 is not None else f"Dầu thô nóng ({px:.1f}$)",
                "detail": "Giá dầu tăng sốc gây lạm phát vòng 2, buộc Fed giữ/nâng lãi suất lâu hơn → áp lực mạnh lên toàn sàn CK VN, trừ nhóm Dầu khí & Vận tải biển.",
            })
        elif px >= 80.0 or (m20 is not None and m20 >= 6.0):
            score -= 12.0
            signals.append({
                "code": "OIL_WATCH",
                "tone": "amber",
                "title": f"Dầu thô nhích cao ({px:.1f}$ · 20p {m20:+.1f}%)" if m20 is not None else f"Dầu thô ở vùng {px:.1f}$",
                "detail": "Cần theo dõi rủi ro leo thang Trung Đông / vận tải biển đẩy chi phí năng lượng.",
            })
        else:
            signals.append({
                "code": "OIL_CALM",
                "tone": "emerald",
                "title": f"Giá Dầu trong tầm kiểm soát ({px:.1f}$)",
                "detail": "Chưa xuất hiện cú sốc nguồn cung năng lượng gây bùng phát lạm phát tức thời.",
            })

    # 2. Gold x DXY Co-Rally (Classic Petrodollar Erosion & War Safe-Haven Signal)
    petro_divergence = False
    if gold_20d is not None and dxy_20d is not None:
        if float(gold_20d) >= 3.0 and float(dxy_20d) >= 1.0:
            petro_divergence = True
            score -= 22.0
            signals.append({
                "code": "PETRODOLLAR_SHOCK",
                "tone": "rose",
                "title": f"Tín hiệu Petrodollar: Vàng (+{gold_20d:.1f}%) & DXY (+{dxy_20d:.1f}%) CÙNG TĂNG",
                "detail": "Bình thường USD mạnh sẽ đè Vàng. Khi cả Vàng lẫn USD cùng tăng mạnh là dấu hiệu dòng tiền toàn cầu trú ẩn chiến tranh & NHTW gom vàng giảm phụ thuộc nợ Mỹ.",
            })
        elif float(gold_20d) >= 4.0:
            score -= 10.0
            signals.append({
                "code": "GOLD_BID",
                "tone": "amber",
                "title": f"Vàng trú ẩn tăng mạnh (+{gold_20d:.1f}% / 20p · {gold_px:,.0f}$)",
                "detail": "Dòng tiền phòng thủ đang dịch chuyển sang Vàng — nên duy trì tỷ trọng Vàng phòng hộ trong danh mục.",
            })
        elif float(dxy_20d) >= 2.0:
            score -= 10.0
            signals.append({
                "code": "USD_SQUEEZE",
                "tone": "amber",
                "title": f"USD hút thanh khoản toàn cầu (DXY {dxy_px:.1f} · +{dxy_20d:.1f}%)",
                "detail": "Ngắn hạn căng thẳng địa chính trị vẫn hút tiền về USD trước (Dollar Milkshake), gây áp lực tỷ giá USD/VND.",
            })

    # 3. Copper / Gold Ratio (Growth vs War-Fear)
    if copper_gold_chg is not None:
        if copper_gold_chg <= -5.0:
            score -= 14.0
            signals.append({
                "code": "COPPER_GOLD_RISKOFF",
                "tone": "rose",
                "title": f"Tỷ lệ Đồng/Vàng suy yếu ({copper_gold_chg:+.1f}% / 20p)",
                "detail": "Vàng thắng áp đảo 'Bác sĩ Đồng' — dòng tiền tổ chức thiên về phòng thủ chiến tranh/suy thoái hơn là tăng trưởng sản xuất.",
            })
        elif copper_gold_chg >= 4.0:
            score += 6.0
            signals.append({
                "code": "COPPER_GOLD_RISKON",
                "tone": "emerald",
                "title": f"Tỷ lệ Đồng/Vàng tích cực ({copper_gold_chg:+.1f}% / 20p)",
                "detail": "Nhu cầu kim loại công nghiệp vượt Vàng — tín hiệu tích cực cho chu kỳ sản xuất & xuất khẩu.",
            })

    # 4. US Defense ETF (ITA) & Energy (XLE) smart-money escalation signal
    if ita_20d is not None and float(ita_20d) >= 5.0:
        score -= 10.0
        signals.append({
            "code": "DEFENSE_BID",
            "tone": "amber",
            "title": f"ETF Quốc phòng Mỹ (ITA) tăng +{ita_20d:.1f}% (20p)",
            "detail": "Dòng tiền tổ chức Mỹ đang định giá rủi ro chi tiêu quốc phòng / xung đột kéo dài.",
        })

    # 5. Leading Global Stress (v21): USD/CNY -> USD/VND lead + US Credit Stress (VIX & HYG)
    cny = quotes.get("cny") or {}
    hsi = quotes.get("hsi") or {}
    vix = quotes.get("vix") or {}
    hyg = quotes.get("hyg") or {}
    cny_px, cny_20d = cny.get("price"), cny.get("pct_20d")
    hsi_px, hsi_20d = hsi.get("price"), hsi.get("pct_20d")
    vix_px = vix.get("price")
    hyg_px, hyg_20d = hyg.get("price"), hyg.get("pct_20d")

    if cny_px is not None and (float(cny_px) >= 7.25 or (cny_20d is not None and float(cny_20d) >= 1.5)):
        score -= 8.0
        signals.append({
            "code": "CNY_DEVAL_PRESSURE",
            "tone": "rose",
            "title": f"Nhân dân tệ suy yếu (USD/CNY {float(cny_px):.3f})",
            "detail": "USD/CNY tăng mạnh là tín hiệu đi trước 1–2 tuần gây áp lực mất giá lan sang tỷ giá USD/VND.",
        })
    if (vix_px is not None and float(vix_px) >= 25.0) or (hyg_20d is not None and float(hyg_20d) <= -2.5):
        score -= 10.0
        signals.append({
            "code": "GLOBAL_CREDIT_FEAR",
            "tone": "rose",
            "title": f"Rủi ro Tín dụng & Sợ hãi Mỹ (VIX {vix_px or 0:.1f} · HYG {hyg_20d or 0:+.1f}%)",
            "detail": "VIX cao hoặc trái phiếu lợi suất cao Mỹ (HYG) bị bán tháo — tín hiệu sớm dòng vốn ngoại rút khỏi thị trường mới nổi.",
        })

    score = round(_clamp(score, 10.0, 95.0), 1)
    if score < 45:
        severity, tone = "HIGH", "rose"
        label = "CĂNG THẲNG ĐỊA CHÍNH TRỊ & PETRODOLLAR CAO"
    elif score < 68:
        severity, tone = "ELEVATED", "amber"
        label = "ĐỊA CHÍNH TRỊ CĂNG NHẸ · NÊN GIỮ PHÒNG HỘ VÀNG/NĂNG LƯỢNG"
    else:
        severity, tone = "LOW", "emerald"
        label = "ĐỊA CHÍNH TRỊ ỔN ĐỊNH · CHƯA CÓ SỐC NĂNG LƯỢNG"

    return {
        "available": any(bool(v) for v in quotes.values()),
        "updated_at_vn": datetime.now(VN_TZ).strftime("%H:%M:%S · %d/%m/%Y"),
        "score": score,
        "severity": severity,
        "tone": tone,
        "label": label,
        "petrodollar_divergence": petro_divergence,
        "metrics": {
            "brent_price": brent.get("price"),
            "brent_20d": brent.get("pct_20d"),
            "wti_price": wti.get("price"),
            "wti_20d": wti.get("pct_20d"),
            "gold_price": gold_px,
            "gold_20d": gold_20d,
            "dxy_price": dxy_px,
            "dxy_20d": dxy_20d,
            "copper_price": cop_px,
            "copper_20d": cop_20d,
            "ita_20d": ita_20d,
            "xle_20d": xle_20d,
            "gold_oil_ratio": gold_oil_ratio,
            "copper_gold_20d_diff": copper_gold_chg,
            "cny_price": cny_px,
            "cny_20d": cny_20d,
            "hsi_price": hsi_px,
            "hsi_20d": hsi_20d,
            "vix_price": vix_px,
            "hyg_price": hyg_px,
            "hyg_20d": hyg_20d,
        },
        "signals": signals,
        "vn_sector_impact": {
            "winners": [
                {"group": "Dầu khí & Hạ tầng Năng lượng", "tickers": ["GAS", "PVS", "PVD", "BSR"], "reason": "Hưởng lợi trực tiếp khi giá dầu/LNG cao & an ninh năng lượng được ưu tiên."},
                {"group": "Vận tải biển & Cảng biển", "tickers": ["HAH", "PVT", "GMD"], "reason": "Cước tàu & tuyến vòng tránh xung đột biển giúp giữ giá cước cao."},
                {"group": "Tài sản Trú ẩn & Tiền mặt", "tickers": ["Vàng SJC", "SAB", "VNM"], "reason": "Hưởng lợi trực tiếp từ xu hướng NHTW gom vàng (Petrodollar erosion) & cổ tức tiền mặt."},
            ],
            "losers": [
                {"group": "Hàng không & Vận tải tốn nhiên liệu", "tickers": ["VJC"], "reason": "Chịu ép biên kép từ giá nhiên liệu bay tăng & tỷ giá USD/VND nóng."},
                {"group": "Nhóm nhạy Lãi suất (nếu Dầu đẩy CPI)", "tickers": ["SSI", "BĐS đòn bẩy cao"], "reason": "Dầu tăng mạnh khiến Fed chậm hạ lãi suất, kéo dài áp lực thanh khoản."},
            ],
        },
    }


def fetch_geopolitics_and_petrodollar() -> dict[str, Any]:
    """Fetch 11 live Yahoo Finance proxies (Geopolitics, Petrodollar, USD/CNY, Hang Seng, VIX & HYG Credit)."""
    sym_map = {
        "brent": "BZ=F",
        "wti": "CL=F",
        "gold": "GC=F",
        "dxy": "DX-Y.NYB",
        "copper": "HG=F",
        "ita": "ITA",
        "xle": "XLE",
        "cny": "CNY=X",
        "hsi": "^HSI",
        "vix": "^VIX",
        "hyg": "HYG",
    }
    quotes: dict[str, dict[str, Any] | None] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(_fetch_yahoo_quote_20d, sym): key for key, sym in sym_map.items()}
        for fut in concurrent.futures.as_completed(futs):
            k = futs[fut]
            try:
                quotes[k] = fut.result()
            except Exception:
                quotes[k] = None
    return compute_geopolitics_assessment(quotes)
