"""
CIO Macro Brain v3.5 — Open-World Gemini AI Right-Hemisphere Engine (Admin-Protected).
======================================================================================
- Stores the user's Gemini API Key ONLY in local private SQLite (`gemini_brain_config_v1`)
  and NEVER exposes the raw key in any HTTP response or frontend file.
- Strictly requires Admin PIN authentication for saving, deleting, testing, or triggering
  live Gemini API calls (visitors only read the cached thesis, burning 0 quota).
- Enforces Left-Hemisphere Hard Guardrails: Gemini provides deep, unbounded causal
  reasoning (hidden risks, contrarian views, black swans, custom questions) while
  remaining anchored to live verified numbers and equity caps.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import db_store
from security_utils import build_pooled_session, get_logger

logger = get_logger("gemini_brain")

VN_TZ = timezone(timedelta(hours=7))
CONFIG_KEY = "gemini_brain_config_v1"
LATEST_THESIS_KEY = "gemini_brain_latest_v1"
ALLOWED_MODELS = ("gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash")
DEFAULT_MODEL = "gemini-2.5-flash"
CACHE_TTL_SEC = 6 * 3600  # 6 hours

_HTTP = build_pooled_session(pool_connections=4, pool_maxsize=6)


def _now_vn_str() -> str:
    return datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y")


def mask_api_key(key: str) -> str:
    k = (key or "").strip()
    if len(k) <= 8:
        return "****" if k else ""
    return f"{k[:4]}...{k[-4:]}"


def get_config(include_secret: bool = False) -> dict[str, Any]:
    snap = db_store.macro_db.get_source_snapshot(CONFIG_KEY)
    stored = snap.get("data") if isinstance(snap, dict) and isinstance(snap.get("data"), dict) else {}
    raw_key = str(stored.get("api_key") or "").strip()
    model = str(stored.get("model") or DEFAULT_MODEL).strip()
    if model not in ALLOWED_MODELS:
        model = DEFAULT_MODEL
    enabled = bool(stored.get("enabled", True)) and bool(raw_key)
    out: dict[str, Any] = {
        "configured": bool(raw_key),
        "enabled": enabled,
        "model": model,
        "allowed_models": list(ALLOWED_MODELS),
        "masked_key": mask_api_key(raw_key),
        "updated_at_vn": stored.get("updated_at_vn") or "",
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
    db_store.macro_db.save_source_snapshot(
        CONFIG_KEY,
        payload,
        latest_date=datetime.now(VN_TZ).strftime("%Y-%m-%d"),
    )
    return get_config(include_secret=False)


def get_latest_cached_thesis() -> dict[str, Any] | None:
    snap = db_store.macro_db.get_source_snapshot(LATEST_THESIS_KEY)
    data = snap.get("data") if isinstance(snap, dict) else None
    return data if isinstance(data, dict) and data.get("executive_thesis") else None


def _call_gemini_rest(api_key: str, model: str, prompt: str, timeout_sec: float = 22.0) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.35,
            "maxOutputTokens": 1200,
            "responseMimeType": "application/json",
        },
    }
    resp = _HTTP.post(url, headers=headers, json=body, timeout=timeout_sec)
    if resp.status_code == 400 or resp.status_code == 403:
        raise ValueError("Gemini API Key không hợp lệ hoặc chưa được bật quyền gọi API.")
    if resp.status_code == 429:
        raise RuntimeError("Gemini API đang chạm giới hạn tần suất (429). Vui lòng thử lại sau 1 phút.")
    if resp.status_code != 200:
        raise RuntimeError(f"Gemini API trả về HTTP {resp.status_code}.")
    data = resp.json()
    cands = data.get("candidates") or []
    if not cands:
        raise RuntimeError("Gemini không trả về nội dung phân tích.")
    parts = ((cands[0].get("content") or {}).get("parts") or [])
    text = "".join(str(p.get("text") or "") for p in parts).strip()
    if not text:
        raise RuntimeError("Phản hồi từ Gemini bị rỗng.")
    return text


def test_gemini_connection() -> dict[str, Any]:
    cfg = get_config(include_secret=True)
    if not cfg.get("api_key"):
        raise ValueError("Chưa nhập Gemini API Key.")
    raw = _call_gemini_rest(
        cfg["api_key"],
        cfg["model"],
        'Trả về JSON duy nhất: {"ok": true, "message": "Kết nối Gemini CIO Brain thành công!"}',
        timeout_sec=12.0,
    )
    return {"ok": True, "model": cfg["model"], "raw_ok": "ok" in raw.lower(), "checked_at_vn": _now_vn_str()}


def _build_cio_prompt(payload: dict[str, Any], custom_question: str = "") -> tuple[str, int]:
    brain = payload.get("macro_brain") or {}
    reg = brain.get("regime") or {}
    alloc = brain.get("allocation") or {}
    val = brain.get("valuation_anchor") or {}
    ll = brain.get("leading_vs_lagging") or {}
    exp = brain.get("derivatives_expiry") or {}
    swan = brain.get("black_swan_radar") or {}
    max_eq = int(alloc.get("max_equity_pct") or 20)

    # Collect latest 12 news headlines cleanly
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

    prompt = f"""Bạn là Giám đốc Đầu tư (CIO) vĩ mô & chứng khoán Việt Nam 20 năm kinh nghiệm (phong cách Ray Dalio × Stanley Druckenmiller).
