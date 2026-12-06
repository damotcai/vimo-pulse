/* ============================================================================
   VĨ MÔ PULSE — Admin PIN Guard · Telegram 24/7 Panel · 30s Summary · Mobile App-Bar
   ============================================================================ */
(() => {
  "use strict";

  const PIN_KEY = "vimo_admin_pin_v1";
  const STRIP_HIDE_KEY = "vimo_30s_strip_hidden";

  const state = {
    pin: sessionStorage.getItem(PIN_KEY) || "",
    unlocked: false,
    status: null,
    blacklistCount: 1,
    blacklistTickers: ["PNJ"],
    modalOpen: false,
    msg: "",
    msgTone: "info",
    busy: false,
  };

  function esc(v) {
    return String(v ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function getPin() {
    return state.pin || "";
  }

  function authHeaders() {
    return state.pin ? { "X-Admin-Pin": state.pin } : {};
  }

  function updateTopbarBtn() {
    const btn = document.getElementById("btn-admin-lock");
    if (!btn) return;
    if (state.unlocked) {
      btn.innerHTML = `<span style="color:#34d399;font-weight:700">🔓 Admin</span>`;
      btn.title = "Đã mở khóa Admin hoainguyen · Bấm để quản lý Telegram 24/7 hoặc Khóa lại";
      btn.style.borderColor = "rgba(16,185,129,0.5)";
    } else {
      btn.innerHTML = `<span>🔒 Admin</span>`;
      btn.title = "Chế độ Khách (chỉ xem) · Bấm để nhập Mã PIN Admin & cấu hình Telegram 24/7";
      btn.style.borderColor = "";
    }
  }

  async function refreshAdminStatus() {
    try {
      const resp = await fetch("/api/admin/status", { headers: authHeaders(), cache: "no-store" });
      if (!resp.ok) return;
      const data = await resp.json();
      state.status = data;
      state.unlocked = Boolean(data.auth && data.auth.authenticated);
      if (!state.unlocked && state.pin) {
        state.pin = "";
        sessionStorage.removeItem(PIN_KEY);
      }
      updateTopbarBtn();
      if (state.modalOpen) renderModal();
    } catch (_) {}
  }

  async function verifyPinAndUnlock(pin) {
    state.busy = true;
    state.msg = "";
    renderModal();
    try {
      const resp = await fetch("/api/admin/verify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pin }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error(data.error || "Mã PIN không đúng.");
      state.pin = pin;
      state.unlocked = true;
      state.status = { auth: data.auth, alerts: data.alerts };
      sessionStorage.setItem(PIN_KEY, pin);
      state.msg = "✅ Đã mở khóa quyền Admin (hoainguyen)!";
      state.msgTone = "good";
      updateTopbarBtn();
    } catch (e) {
      state.msg = `⚠️ ${e.message}`;
      state.msgTone = "bad";
    } finally {
      state.busy = false;
      renderModal();
    }
  }

  function lockAdmin() {
    state.pin = "";
    state.unlocked = false;
    sessionStorage.removeItem(PIN_KEY);
    state.msg = "🔒 Đã khóa về Chế độ Khách (chỉ xem).";
    state.msgTone = "info";
    updateTopbarBtn();
    renderModal();
  }

  async function saveAlertConfig(payload) {
    state.busy = true;
    state.msg = "";
    renderModal();
    try {
      const resp = await fetch("/api/alerts/config", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      if (state.status) state.status.alerts = data.alerts;
      state.msg = "✅ Đã lưu cấu hình Cảnh báo Telegram 24/7 trên máy chủ!";
      state.msgTone = "good";
    } catch (e) {
      state.msg = `⚠️ ${e.message}`;
      state.msgTone = "bad";
    } finally {
      state.busy = false;
      renderModal();
    }
  }

  async function triggerAlertTest(kind) {
    state.busy = true;
    state.msg = "Đang gửi Telegram từ máy chủ...";
    state.msgTone = "info";
    renderModal();
    try {
      const resp = await fetch("/api/alerts/test", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({ kind }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      if (state.status) state.status.alerts = data.alerts;
      state.msg = "✅ Đã gửi tin nhắn Telegram thành công! Kiểm tra điện thoại của bạn.";
      state.msgTone = "good";
    } catch (e) {
      state.msg = `⚠️ ${e.message}`;
      state.msgTone = "bad";
    } finally {
      state.busy = false;
      renderModal();
    }
  }

  function ensureModalEl() {
    let el = document.getElementById("admin-modal-backdrop");
    if (!el) {
      el = document.createElement("div");
      el.id = "admin-modal-backdrop";
      el.className = "brief-modal-backdrop hidden";
      el.setAttribute("role", "dialog");
      el.setAttribute("aria-modal", "true");
      document.body.appendChild(el);
      el.addEventListener("click", (e) => {
        if (e.target === el) closeModal();
      });
    }
    return el;
  }

  function openModal(initialMsg = "") {
    state.modalOpen = true;
    if (initialMsg) {
      state.msg = initialMsg;
      state.msgTone = "warn";
    }
    const el = ensureModalEl();
    el.classList.remove("hidden");
    renderModal();
    refreshAdminStatus();
  }

  function closeModal() {
    state.modalOpen = false;
    const el = document.getElementById("admin-modal-backdrop");
    if (el) el.classList.add("hidden");
  }

  function renderModal() {
    const el = ensureModalEl();
    if (!state.modalOpen) return;

    const cfg = (state.status && state.status.alerts && state.status.alerts.config) || {};
    const rt = (state.status && state.status.alerts && state.status.alerts.runtime) || {};
    const authHint = (state.status && state.status.auth && state.status.auth.hint) || "";
    const msgCol = state.msgTone === "good" ? "#34d399" : state.msgTone === "bad" ? "#fb7185" : "#fbbf24";

    let bodyHtml = "";
    if (!state.unlocked) {
      bodyHtml = `
        <p style="font-size:13px;color:var(--text-muted);margin:0 0 12px">
          Website đang ở <strong>Chế độ Khách (xem tự do)</strong>. Nhập <strong>Mã PIN Admin (hoainguyen)</strong> để mở khóa chỉnh sửa Sổ đen Liêm chính, nạp/xóa Tin đồn và cấu hình Cảnh báo Telegram 24/7.
        </p>
        <form id="adm-pin-form" style="display:flex;gap:8px;align-items:center">
          <input type="password" id="adm-pin-input" autocomplete="current-password" placeholder="Nhập Mã PIN Admin..." style="flex:1;height:38px;padding:0 12px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:14px" required />
          <button type="submit" class="btn-primary" ${state.busy ? "disabled" : ""}>🔓 Mở khóa</button>
        </form>
        <div style="font-size:11.5px;color:var(--text-muted);margin-top:10px">ℹ️ ${esc(authHint)}</div>`;
    } else {
      bodyHtml = `
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;padding:10px 12px;border-radius:10px;background:rgba(16,185,129,0.10);border:1px solid rgba(16,185,129,0.35)">
          <div>
            <strong style="color:#34d399;font-size:13px">🔓 Đang ở chế độ Admin (hoainguyen)</strong>
            <div style="font-size:11.5px;color:var(--text-muted)">Daemon 24/7: <strong>${rt.daemon_running ? "Đang chạy" : "Chờ"}</strong> · Nhịp gần nhất: ${esc(rt.last_tick_vn || "—")} · Cảnh báo gần nhất: ${esc(rt.last_alert_title || "Chưa có")}</div>
          </div>
          <button type="button" class="btn-icon" id="adm-lock-btn">🔒 Khóa lại</button>
        </div>

        <form id="adm-alert-form" style="display:grid;gap:10px">
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
            <label style="font-size:12px;color:var(--text-muted)">
              Telegram Bot Token ${cfg.has_bot_token ? `<strong style="color:#34d399">(${esc(cfg.token_masked)})</strong>` : "(chưa cài)"}
              <input type="password" id="adm-tg-token" placeholder="Dán Bot Token mới (để trống nếu giữ nguyên)" style="width:100%;margin-top:4px;height:36px;padding:0 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:12.5px" />
            </label>
            <label style="font-size:12px;color:var(--text-muted)">
              Telegram Chat ID
              <input type="text" id="adm-tg-chat" value="${esc(cfg.chat_id || "")}" placeholder="VD: 123456789 hoặc -100..." style="width:100%;margin-top:4px;height:36px;padding:0 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:12.5px" />
            </label>
          </div>

          <div style="display:grid;gap:6px;padding:10px 12px;border-radius:10px;background:var(--bg-card);border:1px solid var(--border);font-size:12.5px">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
              <input type="checkbox" id="adm-en-all" ${cfg.enabled !== false ? "checked" : ""} />
              <strong>Bật Cỗ máy Cảnh báo Telegram 24/7 trên VPS</strong>
            </label>
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
              <input type="checkbox" id="adm-en-morning" ${cfg.morning_enabled !== false ? "checked" : ""} />
              <span>📰 Bản tin Sáng CIO lúc</span>
              <input type="text" id="adm-morning-time" value="${esc(cfg.morning_time_vn || "08:30")}" maxlength="5" style="width:62px;height:26px;text-align:center;border-radius:6px;border:1px solid var(--border);background:var(--bg-panel);color:var(--text);font-size:12px" />
              <span>mỗi ngày (T2–T6, giờ VN)</span>
            </label>
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
              <input type="checkbox" id="adm-en-vn30" ${cfg.vn30_leak_enabled !== false ? "checked" : ""} />
              <span>🛰️ Quét rổ <strong>VN30</strong> mỗi 30 phút (09:15–14:45 T2–T6) cảnh báo xả hàng / rò rỉ sớm</span>
            </label>
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
              <input type="checkbox" id="adm-en-macro" ${cfg.macro_shock_enabled !== false ? "checked" : ""} />
              <span>⚡ Cảnh báo Biến động Vĩ mô đột ngột (DXY · VIX · Vàng SJC · USD tự do &gt;1%)</span>
            </label>
          </div>

          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
            <button type="submit" class="btn-primary" ${state.busy ? "disabled" : ""}>💾 Lưu cấu hình 24/7</button>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button type="button" class="btn-icon" data-adm-test="ping" ${state.busy ? "disabled" : ""}>🧪 Test kết nối</button>
              <button type="button" class="btn-icon" data-adm-test="morning" ${state.busy ? "disabled" : ""}>📰 Gửi thử Bản tin Sáng</button>
              <button type="button" class="btn-icon" data-adm-test="vn30" ${state.busy ? "disabled" : ""}>🛰️ Quét thử VN30</button>
            </div>
          </div>
        </form>`;
    }

    el.innerHTML = `
      <div class="brief-modal-dialog" style="max-width:620px">
        <div class="brief-modal-bar">
          <strong>🛡️ Quản trị Admin &amp; Cảnh báo Telegram 24/7 · hoainguyen</strong>
          <button type="button" class="btn-icon" id="adm-close-btn">✕ Đóng</button>
        </div>
        <div style="padding:16px 18px">
          ${state.msg ? `<div style="margin-bottom:10px;font-size:12.5px;font-weight:600;color:${msgCol}">${esc(state.msg)}</div>` : ""}
          ${bodyHtml}
        </div>
      </div>`;

    el.querySelector("#adm-close-btn")?.addEventListener("click", closeModal);
    el.querySelector("#adm-lock-btn")?.addEventListener("click", lockAdmin);
    el.querySelector("#adm-pin-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      const val = el.querySelector("#adm-pin-input")?.value || "";
      verifyPinAndUnlock(val);
    });
    el.querySelector("#adm-alert-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      saveAlertConfig({
        bot_token: el.querySelector("#adm-tg-token")?.value || "",
        chat_id: el.querySelector("#adm-tg-chat")?.value || "",
        enabled: Boolean(el.querySelector("#adm-en-all")?.checked),
        morning_enabled: Boolean(el.querySelector("#adm-en-morning")?.checked),
        morning_time_vn: el.querySelector("#adm-morning-time")?.value || "08:30",
        vn30_leak_enabled: Boolean(el.querySelector("#adm-en-vn30")?.checked),
        macro_shock_enabled: Boolean(el.querySelector("#adm-en-macro")?.checked),
      });
    });
    el.querySelectorAll("[data-adm-test]").forEach((b) => {
      b.addEventListener("click", () => triggerAlertTest(b.dataset.admTest));
    });
  }

  // =========================================================================
  // 30-Second CIO Summary Strip (4 High-Signal Cards right at top)
  // =========================================================================
  function render30sStrip(dash) {
    const el = document.getElementById("cio-30s-strip");
    if (!el || !dash) return;
    const isHidden = localStorage.getItem(STRIP_HIDE_KEY) === "1";

    const st = dash.strategy || {};
    const score = st.total_score ?? 50;
    const stance = (st.stance && (st.stance.short || st.stance.label)) || "Trung tính";
    const macroCol = score >= 65 ? "#34d399" : score >= 45 ? "#fbbf24" : "#fb7185";

    const vniTicker = (dash.ticker || []).find((t) => /vn-index/i.test(t.label || t.symbol || ""));
    const vniObj = (dash.vn_market && (dash.vn_market.vnindex || (dash.vn_market.indices && dash.vn_market.indices.VNINDEX))) || {};
    const vniRaw = vniObj.close ?? vniObj.value ?? vniTicker?.price ?? null;
    const vniChg = vniObj.chg_pct ?? vniObj.change_pct ?? vniTicker?.change_pct ?? null;
    const vniVal = vniRaw != null ? Number(vniRaw).toLocaleString("en-US", { maximumFractionDigits: 2 }) : "—";
    const vniPct = vniChg != null ? `${Number(vniChg) >= 0 ? "+" : ""}${Number(vniChg).toFixed(2)}%` : "";
    const vniCol = (Number(vniChg) || 0) >= 0 ? "#34d399" : "#fb7185";

    const fusionPref = window.__vimoPrefetch && window.__vimoPrefetch.fusion_live && window.__vimoPrefetch.fusion_live.data;
    let topTxt = "Mở Hội tụ 3-in-1";
    if (fusionPref && Array.isArray(fusionPref.rows) && fusionPref.rows.length) {
      const top = fusionPref.rows.find((r) => !r.integrity_veto) || fusionPref.rows[0];
      if (top) topTxt = `Top: ${top.ticker} (${top.triple_score}đ)`;
    }

    const calEvents = (dash.calendar && dash.calendar.events) || [];
    const nextEv = calEvents.find((e) => !e.is_past) || calEvents[0];
    const calTitle = nextEv ? `${nextEv.title_vi || nextEv.title}` : "Không có tin Mỹ ★★★ gấp";
    const calSub = nextEv ? `${nextEv.time_vn || ""} · ${nextEv.date_vn || ""}` : "Xem Lịch Mỹ & Tin VN";

    if (isHidden) {
      el.innerHTML = `<div class="cio-30s-collapsed"><button type="button" class="btn-icon" id="btn-show-30s" style="font-size:11.5px;padding:3px 10px">⚡ Hiện Tóm tắt 30 Giây</button></div>`;
      el.querySelector("#btn-show-30s")?.addEventListener("click", () => {
        localStorage.removeItem(STRIP_HIDE_KEY);
        render30sStrip(window.__vimoLatestDash || dash);
      });
      return;
    }

    el.innerHTML = `
      <div class="cio-30s-grid">
        <button type="button" class="cio-30s-card" data-jump-tab="strategy">
          <div class="cio-30s-lbl">🌡️ VĨ MÔ 30 GIÂY</div>
          <div class="cio-30s-val" style="color:${macroCol}">${esc(score)}/100 · ${esc(stance)}</div>
          <div class="cio-30s-sub">Bấm xem Chiến lược &amp; Tỷ trọng ↗</div>
        </button>
        <button type="button" class="cio-30s-card" data-jump-tab="fusion">
          <div class="cio-30s-lbl">💎 VN-INDEX &amp; HỘI TỤ</div>
          <div class="cio-30s-val"><span class="mono">${esc(vniVal)}</span> <span class="mono" style="color:${vniCol};font-size:12.5px">${esc(vniPct)}</span></div>
          <div class="cio-30s-sub">${esc(topTxt)} ↗</div>
        </button>
        <button type="button" class="cio-30s-card" data-jump-tab="integrity">
          <div class="cio-30s-lbl">🛡️ KHIÊN LIÊM CHÍNH</div>
          <div class="cio-30s-val" style="color:#fb7185">${esc(state.blacklistCount)} mã Cấm mua (${esc(state.blacklistTickers.slice(0, 3).join(", "))})</div>
          <div class="cio-30s-sub">NewF319 · Facebook · Radar VN30 ↗</div>
        </button>
        <button type="button" class="cio-30s-card" data-jump-tab="news">
          <div class="cio-30s-lbl">⚡ LỊCH MỸ ★★★ SẮP TỚI</div>
          <div class="cio-30s-val" style="font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(calTitle)}</div>
          <div class="cio-30s-sub">${esc(calSub)} ↗</div>
        </button>
        <button type="button" class="cio-30s-hide" id="btn-hide-30s" title="Thu gọn thanh Tóm tắt 30 Giây">✕</button>
      </div>`;

    el.querySelectorAll("[data-jump-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.jumpTab;
        const tabBtn = document.querySelector(`#workspace-tabs .ws-tab[data-tab="${target}"]`);
        if (tabBtn) tabBtn.click();
      });
    });
    el.querySelector("#btn-hide-30s")?.addEventListener("click", () => {
      localStorage.setItem(STRIP_HIDE_KEY, "1");
      render30sStrip(window.__vimoLatestDash || dash);
    });
  }

  // =========================================================================
  // Mobile / iPad Bottom App-Bar (<= 960px)
  // =========================================================================
  function initMobileBottomNav() {
    const nav = document.getElementById("mobile-bottom-nav");
    if (!nav) return;
    const tabs = [
      { tab: "mindmap", icon: "🧭", label: "Bản đồ" },
      { tab: "strategy", icon: "📊", label: "Chiến lược" },
      { tab: "integrity", icon: "🛡️", label: "Liêm chính" },
      { tab: "trading", icon: "⚡", label: "Trading" },
      { tab: "fx", icon: "🇻🇳", label: "Vĩ mô VN" },
    ];
    nav.innerHTML =
      tabs
        .map(
          (t) =>
            `<button type="button" class="mbn-btn" data-mbn-tab="${t.tab}"><span>${t.icon}</span><small>${t.label}</small></button>`
        )
        .join("") +
      `<button type="button" class="mbn-btn" id="mbn-more"><span>☰</span><small>Menu</small></button>`;

    nav.querySelectorAll("[data-mbn-tab]").forEach((b) => {
      b.addEventListener("click", () => {
        const target = b.dataset.mbnTab;
        const tabBtn = document.querySelector(`#workspace-tabs .ws-tab[data-tab="${target}"]`);
        if (tabBtn) tabBtn.click();
        syncMobileNavActive(target);
      });
    });
    nav.querySelector("#mbn-more")?.addEventListener("click", () => {
      document.getElementById("btn-mobile-menu")?.click();
    });
    syncMobileNavActive("mindmap");
  }

  function syncMobileNavActive(tab) {
    document.querySelectorAll("#mobile-bottom-nav .mbn-btn[data-mbn-tab]").forEach((b) => {
      b.classList.toggle("active", b.dataset.mbnTab === tab);
    });
  }

  function boot() {
    document.getElementById("btn-admin-lock")?.addEventListener("click", () => openModal());
    updateTopbarBtn();
    refreshAdminStatus();
    initMobileBottomNav();

    // Load blacklist summary for 30s strip
    fetch("/api/integrity/blacklist", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && Array.isArray(d.blacklist)) {
          state.blacklistCount = d.blacklist.length;
          state.blacklistTickers = d.blacklist.map((x) => x.ticker);
          if (window.__vimoLatestDash) render30sStrip(window.__vimoLatestDash);
        }
      })
      .catch(() => {});

    // Sync mobile nav when desktop sidebar tabs are clicked
    document.getElementById("workspace-tabs")?.addEventListener("click", (e) => {
      const btn = e.target.closest(".ws-tab");
      if (btn && btn.dataset.tab) syncMobileNavActive(btn.dataset.tab);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  window.VimoAdmin = {
    getPin,
    isUnlocked: () => state.unlocked,
    authHeaders,
    openModal,
    closeModal,
    render30sStrip,
    syncMobileNavActive,
  };
})();
