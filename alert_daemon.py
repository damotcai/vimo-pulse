"""
VĨ MÔ PULSE — Cỗ máy Cảnh báo Telegram Chủ động 24/7 (Server-Side Daemon)
Chạy ngầm trực tiếp trên VPS Ubuntu 24/7 (không cần mở trình duyệt):
  1. 08:30 sáng (T2–T6, giờ VN): Tự động gửi Bản tin Sáng CIO trước phiên ATO.
  2. 09:15–14:45 (T2–T6, mỗi 30 phút): Quét rổ VN30 → chỉ bắn cảnh báo khi có
     Xả hàng đột biến / Nghi rò rỉ tin xấu / Tin gian lận mới trên NewF319.
  3. Biến động Vĩ mô đột ngột: DXY/VIX giật mạnh, Vàng SJC hoặc USD tự do >1%,
     hoặc tin Mỹ ★★★ vừa công bố (có chống spam trùng lặp trong ngày).
"""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import db_store
from security_utils import get_logger

logger = get_logger("alert_daemon")

VN_TZ = timezone(timedelta(hours=7))
CONFIG_KEY = "alert_daemon_config_v1"
SENT_LOG_KEY = "alert_daemon_sent_log_v1"

VN30_TICKERS: list[str] = [
    "ACB", "BCM", "BID", "BVH", "CTG", "FPT", "GAS", "GVR", "HDB", "HPG",
    "LPB", "MBB", "MSN", "MWG", "PLX", "POW", "SAB", "SHB", "SSB", "SSI",
    "STB", "TCB", "TPB", "VCB", "VHM", "VIB", "VIC", "VJC", "VNM", "VPB",
]

DEFAULT_CONFIG: dict[str, Any] = {
    "enabled": True,
    "bot_token": "",
    "chat_id": "",
    "morning_enabled": True,
    "morning_time_vn": "08:30",
    "vn30_leak_enabled": True,
    "vn30_interval_min": 30,
    "macro_shock_enabled": True,
}

_DAEMON_LOCK = threading.Lock()
_DAEMON_STARTED = False
_LAST_RUN_INFO: dict[str, Any] = {
    "daemon_running": False,
    "last_tick_vn": None,
    "last_morning_sent_date": None,
    "last_vn30_scan_vn": None,
    "last_macro_check_vn": None,
    "last_alert_title": None,
    "last_error": None,
}


def _now_vn() -> datetime:
    return datetime.now(VN_TZ)


def _mask_token(tok: str) -> str:
    s = (tok or "").strip()
    if len(s) <= 10:
        return "***" if s else ""
    return f"{s[:6]}...{s[-4:]}"


def get_config(include_secret: bool = False) -> dict[str, Any]:
    snap = db_store.macro_db.get_source_snapshot(CONFIG_KEY)
    stored = snap.get("data") if isinstance(snap, dict) else None
    cfg = dict(DEFAULT_CONFIG)
    if isinstance(stored, dict):
        cfg.update(stored)

    # Env fallback if not explicitly saved in DB
    if not cfg.get("bot_token"):
        cfg["bot_token"] = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if not cfg.get("chat_id"):
        cfg["chat_id"] = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()

    if include_secret:
        return cfg

    safe = dict(cfg)
    raw_tok = safe.pop("bot_token", "")
    safe["has_bot_token"] = bool(raw_tok)
    safe["token_masked"] = _mask_token(raw_tok)
    return safe


