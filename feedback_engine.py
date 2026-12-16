"""
Community Feedback & Comments Engine (hoainguyen — VĨ MÔ PULSE).
=================================================================
- Public visitors can submit feedback / suggestions / comments cleanly.
- Admin (authenticated via X-Admin-Pin) can delete/moderate any comment.
- Stored permanently in SQLite (`community_feedback_v1`, synced with Turso if enabled).
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import db_store

VN_TZ = timezone(timedelta(hours=7))
FEEDBACK_STATE_KEY = "community_feedback_v1"
VALID_CATEGORIES = ("Góp ý tính năng", "Báo lỗi dữ liệu", "Thảo luận vĩ mô", "Khác")


def _now_vn_str() -> str:
    return datetime.now(VN_TZ).strftime("%H:%M · %d/%m/%Y")


def _sanitize_text(text: str, max_len: int) -> str:
    s = re.sub(r"<[^>]+>", "", str(text or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:max_len]


def get_feedback_list(limit: int = 100) -> list[dict[str, Any]]:
    snap = db_store.macro_db.get_source_snapshot(FEEDBACK_STATE_KEY)
    stored = snap.get("data") if isinstance(snap, dict) else None
    if isinstance(stored, dict) and isinstance(stored.get("items"), list):
        return list(stored["items"])[:limit]
    return []


def add_feedback(
    *,
    author: str = "",
    content: str = "",
    category: str = "Góp ý tính năng",
) -> dict[str, Any]:
    clean_content = _sanitize_text(content, 800)
    if len(clean_content) < 3:
        raise ValueError("Nội dung góp ý / bình luận quá ngắn (tối thiểu 3 ký tự).")
    clean_author = _sanitize_text(author, 50) or "Nhà đầu tư ẩn danh"
    clean_cat = category if category in VALID_CATEGORIES else "Góp ý tính năng"

    items = get_feedback_list(limit=200)
    new_item = {
        "id": f"fb_{int(time.time() * 1000)}_{len(items)}",
        "author": clean_author,
        "category": clean_cat,
        "content": clean_content,
        "created_at_vn": _now_vn_str(),
    }
    items.insert(0, new_item)
    items = items[:200]
    db_store.macro_db.save_source_snapshot(
        FEEDBACK_STATE_KEY,
        {"items": items, "updated_at_vn": _now_vn_str()},
        latest_date=datetime.now(VN_TZ).strftime("%Y-%m-%d"),
    )
    return {"item": new_item, "items": items, "total": len(items)}


def delete_feedback(comment_id: str) -> dict[str, Any]:
    cid = str(comment_id or "").strip()
    if not cid:
        raise ValueError("Thiếu mã bình luận cần xóa.")
    items = get_feedback_list(limit=200)
    new_items = [it for it in items if str(it.get("id")) != cid]
    db_store.macro_db.save_source_snapshot(
        FEEDBACK_STATE_KEY,
        {"items": new_items, "updated_at_vn": _now_vn_str()},
        latest_date=datetime.now(VN_TZ).strftime("%Y-%m-%d"),
    )
    return {"deleted": len(new_items) < len(items), "items": new_items, "total": len(new_items)}