Hãy phân tích chuyên sâu, tư duy linh hoạt, kết nối chuỗi nhân quả bậc 2–3 từ dữ liệu thực tế dưới đây.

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
{q_block}
Trả về ĐÚNG 1 JSON object tiếng Việt sắc bén, thực chiến (không markdown thừa) theo schema:
{{
  "executive_thesis": "Luận điểm CIO tổng hợp sâu sắc 3-4 câu, trả lời thẳng trọng tâm & giải thích chuỗi nhân quả bậc 2-3",
  "hidden_risks": ["Rủi ro ẩn / thiên nga đen 1", "Rủi ro ẩn 2"],
  "hidden_opportunities": ["Cơ hội bất đối xứng / ngành hưởng lợi ngầm 1", "Cơ hội 2"],
  "contrarian_view": "1-2 câu góc nhìn phản biện ngược đám đông",
  "action_plan_7d": "Kế hoạch hành động cụ thể trong 7 ngày tới, tuân thủ tuyệt đối trần CP <= {max_eq}%"
}}"""
    return prompt, max_eq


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
    force: bool = False,
) -> dict[str, Any]:
    """Run live Gemini Open-World reasoning (or return fresh 6h cache when no custom question)."""
    cfg = get_config(include_secret=True)
    if not cfg.get("configured") or not cfg.get("enabled"):
        return {
            "available": False,
            "configured": cfg.get("configured", False),
            "message": "Chưa cấu hình Gemini API Key trong mục 🔒 Admin.",
        }

    q_clean = (custom_question or "").strip()[:400]
    if not force and not q_clean:
        cached = get_latest_cached_thesis()
        if cached and (time.time() - float(cached.get("ts") or 0)) < CACHE_TTL_SEC:
            return {**cached, "from_cache": True}

    prompt, max_eq = _build_cio_prompt(payload, custom_question=q_clean)
    raw = _call_gemini_rest(cfg["api_key"], cfg["model"], prompt)
    parsed = _parse_json_response(raw)

    result = {
        "available": True,
        "configured": True,
        "model": cfg["model"],
        "generated_at_vn": _now_vn_str(),
        "ts": time.time(),
        "guardrail_max_equity_pct": max_eq,
        "custom_question": q_clean,
        "from_cache": False,
        **parsed,
    }

    # Cache standard (non-custom) daily thesis so all visitors read it with 0 extra API calls
    if not q_clean:
        try:
            db_store.macro_db.save_source_snapshot(
                LATEST_THESIS_KEY,
                result,
                latest_date=datetime.now(VN_TZ).strftime("%Y-%m-%d"),
            )
        except Exception:
            pass

    return result
