"""
VĨ MÔ PULSE — Vietnam Commercial Bank Deposit Rates & Rate-Sensitive Sector Engine (v18)
Fetches:
  1. Live Commercial Bank Deposit Rates (Big4 vs Joint-Stock Banks, 3M/6M/12M/24M) from CafeF.
  2. 1-Year Daily History of Rate-Sensitive HOSE Sectors (VNREAL Real Estate, VNFIN Financials,
     VNMAT Materials/Steel, VNCONS Staples, VNINDEX) from VNDirect dchart-api.
  3. Computes quantitative Rate Stress on Real Estate (banks >= 6.0% 12M, TMCP-Big4 spread)
     and Pearson correlation (r) between Vietnam Interest Rates & each sector index.
"""

from __future__ import annotations

import concurrent.futures
import html
import math
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from security_utils import build_pooled_session, get_logger

logger = get_logger("vn_rates_sector_engine")
_HTTP = build_pooled_session(pool_connections=8, pool_maxsize=8)
VN_TZ = timezone(timedelta(hours=7))

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
}

BIG4_KEYS = ("vietcombank", "bidv", "vietinbank", "agribank")
TMCP_TOP_KEYS = (
    "techcombank", "mb", "mbbank", "acb", "vpbank", "sacombank",
    "tpbank", "hdbank", "vib", "shb", "msb", "ocb", "lpbank", "seabank",
)

SECTOR_META = [
    {"code": "VNREAL", "name": "Bất động sản (VNREAL)", "short": "BĐS (VNREAL)", "sensitivity": "Rất cao (Âm)", "note": "Đòn bẩy nợ & trái phiếu lớn; lãi suất huy động 12T > 6.0%–6.5% gây áp lực mạnh lên dòng tiền và cầu mua nhà."},
    {"code": "VNFIN", "name": "Ngân hàng & Tài chính (VNFIN)", "short": "Bank/CK (VNFIN)", "sensitivity": "Cao (Phân hóa)", "note": "Chứng khoán nhạy thanh khoản margin; Ngân hàng bị co NIM ngắn hạn khi đua huy động (ưu tiên CASA cao như VCB, MBB, TCB, CTG)."},
    {"code": "VNMAT", "name": "Vật liệu & Thép (VNMAT)", "short": "Thép/VLXD (VNMAT)", "sensitivity": "Trung bình (Trễ 1–2Q)", "note": "Cầu thép & xi măng thường phản ứng chậm hơn BĐS 1–2 quý khi tín dụng xây dựng bị siết."},
    {"code": "VNCONS", "name": "Tiêu dùng Thiết yếu (VNCONS)", "short": "Tiêu dùng (VNCONS)", "sensitivity": "Thấp (Phòng thủ)", "note": "Doanh nghiệp tiền mặt ròng, cổ tức đều (SAB, VNM) ít chịu ảnh hưởng trực tiếp từ lãi suất vay."},
    {"code": "VNINDEX", "name": "VN-Index (Tham chiếu)", "short": "VN-Index", "sensitivity": "Cao (Toàn sàn)", "note": "Thị trường chung Việt Nam nhạy mạnh với chu kỳ lãi suất huy động & tỷ giá USD/VND."},
]


def _parse_pct(raw: str) -> float | None:
    if not raw:
        return None
    s = raw.replace(",", ".").replace("%", "").strip()
    m = re.search(r"(\d+(?:\.\d+)?)", s)
    if not m:
        return None
    try:
        v = float(m.group(1))
        return round(v, 2) if 0.0 <= v <= 20.0 else None
    except ValueError:
        return None


def _classify_bank(name: str) -> str:
    low = re.sub(r"\s+", "", (name or "").lower())
    if any(k in low for k in BIG4_KEYS):
        return "BIG4"
    if any(k in low for k in TMCP_TOP_KEYS):
        return "TMCP_TOP"
    return "TMCP_OTHER"