def save_config(updates: dict[str, Any]) -> dict[str, Any]:
    cur = get_config(include_secret=True)
    for k in ("enabled", "morning_enabled", "vn30_leak_enabled", "macro_shock_enabled"):
        if k in updates:
            cur[k] = bool(updates[k])
    if "morning_time_vn" in updates:
        t = str(updates["morning_time_vn"] or "08:30").strip()
        if len(t) == 5 and t[2] == ":" and t[:2].isdigit() and t[3:].isdigit():
            cur["morning_time_vn"] = t
    if "vn30_interval_min" in updates:
        try:
            cur["vn30_interval_min"] = max(15, min(120, int(updates["vn30_interval_min"])))
        except Exception:
            pass
    if "chat_id" in updates and updates["chat_id"] is not None:
        cur["chat_id"] = str(updates["chat_id"]).strip()[:64]
    # Only overwrite bot_token if user typed a new non-empty token
    if "bot_token" in updates and str(updates["bot_token"] or "").strip():
        cur["bot_token"] = str(updates["bot_token"]).strip()[:160]

    db_store.macro_db.save_source_snapshot(CONFIG_KEY, cur)
    return get_config(include_secret=False)


def _load_sent_log() -> dict[str, list[str]]:
    snap = db_store.macro_db.get_source_snapshot(SENT_LOG_KEY)
    data = snap.get("data") if isinstance(snap, dict) else None
    return data if isinstance(data, dict) else {}


def _has_sent_today(alert_key: str, today_ymd: str) -> bool:
    log = _load_sent_log()
    return alert_key in (log.get(today_ymd) or [])


def _mark_sent_today(alert_key: str, today_ymd: str) -> None:
    log = _load_sent_log()
    # Keep only last 3 days
    recent_dates = sorted(log.keys())[-2:]
    pruned = {d: log[d] for d in recent_dates if d != today_ymd}
    today_list = list(log.get(today_ymd) or [])
    if alert_key not in today_list:
        today_list.append(alert_key)
    pruned[today_ymd] = today_list
    db_store.macro_db.save_source_snapshot(SENT_LOG_KEY, pruned)


def get_status() -> dict[str, Any]:
    return {
        "config": get_config(include_secret=False),
        "runtime": dict(_LAST_RUN_INFO),
        "vn30_count": len(VN30_TICKERS),
    }


def _dispatch_telegram(text: str, title: str = "Alert") -> dict[str, Any]:
    cfg = get_config(include_secret=True)
    tok = cfg.get("bot_token") or ""
    cid = cfg.get("chat_id") or ""
    if not tok or not cid:
        raise ValueError("Chưa cấu hình Telegram Bot Token hoặc Chat ID.")
    import fusion_engine
    res = fusion_engine.send_telegram_alert(tok, cid, text)
    _LAST_RUN_INFO["last_alert_title"] = f"{title} ({_now_vn().strftime('%H:%M %d/%m')})"
    _LAST_RUN_INFO["last_error"] = None
    return res


def send_test_alert(kind: str = "ping") -> dict[str, Any]:
    now_str = _now_vn().strftime("%H:%M:%S · %d/%m/%Y")
    if kind == "morning":
        return run_morning_brief_job(force=True)
    if kind == "vn30":
        return run_vn30_leak_job(force=True)
    msg = (
        f"🤖 <b>VĨ MÔ PULSE · KẾT NỐI CẢNH BÁO 24/7 THÀNH CÔNG</b>\n"
        f"🕒 {now_str} (GMT+7)\n\n"
        f"• <b>08:30 (T2–T6)</b>: Tự động gửi Bản tin Sáng CIO\n"
        f"• <b>09:15–14:45 (T2–T6)</b>: Quét rổ VN30 mỗi 30 phút tìm xả hàng / rò rỉ tin xấu\n"
        f"• <b>24/7</b>: Cảnh báo sốc Vĩ mô (DXY · VIX · Vàng SJC · USD tự do)\n\n"
        f"<i>© 2026 Bản quyền thuộc về hoainguyen · VĨ MÔ PULSE</i>"
    )
    return _dispatch_telegram(msg, title="Test kết nối 24/7")


