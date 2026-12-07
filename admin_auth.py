"""
VĨ MÔ PULSE — Admin PIN Authentication & Read-Only Guest Protection
Protects write operations (Blacklist, Rumor Hub, Telegram 24/7 Config)
while keeping the entire terminal freely readable for guests/community.
"""

from __future__ import annotations

import hmac
import os
from typing import Any

from security_utils import get_logger

logger = get_logger("admin_auth")

DEFAULT_LOCAL_PIN = "1989"


def get_configured_pin() -> tuple[str, bool]:
    """Return (pin_value, is_custom_env_pin)."""
    env_pin = (os.environ.get("VIMO_ADMIN_PIN") or "").strip()
    if env_pin:
        return env_pin, True
    return DEFAULT_LOCAL_PIN, False


def verify_pin(candidate: str | None) -> bool:
    """Constant-time verification of Admin PIN."""
    cand = (candidate or "").strip()
    if not cand:
        return False
    expected, _ = get_configured_pin()
    return hmac.compare_digest(cand.encode("utf-8"), expected.encode("utf-8"))


def get_auth_status(candidate: str | None = None) -> dict[str, Any]:
    _, is_custom = get_configured_pin()
    return {
        "authenticated": verify_pin(candidate),
        "custom_pin_set": is_custom,
        "hint": (
            "Mã PIN Admin tùy chỉnh đã được kích hoạt."
            if is_custom
            else "Khuyến nghị đặt biến môi trường VIMO_ADMIN_PIN trên VPS để tăng cường bảo mật."
        ),
    }