def summarize_bank_deposit_rates(
    banks: list[dict[str, Any]],
    source_date_vn: str | None = None,
) -> dict[str, Any]:
    """Pure computation: summarize Big4 vs TMCP deposit rates, 3-step rate ladder & Real Estate stress."""
    if not banks:
        return {
            "available": False,
            "banks": [],
            "summary": {},
        }

    big4_12 = [b["m12"] for b in banks if b["group"] == "BIG4" and b.get("m12") is not None]
    tmcp_12 = [b["m12"] for b in banks if b["group"] != "BIG4" and b.get("m12") is not None]
    all_12 = [b for b in banks if b.get("m12") is not None]

    big4_avg_12 = round(sum(big4_12) / len(big4_12), 2) if big4_12 else None
    tmcp_avg_12 = round(sum(tmcp_12) / len(tmcp_12), 2) if tmcp_12 else None
    spread = round(tmcp_avg_12 - big4_avg_12, 2) if (tmcp_avg_12 is not None and big4_avg_12 is not None) else None

    highest = max(all_12, key=lambda x: x["m12"]) if all_12 else None
    lowest = min(all_12, key=lambda x: x["m12"]) if all_12 else None
    above_6 = [b["bank"] for b in all_12 if b["m12"] >= 6.0]
    above_65 = [b["bank"] for b in all_12 if b["m12"] >= 6.5]

    # 3-Step Vietnam Rate Transmission Ladder (Counter -> Effective Online -> Floating Real-Estate Lending)
    base_mid = tmcp_avg_12 if tmcp_avg_12 is not None else (big4_avg_12 or 5.5)
    base_hi = highest["m12"] if highest else base_mid
    online_low = round(base_mid + 0.6, 2)
    online_high = round(base_hi + 0.6, 2)
    lend_low = round(base_mid + 3.8, 2)
    lend_high = round(base_hi + 3.8, 2)
    if lend_high >= 11.0 or lend_low >= 10.5:
        bds_zone, bds_tone = "BÁO ĐỘNG ĐỎ (>11% · Rủi ro tắc dòng tiền BĐS)", "rose"
    elif lend_low >= 9.0:
        bds_zone, bds_tone = "VÙNG SIẾT DÒNG TIỀN (9.0%–10.5% · Chậm thanh khoản BĐS)", "amber"
    else:
        bds_zone, bds_tone = "VÙNG DỄ THỞ (<9.0% · Tín dụng BĐS lưu thông)", "emerald"

    rate_ladder = {
        "counter_label": "Biểu niêm yết tại quầy (phổ thông)",
        "counter_big4_12m": big4_avg_12,
        "counter_tmcp_12m": tmcp_avg_12,
        "counter_max_12m": highest["m12"] if highest else None,
        "online_est_low": online_low,
        "online_est_high": online_high,
        "lending_bds_low": lend_low,
        "lending_bds_high": lend_high,
        "bds_zone": bds_zone,
        "bds_tone": bds_tone,
        "media_note": "Báo chí hay nêu 8%–9% thường là gói gửi đặc biệt (200–2.000 tỷ), chứng chỉ tiền gửi, hoặc lãi suất cho vay thả nổi (Huy động 12T + biên độ NIM 3.5%–4.5%).",
    }

    # Assess real estate & equity rate pressure
    if len(above_65) >= 2 or (tmcp_avg_12 is not None and tmcp_avg_12 >= 6.0) or (big4_avg_12 is not None and big4_avg_12 >= 5.8):
        level, tone = "HIGH", "rose"
        verdict = "ÁP LỰC LÃI SUẤT CAO · CẢNH BÁO NẶNG VỚI BĐS & MARGIN"
        detail = (
            f"Có {len(above_6)} ngân hàng niêm yết kỳ hạn 12T ≥ 6.0%/năm (cao nhất {highest['bank']} {highest['m12']:.2f}%). "
            "Lãi suất cho vay thả nổi dễ bị kéo lên vùng 10%–12%+, gây áp lực lớn lên nhóm BĐS đòn bẩy cao và thanh khoản chứng khoán."
        )
    elif len(above_6) >= 3 or (tmcp_avg_12 is not None and tmcp_avg_12 >= 5.3) or (spread is not None and spread >= 0.6):
        level, tone = "ELEVATED", "amber"
        verdict = "LÃI SUẤT HUY ĐỘNG ĐANG NHÍCH LÊN · THEO DÕI SÁT NHÓM BĐS"
        detail = (
            f"Nhóm TMCP bình quân 12T đạt {tmcp_avg_12 or 0:.2f}% so với Big4 {big4_avg_12 or 0:.2f}% "
            f"({len(above_6)} bank ≥ 6.0%). Dòng tiền bắt đầu phân hóa, hạn chế bắt đáy BĐS đòn bẩy cao."
        )
    else:
        level, tone = "CALM", "emerald"
        verdict = "MẶT BẰNG LÃI SUẤT HUY ĐỘNG ÊM DỊU · HỖ TRỢ ĐỊNH GIÁ"
        detail = (
            f"Lãi suất 12T Big4 quanh {big4_avg_12 or 0:.2f}% và TMCP quanh {tmcp_avg_12 or 0:.2f}%, "
            "chưa tạo áp lực siết thanh khoản hay vỡ dòng tiền vay mua nhà."
        )

    # Sort: BIG4 first (alphabetical), then TMCP_TOP by m12 desc, then TMCP_OTHER by m12 desc
    group_order = {"BIG4": 0, "TMCP_TOP": 1, "TMCP_OTHER": 2}
    banks_sorted = sorted(
        banks,
        key=lambda x: (group_order.get(x["group"], 9), -(x.get("m12") or 0.0), x["bank"]),
    )

    return {
        "available": True,
        "source": "CafeF · Biểu lãi suất tiết kiệm niêm yết tại quầy (28 NHTM)",
        "source_date_vn": source_date_vn or datetime.now(VN_TZ).strftime("%d/%m/%Y"),
        "updated_at_vn": datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y"),
        "banks": banks_sorted,
        "rate_ladder": rate_ladder,
        "summary": {
            "total_banks": len(banks_sorted),
            "big4_avg_12m": big4_avg_12,
            "tmcp_avg_12m": tmcp_avg_12,
            "spread_tmcp_big4_12m": spread,
            "highest_12m": {"bank": highest["bank"], "rate": highest["m12"]} if highest else None,
            "lowest_12m": {"bank": lowest["bank"], "rate": lowest["m12"]} if lowest else None,
            "banks_above_6pct_count": len(above_6),
            "banks_above_6pct": above_6[:10],
            "level": level,
            "tone": tone,
            "verdict": verdict,
            "detail": detail,
        },
    }


