"""
CIO Macro Brain v4.0 — Open-World Gemini AI Right-Hemisphere Engine (Admin-Protected).
======================================================================================
- Permanent Dual-Persistence for Gemini API Key: saved in BOTH local private SQLite
  (`gemini_brain_config_v1`) AND private file `cache/gemini_secret.json` (gitignored,
  never overwritten by git deploy), with `GEMINI_API_KEY` env var fallback.
- NEVER exposes raw API key in any HTTP response or frontend file.
- Supports BOTH Macro-level reasoning AND Named-Stock (đích danh cổ phiếu) analysis
  using live BCTC + Wyckoff + Trading metrics anchored to Left-Hemisphere guardrails.
- Robust Gemini REST caller: handles Gemini 2.5 thinking token budget, auto-fallback
  across models, and returns exact Google error diagnostics if a key/quota fails.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests
import db_store
from security_utils import get_logger, validate_ticker

logger = get_logger("gemini_brain")

VN_TZ = timezone(timedelta(hours=7))
CONFIG_KEY = "gemini_brain_config_v1"
LATEST_THESIS_KEY = "gemini_brain_latest_v1"
SECRET_FILE = Path(__file__).resolve().parent / "cache" / "gemini_secret.json"
ALLOWED_MODELS = ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.5-pro")
DEFAULT_MODEL = "gemini-2.5-flash"
CACHE_TTL_SEC = 6 * 3600  # 6 hours

# Dedicated fast session WITHOUT retry-backoff on 429/503 (prevents Nginx 504 timeouts!)
_HTTP = requests.Session()


def _now_vn_str() -> str:
    return datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y")


def mask_api_key(key: str) -> str:
    k = (key or "").strip()
    if len(k) <= 8:
        return "****" if k else ""
    return f"{k[:4]}...{k[-4:]}"


def _read_secret_file() -> dict[str, Any]:
    try:
        if SECRET_FILE.exists():
            data = json.loads(SECRET_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def _write_secret_file(payload: dict[str, Any]) -> None:
    try:
        SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
        SECRET_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            os.chmod(SECRET_FILE, 0o600)
        except OSError:
            pass
    except Exception as exc:
        logger.warning("Could not write gemini secret file: %s", exc)


def get_config(include_secret: bool = False) -> dict[str, Any]:
    snap = db_store.macro_db.get_source_snapshot(CONFIG_KEY)
    stored = snap.get("data") if isinstance(snap, dict) and isinstance(snap.get("data"), dict) else {}
    file_cfg = _read_secret_file()

    # Priority: SQLite -> Private file backup -> Environment variable (NEVER lost!)
    raw_key = (
        str(stored.get("api_key") or "").strip()
        or str(file_cfg.get("api_key") or "").strip()
        or str(os.environ.get("GEMINI_API_KEY") or "").strip()
    )
    model = str(stored.get("model") or file_cfg.get("model") or DEFAULT_MODEL).strip()
    if model not in ALLOWED_MODELS:
        model = DEFAULT_MODEL
    enabled_flag = stored.get("enabled") if "enabled" in stored else file_cfg.get("enabled", True)
    enabled = bool(enabled_flag) and bool(raw_key)
    out: dict[str, Any] = {
        "configured": bool(raw_key),
        "enabled": enabled,
        "model": model,
        "allowed_models": list(ALLOWED_MODELS),
        "masked_key": mask_api_key(raw_key),
        "updated_at_vn": stored.get("updated_at_vn") or file_cfg.get("updated_at_vn") or "",
        "persistent_backup": SECRET_FILE.exists() or bool(os.environ.get("GEMINI_API_KEY")),
    }
    if include_secret:
        out["api_key"] = raw_key
    return out


def save_config(
    *,
    api_key: str | None = None,
    model: str | None = None,
    enabled: bool | None = None,
    clear_key: bool = False,
) -> dict[str, Any]:
    cur = get_config(include_secret=True)
    new_key = "" if clear_key else (api_key.strip() if api_key is not None and api_key.strip() else cur.get("api_key", ""))
    if new_key and len(new_key) < 16:
        raise ValueError("Gemini API Key không hợp lệ (quá ngắn).")
    new_model = (model or cur.get("model") or DEFAULT_MODEL).strip()
    if new_model not in ALLOWED_MODELS:
        new_model = DEFAULT_MODEL
    new_enabled = bool(enabled) if enabled is not None else bool(new_key)

    payload = {
        "api_key": new_key,
        "model": new_model,
        "enabled": new_enabled and bool(new_key),
        "updated_at_vn": _now_vn_str(),
    }
    # Dual-persist: SQLite + private file backup (survives DB rebuilds & git deploys!)
    db_store.macro_db.save_source_snapshot(
        CONFIG_KEY,
        payload,
        latest_date=datetime.now(VN_TZ).strftime("%Y-%m-%d"),
    )
    _write_secret_file(payload)
    return get_config(include_secret=False)


def get_latest_cached_thesis() -> dict[str, Any] | None:
    snap = db_store.macro_db.get_source_snapshot(LATEST_THESIS_KEY)
    data = snap.get("data") if isinstance(snap, dict) else None
    return data if isinstance(data, dict) and data.get("executive_thesis") else None


def _extract_google_error(resp: Any) -> str:
    try:
        err = (resp.json() or {}).get("error") or {}
        msg = str(err.get("message") or "").strip()
        if msg:
            return msg[:220]
    except Exception:
        pass
    return f"HTTP {resp.status_code}"


def _call_gemini_rest(
    api_key: str,
    model: str,
    prompt: str,
    *,
    timeout_sec: float = 28.0,
    is_ping: bool = False,
) -> tuple[str, str]:
    """Call Gemini REST API with thinking-budget safety & automatic model fallback."""
    candidates = [model] + [m for m in ("gemini-2.5-flash", "gemini-2.0-flash") if m != model]
    last_err = "Không thể kết nối Gemini API."

    for m_name in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m_name}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        }
        gen_cfg: dict[str, Any] = {
            "temperature": 0.25 if is_ping else 0.35,
            "maxOutputTokens": 256 if is_ping else 4096,
            "responseMimeType": "application/json",
        }
        # Prevent Gemini 2.5 thinking tokens from consuming the entire output budget!
        if "2.5" in m_name:
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 0 if is_ping else 512}

        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg,
        }
        try:
            resp = _HTTP.post(url, headers=headers, json=body, timeout=timeout_sec)
        except Exception as exc:
            last_err = f"Lỗi mạng khi gọi Gemini ({m_name}): {exc}"
            continue

        if resp.status_code == 200:
            data = resp.json()
            cands = data.get("candidates") or []
            if not cands:
                last_err = f"Gemini ({m_name}) không trả về nội dung."
                continue
            parts = ((cands[0].get("content") or {}).get("parts") or [])
            # Skip thought parts if present, keep final answer text
            text = "".join(str(p.get("text") or "") for p in parts if not p.get("thought")).strip()
            if not text:
                text = "".join(str(p.get("text") or "") for p in parts).strip()
            if text:
                return text, m_name
            last_err = f"Phản hồi từ Gemini ({m_name}) bị rỗng."
            continue

        detail = _extract_google_error(resp)
        if resp.status_code in (400, 403):
            # If thinkingConfig unsupported on a variant, retry without thinkingConfig once
            if "thinking" in detail.lower() and "thinkingConfig" in gen_cfg:
                gen_cfg.pop("thinkingConfig", None)
                try:
                    r2 = _HTTP.post(url, headers=headers, json=body, timeout=timeout_sec)
                    if r2.status_code == 200:
                        parts = (((r2.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                        text = "".join(str(p.get("text") or "") for p in parts).strip()
                        if text:
                            return text, m_name
                except Exception:
                    pass
            raise ValueError(f"Gemini API Key / Quyền truy cập lỗi ({resp.status_code}): {detail}")
        if resp.status_code in (404, 429, 500, 503):
            last_err = f"Model {m_name} báo lỗi ({resp.status_code}): {detail}"
            continue
        last_err = f"Gemini API trả về HTTP {resp.status_code}: {detail}"

    raise RuntimeError(last_err)


def test_gemini_connection() -> dict[str, Any]:
    cfg = get_config(include_secret=True)
    if not cfg.get("api_key"):
        raise ValueError("Chưa nhập Gemini API Key.")
    raw, used_model = _call_gemini_rest(
        cfg["api_key"],
        cfg["model"],
        'Trả về JSON duy nhất: {"ok": true, "message": "Kết nối Gemini CIO Brain thành công!"}',
        timeout_sec=10.0,
        is_ping=True,
    )
    return {"ok": True, "model": used_model, "raw_ok": "ok" in raw.lower(), "checked_at_vn": _now_vn_str()}


def _gather_named_stock_context(ticker: str) -> str:
    """Gather real live BCTC + Trading/Technical context for a specific stock ticker."""
    try:
        tk = validate_ticker(ticker)
    except ValueError:
        return ""
    lines: list[str] = [f"\nDỮ LIỆU THỰC TẾ MÃ CỔ PHIẾU ĐÍCH DANH: {tk}"]
    try:
        import bctc_macro_engine as bme
        bundle = bme.load_company_bundle(tk)
        if bundle:
            an = bme.analyze_company_with_macro(bundle)
            val = an.get("valuation") or {}
            lines.append(
                f"- BCTC ({tk}): Điểm {an.get('total_score')}/100 · Khuyến nghị hệ thống: {an.get('recommendation')} · "
                f"Giá: {val.get('current_price')} · Định giá hợp lý: {val.get('fair_value')} (Upside {val.get('upside_pct')}%) · "
                f"P/E: {val.get('pe')} · P/B: {val.get('pb')} · ROE: {val.get('roe')}%"
            )
    except Exception:
        pass
    try:
        import trading_pro_engine as tpe
        tr = tpe.analyze_trading_ticker(tk)
        if tr and tr.get("available"):
            lines.append(
                f"- Kỹ thuật Trading ({tk}): Giá {tr.get('close')} ({tr.get('pct_1d')}%) · Xu hướng: {tr.get('trend_label')} · "
                f"RSI14: {tr.get('rsi14')} · EMA34/89/200: {tr.get('ema34')}/{tr.get('ema89')}/{tr.get('ema200')} · "
                f"Tín hiệu: {tr.get('signal_label')}"
            )
    except Exception:
        pass
    return "\n".join(lines) if len(lines) > 1 else f"\nMÃ CỔ PHIẾU ĐƯỢC HỎI ĐÍCH DANH: {tk} (phân tích theo đặc thù ngành & vĩ mô hiện tại)."


def _build_cio_prompt(payload: dict[str, Any], custom_question: str = "", ticker: str = "") -> tuple[str, int, str]:
    brain = payload.get("macro_brain") or {}
    reg = brain.get("regime") or {}
    alloc = brain.get("allocation") or {}
    val = brain.get("valuation_anchor") or {}
    ll = brain.get("leading_vs_lagging") or {}
    exp = brain.get("derivatives_expiry") or {}
    swan = brain.get("black_swan_radar") or {}
    max_eq = int(alloc.get("max_equity_pct") or 20)

    # Auto-detect 3-letter VN ticker if user typed it in custom_question or ticker box
    clean_tk = (ticker or "").strip().upper()
    if not clean_tk and custom_question:
        m_tk = re.search(r"\b([A-Z]{3})\b", custom_question.upper())
        if m_tk and m_tk.group(1) not in ("USD", "VND", "FED", "CPI", "PCE", "PMI", "DXY", "GDP", "SBV", "FOM", "ATC", "VNX", "ETF", "ERP"):
            clean_tk = m_tk.group(1)

    stock_block = _gather_named_stock_context(clean_tk) if clean_tk else ""

    headlines: list[str] = []
    news = payload.get("news") or {}
    if isinstance(news, dict):
        for bucket in news.values():
            if isinstance(bucket, list):
                for art in bucket:
                    t = str((art or {}).get("title") or "").strip()
                    if t and t not in headlines:
                        headlines.append(t)
                    if len(headlines) >= 12:
                        break
            if len(headlines) >= 12:
                break

    chain_lines = [
        f"- Nấc {x.get('step')} ({x.get('title')}): {x.get('metric')} -> {x.get('status')}"
        for x in (brain.get("transmission_chain") or [])
    ]

    q_block = (
        f"\nCÂU HỎI RIÊNG TỪ CHỦ QUỸ (BẮT BUỘC TRẢ LỜI TRỌNG TÂM): {custom_question.strip()[:400]}\n"
        if custom_question.strip() else ""
    )

    prompt = f"""Bạn là Giám đốc Đầu tư (CIO) vĩ mô & chứng khoán Việt Nam 20 năm kinh nghiệm.