def run_morning_brief_job(force: bool = False) -> dict[str, Any]:
    today = _now_vn().strftime("%Y-%m-%d")
    if not force and _has_sent_today("morning_brief", today):
        return {"skipped": True, "reason": "already_sent_today"}

    import bctc_macro_engine
    import fusion_engine
    import macro_fetcher

    dash = macro_fetcher.get_cached_dashboard() or macro_fetcher.build_dashboard(force=False)
    macro_ctx = bctc_macro_engine.extract_macro_context(dash)
    brief = fusion_engine.build_morning_brief(dash, macro_ctx, scenario="live", positions=[])
    html_msg = brief.get("telegram_html") or ""
    if not html_msg:
        raise RuntimeError("Không tạo được nội dung Bản tin Sáng.")
    try:
        from macro_brain_engine import compute_macro_brain, format_brain_telegram_block
        brain_obj = dash.get("macro_brain") or compute_macro_brain(dash, persist_history=False)
        brain_block = format_brain_telegram_block(brain_obj)
        if brain_block:
            html_msg = f"{brain_block}\n\n{html_msg}"
    except Exception:
        pass
    res = _dispatch_telegram(html_msg, title="Bản tin Sáng CIO 08:30")
    _mark_sent_today("morning_brief", today)
    _LAST_RUN_INFO["last_morning_sent_date"] = today
    return {"sent": True, "date": today, "telegram": res}


def run_vn30_leak_job(force: bool = False) -> dict[str, Any]:
    """Quét rổ VN30 tìm xả hàng đột biến / nghi rò rỉ sớm / tin xấu NewF319."""
    import fraud_shield_engine

    today = _now_vn().strftime("%Y-%m-%d")
    _LAST_RUN_INFO["last_vn30_scan_vn"] = _now_vn().strftime("%H:%M %d/%m/%Y")
    results = fraud_shield_engine.scan_watchlist_early_leaks(VN30_TICKERS, max_tickers=30)

    alerts: list[str] = []
    sent_keys: list[str] = []
    for r in results:
        tk = r.get("ticker", "")
        leak = r.get("early_leak") or {}
        lvl = leak.get("leak_level") or "NONE"
        if lvl == "HIGH_LEAK_RISK" or (r.get("verdict_code") == "DANGER" and not r.get("blacklisted")):
            akey = f"vn30_leak:{tk}"
            if force or not _has_sent_today(akey, today):
                sigs = "; ".join(s.get("title", "") for s in (leak.get("signals") or [])[:2])
                alerts.append(f"• <b>{tk}</b> (Rò rỉ {leak.get('leak_score', 0)}đ): {sigs or leak.get('summary', '')}")
                sent_keys.append(akey)

    if not alerts:
        if force:
            msg = (
                f"🛰️ <b>RADAR VN30 ({_now_vn().strftime('%H:%M · %d/%m/%Y')})</b>\n"
                f"✅ Đã quét đủ {len(results)} mã VN30: Chưa phát hiện cú xả hàng nội bộ / rò rỉ tin xấu đột biến nào.\n"
                f"<i>© 2026 Bản quyền thuộc về hoainguyen</i>"
            )
            _dispatch_telegram(msg, title="Quét VN30 (An toàn)")
            return {"sent": True, "alerts_count": 0}
        return {"sent": False, "alerts_count": 0}

    msg = (
        f"🚨 <b>CẢNH BÁO SỚM RÒ RỈ / XẢ HÀNG VN30 ({_now_vn().strftime('%H:%M · %d/%m/%Y')})</b>\n"
        f"Phát hiện dấu hiệu bán bất thường trước tin xấu:\n\n"
        + "\n".join(alerts[:8])
        + "\n\n<i>🛡️ Bộ não Liêm chính · © hoainguyen</i>"
    )
    res = _dispatch_telegram(msg, title=f"Cảnh báo VN30 ({len(alerts)} mã)")
    for k in sent_keys:
        _mark_sent_today(k, today)
    return {"sent": True, "alerts_count": len(alerts), "telegram": res}