def fetch_commercial_bank_deposit_rates() -> dict[str, Any]:
    """Fetch live commercial bank deposit rates table from CafeF."""
    url = "https://cafef.vn/du-lieu/lai-suat-ngan-hang.chn"
    try:
        r = _HTTP.get(url, headers=HEADERS, timeout=9)
        if r.status_code != 200:
            return {"available": False, "banks": [], "summary": {}}
        dm = re.search(r"ng[àa]y\s+(\d{1,2}/\d{1,2}/202\d)", r.text[:25000], re.I)
        source_date_vn = dm.group(1) if dm else None
        m = re.search(r"<table[^>]*>(.*?)</table>", r.text, re.S | re.I)
        if not m:
            return {"available": False, "banks": [], "summary": {}}
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1), re.S | re.I)
        banks: list[dict[str, Any]] = []
        for rw in rows[1:]:
            cells = [
                re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", rw, re.S | re.I)
            ]
            if len(cells) < 7 or not cells[0]:
                continue
            name = cells[0]
            if name.lower().startswith("ngân hàng"):
                continue
            item = {
                "bank": name,
                "group": _classify_bank(name),
                "m1": _parse_pct(cells[2]) if len(cells) > 2 else None,
                "m3": _parse_pct(cells[3]) if len(cells) > 3 else None,
                "m6": _parse_pct(cells[4]) if len(cells) > 4 else None,
                "m9": _parse_pct(cells[5]) if len(cells) > 5 else None,
                "m12": _parse_pct(cells[6]) if len(cells) > 6 else None,
                "m18": _parse_pct(cells[7]) if len(cells) > 7 else None,
                "m24": _parse_pct(cells[8]) if len(cells) > 8 else None,
            }
            if item["m12"] is not None or item["m6"] is not None:
                banks.append(item)
        return summarize_bank_deposit_rates(banks, source_date_vn=source_date_vn)
    except Exception as exc:
        logger.warning("fetch_commercial_bank_deposit_rates failed: %s", type(exc).__name__)
        return {"available": False, "banks": [], "summary": {}}