Hãy phân tích chuyên sâu, tư duy linh hoạt, kết nối chuỗi nhân quả vĩ mô -> ngành -> cổ phiếu đích danh từ dữ liệu thực tế dưới đây.

RÀNG BUỘC KỶ LUẬT CỨNG TỪ BÁN CẦU TRÁI (TUYỆT ĐỐI KHÔNG ĐƯỢC PHÁ VỠ):
- Chế độ Vĩ mô hiện tại: {reg.get('label', 'N/A')}
- Trần tỷ trọng Cổ phiếu VN tối đa: <= {max_eq}% (KHÔNG BAO GIỜ xúi mua vượt {max_eq}% hay dùng margin khi chế độ đang phòng thủ!)
- Chỉ báo Đi trước vs Quá khứ: Leading {ll.get('leading_score')}/100 vs Lagging {ll.get('lagging_score')}/100
- Định giá VN: P/E {val.get('vni_pe')}x · Gửi 12T {val.get('deposit_12m_pct')}% · ERP {val.get('erp_pct')}% · Vay BĐS ~{val.get('bds_float_rate_pct')}%
- Phái sinh VN30F1M: {exp.get('window_label', '')} | {exp.get('bias_label', '')}
- Cầu truyền dẫn 5 nấc:
{chr(10).join(chain_lines)}
- Xúc tác tin nóng mới nhất ({swan.get('mood', '')}):
{chr(10).join('- ' + h for h in headlines[:12])}
{stock_block}
{q_block}
Trả về ĐÚNG 1 JSON object tiếng Việt sắc bén, thực chiến (không markdown thừa) theo schema:
{{
  "executive_thesis": "Luận điểm CIO tổng hợp sâu sắc 3-4 câu (nếu có mã cổ phiếu đích danh, phải đánh giá thẳng mã đó trong bối cảnh vĩ mô hiện tại: Nên Mua/Canh gom/Đứng ngoài & vùng giá lý do)",
  "hidden_risks": ["Rủi ro ẩn / thiên nga đen 1", "Rủi ro ẩn 2"],
  "hidden_opportunities": ["Cơ hội bất đối xứng / ngành hoặc mã hưởng lợi 1", "Cơ hội 2"],
  "contrarian_view": "1-2 câu góc nhìn phản biện ngược đám đông",
  "action_plan_7d": "Kế hoạch hành động cụ thể trong 7 ngày tới, tuân thủ tuyệt đối trần CP <= {max_eq}%"
}}"""
    return prompt, max_eq, clean_tk


def _parse_json_response(raw_text: str) -> dict[str, Any]:
    txt = (raw_text or "").strip()
    m = re.search(r"\{.*\}", txt, re.S)
    if m:
        txt = m.group(0)
    data = json.loads(txt)
    if not isinstance(data, dict):
        raise ValueError("Phản hồi AI không phải JSON object.")
    return {
        "executive_thesis": str(data.get("executive_thesis") or "").strip(),
        "hidden_risks": [str(x).strip() for x in (data.get("hidden_risks") or []) if str(x).strip()][:3],
        "hidden_opportunities": [str(x).strip() for x in (data.get("hidden_opportunities") or []) if str(x).strip()][:3],
        "contrarian_view": str(data.get("contrarian_view") or "").strip(),
        "action_plan_7d": str(data.get("action_plan_7d") or "").strip(),
    }


def run_open_world_reasoning(
    payload: dict[str, Any],
    custom_question: str = "",
    ticker: str = "",
    force: bool = False,
) -> dict[str, Any]:
    """Run live Gemini Open-World reasoning (Macro + optional named stock ticker)."""
    cfg = get_config(include_secret=True)
    if not cfg.get("configured") or not cfg.get("enabled"):
        return {
            "available": False,
            "configured": cfg.get("configured", False),
            "message": "Chưa cấu hình Gemini API Key trong mục 🔒 Admin.",
        }

    q_clean = (custom_question or "").strip()[:400]
    tk_clean = (ticker or "").strip().upper()[:10]
    if not force and not q_clean and not tk_clean:
        cached = get_latest_cached_thesis()
        if cached and (time.time() - float(cached.get("ts") or 0)) < CACHE_TTL_SEC:
            return {**cached, "from_cache": True}

    prompt, max_eq, resolved_tk = _build_cio_prompt(payload, custom_question=q_clean, ticker=tk_clean)
    raw, used_model = _call_gemini_rest(cfg["api_key"], cfg["model"], prompt)
    parsed = _parse_json_response(raw)

    result = {
        "available": True,
        "configured": True,
        "model": used_model,
        "generated_at_vn": _now_vn_str(),
        "ts": time.time(),
        "guardrail_max_equity_pct": max_eq,
        "custom_question": q_clean,
        "target_ticker": resolved_tk,
        "from_cache": False,
        **parsed,
    }

    if not q_clean and not resolved_tk:
        try:
            db_store.macro_db.save_source_snapshot(
                LATEST_THESIS_KEY,
                result,
                latest_date=datetime.now(VN_TZ).strftime("%Y-%m-%d"),
            )
        except Exception:
            pass

    return result