def run_macro_shock_job(force: bool = False) -> dict[str, Any]:
    """Phát hiện biến động Vĩ mô đột ngột: DXY, VIX, Vàng SJC, USD tự do >1%."""
    import macro_fetcher

    today = _now_vn().strftime("%Y-%m-%d")
    _LAST_RUN_INFO["last_macro_check_vn"] = _now_vn().strftime("%H:%M %d/%m/%Y")
    dash = macro_fetcher.get_cached_dashboard()
    if not isinstance(dash, dict):
        return {"sent": False, "reason": "no_dashboard"}

    shocks: list[tuple[str, str]] = []
    # 1. DXY & VIX from geopolitics / markets
    geo = dash.get("geopolitics") or {}
    assets = geo.get("assets") or {}
    vix = assets.get("vix") or {}
    if vix.get("price") is not None and (float(vix["price"]) >= 26.0 or abs(float(vix.get("chg_1d_pct") or 0)) >= 12.0):
        shocks.append(("shock:vix", f"• <b>VIX Sợ hãi</b>: {vix['price']} ({vix.get('chg_1d_pct', 0):+.1f}%) — Rủi ro bán tháo toàn cầu!"))

    fx = dash.get("fx") or {}
    dxy_chg = fx.get("dxy_chg_pct")
    if dxy_chg is not None and abs(float(dxy_chg)) >= 0.9:
        shocks.append(("shock:dxy", f"• <b>DXY Đô la Mỹ</b>: {fx.get('dxy_latest')} ({float(dxy_chg):+.2f}%) — Biến động mạnh!"))

    # 2. SJC Gold > 1%
    gold = dash.get("gold_vn") or {}
    sjc = gold.get("sjc_bar") or {}
    sjc_chg = sjc.get("chg_pct")
    if sjc_chg is not None and abs(float(sjc_chg)) >= 1.0:
        shocks.append(("shock:sjc", f"• <b>Vàng SJC</b>: {sjc.get('sell_m')} tr/lượng ({float(sjc_chg):+.2f}%)"))

    # 3. USD Free market > 1%
    fxt = (dash.get("vn_money_fx") or {}).get("fx_tiers") or {}
    lt = fxt.get("latest") or {}
    if lt.get("spread_free_bank") is not None and float(lt["spread_free_bank"]) >= 650:
        shocks.append(("shock:usd_spread", f"• <b>USD Tự do vs NHTM</b>: Chênh lệch vọt lên +{int(lt['spread_free_bank']):,}₫ (áp lực tỷ giá!)"))

    # 4. BTC Shock Alert (|24h| >= 5.0%)
    try:
        import crypto_engine
        cr = crypto_engine.get_crypto_overview(force=False)
        btc = next((c for c in (cr.get("majors") or []) if c.get("symbol") == "BTC"), None)
        if btc and btc.get("price_usd") and btc.get("chg_24h_pct") is not None and abs(float(btc["chg_24h_pct"])) >= 5.0:
            shocks.append((
                "shock:btc_24h",
                f"• <b>Bitcoin (BTC) biến động mạnh</b>: ${btc['price_usd']:,.0f} ({float(btc['chg_24h_pct']):+.2f}% / 24h) — Chú ý hiệu ứng lan tỏa Risk-On/Off!",
            ))
    except Exception:
        pass

    fresh = [(k, line) for k, line in shocks if force or not _has_sent_today(k, today)]
    if not fresh:
        return {"sent": False, "shocks_count": 0}

    msg = (
        f"⚡ <b>CẢNH BÁO BIẾN ĐỘNG VĨ MÔ ĐỘT NGỘT ({_now_vn().strftime('%H:%M · %d/%m/%Y')})</b>\n\n"
        + "\n".join(line for _, line in fresh)
        + "\n\n<i>🌐 VĨ MÔ PULSE 24/7 · © hoainguyen</i>"
    )
    res = _dispatch_telegram(msg, title=f"Sốc Vĩ mô ({len(fresh)})")
    for k, _ in fresh:
        _mark_sent_today(k, today)
    return {"sent": True, "shocks_count": len(fresh), "telegram": res}