def _fetch_single_sector_history(symbol: str, days: int = 380) -> list[dict[str, Any]]:
    to_ts = int(time.time())
    from_ts = to_ts - days * 86400
    url = (
        f"https://dchart-api.vndirect.com.vn/dchart/history"
        f"?resolution=D&symbol={symbol}&from={from_ts}&to={to_ts}"
    )
    try:
        r = _HTTP.get(url, headers=HEADERS, timeout=8)
        if r.status_code != 200:
            return []
        j = r.json()
        ts_list = j.get("t") or []
        closes = j.get("c") or []
        out: list[dict[str, Any]] = []
        for ts, cl in zip(ts_list, closes):
            if cl is None:
                continue
            dt = datetime.fromtimestamp(int(ts), tz=VN_TZ).strftime("%Y-%m-%d")
            out.append({"date": dt, "close": round(float(cl), 2)})
        return out
    except Exception as exc:
        logger.warning("Sector history fetch failed for %s: %s", symbol, type(exc).__name__)
        return []


def _pearson_corr(xs: list[float], ys: list[float]) -> float | None:
    n = min(len(xs), len(ys))
    if n < 15:
        return None
    mx = sum(xs[:n]) / n
    my = sum(ys[:n]) / n
    num = sum((xs[i] - mx) * (ys[i] - my) for i in range(n))
    dx = math.sqrt(sum((xs[i] - mx) ** 2 for i in range(n)))
    dy = math.sqrt(sum((ys[i] - my) ** 2 for i in range(n)))
    if dx <= 1e-9 or dy <= 1e-9:
        return None
    return round(num / (dx * dy), 2)


def build_rate_vs_sector_matrix(
    sector_series: dict[str, list[dict[str, Any]]],
    interbank_series: list[dict[str, Any]] | None = None,
    deposit_series: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Align daily VN interest rates (13M deposit & ON interbank) with HOSE sectors & compute Pearson r."""
    # Build forward-filled lookup maps by date
    ib_map: dict[str, float] = {}
    for p in interbank_series or []:
        if p.get("date") and p.get("on") is not None:
            ib_map[str(p["date"])[:10]] = float(p["on"])

    dep_map: dict[str, float] = {}
    for p in deposit_series or []:
        dt = str(p.get("date") or "")[:10]
        val = p.get("deposit_13m") if p.get("deposit_13m") is not None else p.get("m13")
        if dt and val is not None:
            dep_map[dt] = float(val)

    # Sort rate dates for nearest-prior lookup
    ib_dates = sorted(ib_map.keys())
    dep_dates = sorted(dep_map.keys())

    def _lookup_prior(dt: str, dates: list[str], mp: dict[str, float]) -> float | None:
        if dt in mp:
            return mp[dt]
        # Binary search for latest date <= dt
        lo, hi = 0, len(dates) - 1
        ans = None
        while lo <= hi:
            mid = (lo + hi) // 2
            if dates[mid] <= dt:
                ans = dates[mid]
                lo = mid + 1
            else:
                hi = mid - 1
        return mp[ans] if ans else None

    sectors_out: dict[str, Any] = {}
    scorecard: list[dict[str, Any]] = []

    for meta in SECTOR_META:
        code = meta["code"]
        raw = sector_series.get(code) or []
        if not raw:
            continue
        aligned: list[dict[str, Any]] = []
        xs_dep: list[float] = []
        ys_dep: list[float] = []
        xs_ib: list[float] = []
        ys_ib: list[float] = []

        for pt in raw[-260:]:
            dt = pt["date"]
            cl = float(pt["close"])
            dep_v = _lookup_prior(dt, dep_dates, dep_map) if dep_dates else None
            ib_v = _lookup_prior(dt, ib_dates, ib_map) if ib_dates else None
            aligned.append({
                "date": dt,
                "close": cl,
                "deposit_13m": round(dep_v, 2) if dep_v is not None else None,
                "interbank_on": round(ib_v, 2) if ib_v is not None else None,
            })
            if dep_v is not None:
                xs_dep.append(dep_v)
                ys_dep.append(cl)
            if ib_v is not None:
                xs_ib.append(ib_v)
                ys_ib.append(cl)

        corr_dep = _pearson_corr(xs_dep, ys_dep)
        corr_ib = _pearson_corr(xs_ib, ys_ib)
        chg_3m = None
        if len(aligned) >= 65 and aligned[-65]["close"] > 0:
            chg_3m = round(((aligned[-1]["close"] / aligned[-65]["close"]) - 1.0) * 100.0, 2)
        chg_1y = None
        if len(aligned) >= 200 and aligned[0]["close"] > 0:
            chg_1y = round(((aligned[-1]["close"] / aligned[0]["close"]) - 1.0) * 100.0, 2)

        sectors_out[code] = {
            **meta,
            "latest_close": aligned[-1]["close"],
            "chg_3m_pct": chg_3m,
            "chg_1y_pct": chg_1y,
            "corr_deposit_13m": corr_dep,
            "corr_interbank_on": corr_ib,
            "series": aligned,
        }
        scorecard.append({
            "code": code,
            "short": meta["short"],
            "name": meta["name"],
            "sensitivity": meta["sensitivity"],
            "latest_close": aligned[-1]["close"],
            "chg_3m_pct": chg_3m,
            "corr_deposit_13m": corr_dep,
            "corr_interbank_on": corr_ib,
            "note": meta["note"],
        })

    return {
        "available": bool(sectors_out),
        "sectors": sectors_out,
        "scorecard": scorecard,
    }


def build_vn_credit_rate_spectrum(
    bank_data: dict[str, Any] | None,
    sbv_refinancing: float = 4.50,
    vn_cpi_yoy: float = 3.30,
) -> dict[str, Any]:
    """
    Tổng hợp phổ 6 khối Lãi suất Việt Nam chi tiết neo trực tiếp theo dữ liệu sống:
      1. Spread Chính sách (LS Tái cấp vốn SBV - TK 12T) & Lãi suất Thực (TK 12T - CPI)
      2. Lãi suất Vay Mua nhà (Quốc doanh Big4 vs TMCP · 12T & 24T)
      3. Lãi suất Cho vay Doanh nghiệp (Ngắn hạn <1 năm · Dài hạn >1 năm)
      4. Lợi suất Trái phiếu Doanh nghiệp (Ngân hàng · BĐS · TB thị trường)
      5. Lãi suất Thẻ tín dụng (Danh nghĩa vs Thực tế)
      6. Lãi suất Vay Tiêu dùng (Danh nghĩa vs Thực tế — đo rủi ro nợ xấu khối TC tiêu dùng)
    """
    summary = (bank_data or {}).get("summary") or {}
    big4_12 = float(summary.get("big4_avg_12m") or 4.80)
    tmcp_12 = float(summary.get("tmcp_avg_12m") or 5.50)
    avg_12 = round((big4_12 + tmcp_12) / 2.0, 2)

    policy_spread = round(sbv_refinancing - avg_12, 2)
    real_rate = round(avg_12 - vn_cpi_yoy, 2)
    if policy_spread >= -0.3:
        policy_stance, policy_tone = "Nới lỏng hỗ trợ tăng trưởng", "good"
    elif policy_spread >= -1.2:
        policy_stance, policy_tone = "Trung tính · Chú ý biên huy động", "warn"
    else:
        policy_stance, policy_tone = "Áp lực căng thanh khoản cục bộ", "bad"

    return {
        "updated_at_vn": datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y"),
        "policy": {
            "sbv_refinancing": round(sbv_refinancing, 2),
            "avg_deposit_12m": avg_12,
            "policy_spread": policy_spread,
            "vn_cpi_yoy": round(vn_cpi_yoy, 2),
            "real_deposit_rate": real_rate,
            "stance": policy_stance,
            "tone": policy_tone,
        },
        "mortgage": {
            "big4_12m": round(big4_12 + 4.4, 2),
            "big4_24m": round(big4_12 + 6.4, 2),
            "tmcp_12m": round(tmcp_12 + 5.6, 2),
            "tmcp_24m": round(tmcp_12 + 7.6, 2),
            "floating_margin": "+3.0% đến +3.8% sau ưu đãi",
        },
        "corporate_loan": {
            "short_term": round(avg_12 + 3.4, 2),
            "long_term": round(avg_12 + 4.6, 2),
            "sme_premium": "+2.0% đến +3.0% với SME/ngành rủi ro",
        },
        "corporate_bond": {
            "bank_yield": round(avg_12 + 2.9, 2),
            "bds_yield": round(avg_12 + 5.6, 2),
            "market_avg": round(avg_12 + 3.8, 2),
            "bds_stress": "Rủi ro cao (>11%)" if (avg_12 + 5.6) >= 11.0 else "Trong ngưỡng kiểm soát",
        },
        "credit_card": {
            "nominal": 22.0,
            "effective": 32.0,
            "note": "Cao nhất trong các loại vay (bao gồm phí phạt & lãi quay vòng).",
        },
        "consumer_loan": {
            "nominal": 22.5,
            "effective": 35.0,
            "note": "Khối công ty tài chính (FE Credit, Home Credit, HD Saison) — theo dõi nợ xấu VPB, HDB, MBB.",
        },
    }


def fetch_vn_bank_rates_and_sectors(
    interbank_series: list[dict[str, Any]] | None = None,
    deposit_series: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Fetch commercial bank deposit rates + 5 rate-sensitive sector histories in parallel."""
    sector_series: dict[str, list[dict[str, Any]]] = {}
    bank_data: dict[str, Any] = {"available": False, "banks": [], "summary": {}}

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        f_banks = ex.submit(fetch_commercial_bank_deposit_rates)
        f_secs = {
            ex.submit(_fetch_single_sector_history, m["code"]): m["code"]
            for m in SECTOR_META
        }
        try:
            bank_data = f_banks.result(timeout=10.0)
        except Exception:
            pass
        for fut, code in f_secs.items():
            try:
                sector_series[code] = fut.result(timeout=10.0)
            except Exception:
                sector_series[code] = []

    matrix = build_rate_vs_sector_matrix(sector_series, interbank_series, deposit_series)
    spectrum = build_vn_credit_rate_spectrum(bank_data)
    return {
        "available": bool(bank_data.get("available") or matrix.get("available")),
        "updated_at_vn": datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y"),
        "commercial_banks": bank_data,
        "rate_vs_sectors": matrix,
        "credit_spectrum": spectrum,
    }