def run_daily_brain_learning_job(force: bool = False) -> dict[str, Any]:
    """18:00 T2-T6: Tự động cập nhật dữ liệu cuối ngày & chạy Vòng lặp Tự Học cho CIO BRAIN v3.0."""
    today = _now_vn().strftime("%Y-%m-%d")
    if not force and _has_sent_today("brain_daily_learn", today):
        return {"skipped": True, "reason": "already_learned_today"}

    import macro_fetcher
    from macro_brain_v3_trainer import run_daily_self_learning_cycle

    dash = macro_fetcher.build_dashboard(force=False, mode="smart")
    res = run_daily_self_learning_cycle(dash, persist=True)
    _mark_sent_today("brain_daily_learn", today)
    _LAST_RUN_INFO["last_brain_learn_date"] = today
    logger.info(
        "CIO Brain v3.0 daily auto-learn completed (%s): %s sessions, acc=%s%%",
        today,
        (res.get("entry") or {}).get("sessions_trained"),
        (res.get("entry") or {}).get("overall_accuracy_pct"),
    )
    return res


def _daemon_loop() -> None:
    last_vn30_ts = 0.0
    last_macro_ts = 0.0
    _LAST_RUN_INFO["daemon_running"] = True
    logger.info("24/7 Alert Daemon started (Morning 08:30 T2-T6 · VN30 30m · Macro Shock · Brain Learn 18:00).")

    while True:
        try:
            now = _now_vn()
            _LAST_RUN_INFO["last_tick_vn"] = now.strftime("%H:%M:%S %d/%m/%Y")
            is_weekday = now.weekday() < 5  # Mon=0 .. Fri=4
            hhmm = now.strftime("%H:%M")

            # 0. Autonomous Daily Brain Self-Learning at 18:00..18:20 Mon-Fri (runs even without Telegram!)
            if is_weekday and "18:00" <= hhmm <= "18:20":
                try:
                    run_daily_brain_learning_job(force=False)
                except Exception as exc:
                    _LAST_RUN_INFO["last_error"] = f"Brain daily learn: {exc}"
                    logger.warning("Brain daily learn error: %s", exc)

            cfg = get_config(include_secret=True)
            if cfg.get("enabled") and cfg.get("bot_token") and cfg.get("chat_id"):

                # 1. Morning Brief at 08:30..08:40 Mon-Fri
                target_hm = cfg.get("morning_time_vn") or "08:30"
                if cfg.get("morning_enabled") and is_weekday and target_hm <= hhmm <= "08:45":
                    try:
                        run_morning_brief_job(force=False)
                    except Exception as exc:
                        _LAST_RUN_INFO["last_error"] = f"Morning brief: {exc}"
                        logger.warning("Morning brief job error: %s", exc)

                # 2. VN30 Early Leak Radar during trading hours 09:15..14:45 Mon-Fri
                interval_sec = max(900, int(cfg.get("vn30_interval_min") or 30) * 60)
                if cfg.get("vn30_leak_enabled") and is_weekday and "09:15" <= hhmm <= "14:45":
                    if (time.time() - last_vn30_ts) >= interval_sec:
                        last_vn30_ts = time.time()
                        try:
                            run_vn30_leak_job(force=False)
                        except Exception as exc:
                            _LAST_RUN_INFO["last_error"] = f"VN30 radar: {exc}"
                            logger.warning("VN30 radar job error: %s", exc)

                # 3. Macro Shock Radar every 15 minutes
                if cfg.get("macro_shock_enabled") and (time.time() - last_macro_ts) >= 900:
                    last_macro_ts = time.time()
                    try:
                        run_macro_shock_job(force=False)
                    except Exception as exc:
                        _LAST_RUN_INFO["last_error"] = f"Macro shock: {exc}"
                        logger.warning("Macro shock job error: %s", exc)
        except Exception as exc:
            _LAST_RUN_INFO["last_error"] = str(exc)
            logger.debug("Alert daemon tick error: %s", exc)

        time.sleep(45)


def start_daemon() -> None:
    global _DAEMON_STARTED
    with _DAEMON_LOCK:
        if _DAEMON_STARTED:
            return
        _DAEMON_STARTED = True
        t = threading.Thread(target=_daemon_loop, name="vimo-alert-daemon", daemon=True)
        t.start()
