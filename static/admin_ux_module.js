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

  async function saveGeminiConfig(payload) {
    state.busy = true;
    state.msg = payload.action === "clear" ? "Đang xóa Gemini API Key..." : "Đang lưu Gemini API Key an toàn vào SQLite...";
    state.msgTone = "warn";
    renderModal();
    try {
      const resp = await fetch("/api/admin/gemini", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      if (data.gemini && state.status) state.status.gemini = data.gemini;
      state.msg = payload.action === "clear"
        ? "✅ Đã xóa Gemini API Key khỏi máy chủ."
        : `✅ Đã lưu Gemini API Key an toàn (${data.gemini?.masked_key || "OK"} · ${data.gemini?.model || ""}).`;
      state.msgTone = "good";
    } catch (e) {
      state.msg = `❌ Lỗi lưu Gemini API: ${e.message}`;
      state.msgTone = "bad";
    } finally {
      state.busy = false;
      renderModal();
    }
  }

  async function testGeminiConfig() {
    state.busy = true;
    state.msg = "Đang kiểm tra kết nối Gemini API...";
    state.msgTone = "warn";
    renderModal();
    try {
      const resp = await fetch("/api/admin/gemini/test", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: "{}",
      });
      const rawTxt = await resp.text();
      let data = {};
      try {
        data = JSON.parse(rawTxt);
      } catch (_je) {
        throw new Error(`Máy chủ trả về HTTP ${resp.status} (không phải JSON — có thể timeout mạng hoặc proxy).`);
      }
      if (!resp.ok || data.ok === false) throw new Error(data.error || `HTTP ${resp.status}`);
      state.msg = `✅ Kết nối Gemini AI (${data.result?.model || ""}) THÀNH CÔNG! Bộ Não đã mở khóa Bán cầu Phải Mở.`;
      state.msgTone = "good";
    } catch (e) {
      state.msg = `❌ Test Gemini thất bại: ${e.message}`;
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
    const gem = (state.status && state.status.gemini) || {};
    const authHint = (state.status && state.status.auth && state.status.auth.hint) || "";
    const msgCol = state.msgTone === "good" ? "#34d399" : state.msgTone === "bad" ? "#fb7185" : "#fbbf24";

    let bodyHtml = "";
    if (!state.unlocked) {
      bodyHtml = `
        <p style="font-size:13px;color:var(--text-muted);margin:0 0 12px">
          Website đang ở <strong>Chế độ Khách (xem tự do)</strong>. Nhập <strong>Mã PIN Admin (hoainguyen)</strong> để mở khóa nạp/xóa Tin đồn, cấu hình <strong>Gemini AI API</strong> cho Bộ Não và Cảnh báo Telegram 24/7.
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
        </form>

        <form id="adm-gemini-form" style="display:grid;gap:10px;margin-top:16px;padding-top:14px;border-top:1px dashed var(--border)">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
            <strong style="font-size:13px;color:#38bdf8">🧠 Gemini AI API — Mở khóa Bán cầu Phải Mở (CIO BRAIN v3.5)</strong>
            <span style="font-size:11.5px;color:${gem.configured ? "#34d399" : "var(--text-muted)"}">
              ${gem.configured ? `✅ Đã lưu (${esc(gem.masked_key)})` : "Chưa nhập API Key"}
            </span>
          </div>
          <div style="display:grid;grid-template-columns:1.4fr 1fr;gap:8px">
            <label style="font-size:12px;color:var(--text-muted)">
              Gemini API Key (lưu kín trong SQLite, không bao giờ lộ ra ngoài)
              <input type="password" id="adm-gem-key" autocomplete="off" placeholder="Dán AIza... (để trống nếu giữ key cũ)" style="width:100%;margin-top:4px;height:36px;padding:0 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:12.5px" />
            </label>
            <label style="font-size:12px;color:var(--text-muted)">
              Model suy luận
              <select id="adm-gem-model" style="width:100%;margin-top:4px;height:36px;padding:0 8px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:12.5px">
                <option value="gemini-3.8-flash" ${gem.model === "gemini-3.8-flash" || !gem.model ? "selected" : ""}>gemini-3.8-flash (Mới nhất · Khuyên dùng)</option>
                <option value="gemini-2.5-flash" ${gem.model === "gemini-2.5-flash" ? "selected" : ""}>gemini-2.5-flash (Ổn định · Dự phòng)</option>
                <option value="gemini-2.5-pro" ${gem.model === "gemini-2.5-pro" ? "selected" : ""}>gemini-2.5-pro (Suy luận sâu)</option>
              </select>
            </label>
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
            <label style="display:flex;align-items:center;gap:6px;font-size:12px;cursor:pointer">
              <input type="checkbox" id="adm-gem-en" ${gem.enabled !== false ? "checked" : ""} />
              <span>Bật Bán cầu Phải Mở (Gemini AI)</span>
            </label>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button type="submit" class="btn-primary" ${state.busy ? "disabled" : ""}>💾 Lưu Gemini Key</button>
              <button type="button" class="btn-icon" id="adm-gem-test" ${state.busy || !gem.configured ? "disabled" : ""}>🧪 Test Gemini</button>
              ${gem.configured ? `<button type="button" class="btn-icon" id="adm-gem-clear" style="color:#fb7185" ${state.busy ? "disabled" : ""}>🗑️ Xóa Key</button>` : ""}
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
    el.querySelector("#adm-gemini-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      saveGeminiConfig({
        action: "save",
        api_key: el.querySelector("#adm-gem-key")?.value || "",
        model: el.querySelector("#adm-gem-model")?.value || "gemini-3.8-flash",
        enabled: Boolean(el.querySelector("#adm-gem-en")?.checked),
      });
    });
    el.querySelector("#adm-gem-test")?.addEventListener("click", testGeminiConfig);
    el.querySelector("#adm-gem-clear")?.addEventListener("click", () => saveGeminiConfig({ action: "clear" }));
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
    const sd = st.score_delta || null;
    const deltaVal = sd && typeof sd.delta === "number" ? sd.delta : 0;
    const deltaBadge =
      deltaVal > 0
        ? ` <span class="mono" style="font-size:11.5px;padding:1px 6px;border-radius:6px;background:rgba(16,185,129,0.18);color:#34d399">+${deltaVal}đ</span>`
        : deltaVal < 0
          ? ` <span class="mono" style="font-size:11.5px;padding:1px 6px;border-radius:6px;background:rgba(244,63,94,0.18);color:#fb7185">${deltaVal}đ</span>`
          : "";
    const dh = st.dual_horizon || null;
    let macroReasonSub = dh
      ? `🏛️ Dài hạn ${dh.cycle_score} · ⚡ Ngắn hạn ${dh.pulse_score} ↗`
      : "Bấm xem Chiến lược & Tỷ trọng ↗";
    if (sd && deltaVal !== 0 && Array.isArray(sd.reasons) && sd.reasons.length) {
      const topR = sd.reasons[0];
      macroReasonSub =
        topR.delta != null
          ? `Vì ${topR.name} (${topR.delta > 0 ? "+" : ""}${topR.delta}đ) · ${dh ? `DH ${dh.cycle_score}/NH ${dh.pulse_score}` : "Chi tiết"} ↗`
          : `${sd.headline} ↗`;
    }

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
          <div class="cio-30s-val" style="color:${macroCol}">${esc(score)}/100${deltaBadge} · ${esc(stance)}</div>
          <div class="cio-30s-sub">${esc(macroReasonSub)}</div>
        </button>
        <button type="button" class="cio-30s-card" data-jump-tab="fusion">
          <div class="cio-30s-lbl">💎 VN-INDEX &amp; HỘI TỤ</div>
          <div class="cio-30s-val"><span class="mono">${esc(vniVal)}</span> <span class="mono" style="color:${vniCol};font-size:12.5px">${esc(vniPct)}</span></div>
          <div class="cio-30s-sub">${esc(topTxt)} ↗</div>
        </button>
        <button type="button" class="cio-30s-card" data-jump-tab="integrity">
          <div class="cio-30s-lbl">SOI TIN ĐỒN (≤ 30 NGÀY)</div>
          <div class="cio-30s-val" style="color:var(--text-1)">NewF319 · Đội nhóm · Báo chí</div>
          <div class="cio-30s-sub">Chỉ lọc tin tươi ≤ 30 ngày ↗</div>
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
      { tab: "integrity", icon: "🗣️", label: "Tin đồn" },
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

  // =========================================================================
  // Global Smart Search (Accent-insensitive & Typo-tolerant: tỉ giá, lãi xuất...)
  // =========================================================================
  function normVi(str) {
    return String(str || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/đ/g, "d")
      .replace(/Đ/g, "d")
      .toLowerCase()
      .replace(/y/g, "i")
      .replace(/x/g, "s")
      .replace(/[^a-z0-9\s]/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  const SEARCH_INDEX = [
    { icon: "💱", title: "Tỷ giá USD/VND 3 Tầng (NHNN · NHTM · Tự do)", sub: "Vĩ mô Việt Nam · Chênh lệch chợ đen vs ngân hàng", tab: "fx", selector: "#sec-vn-fx-tiers", kw: "ty gia ti gia usd vnd cho den tu do ngoai hoi fx" },
    { icon: "🏦", title: "Bảng Tỷ giá Vietcombank & USD/VND vs DXY", sub: "Vĩ mô Việt Nam · Mua tiền mặt / Chuyển khoản / Bán ra", tab: "fx", selector: "#vcb-usd-hero", kw: "ty gia ti gia vietcombank vcb dxy ngoai te eur jpy cny" },
    { icon: "📊", title: "6 Nhóm Lãi suất Chi tiết VN (Mua nhà · DN · Trái phiếu · Thẻ)", sub: "Vĩ mô Việt Nam · Spread Chính sách · Lãi suất Thực · Giải thích", tab: "fx", selector: "#sec-vn-credit-spectrum", kw: "lai suat lai xuat mua nha bds doanh nghiep trai phieu the tin dung vay tieu dung spread tai cap von wacc" },
    { icon: "🏛️", title: "Lãi suất 28 Ngân hàng Thương mại & Biểu đồ vs BĐS", sub: "Vĩ mô Việt Nam · Big4 vs TMCP · Kỳ hạn 3T–24T", tab: "fx", selector: "#vn-rates-sector-mount", kw: "lai suat lai xuat tiet kiem huy dong 28 ngan hang big4 tmcp bds vnreal" },
    { icon: "💧", title: "Lãi suất Liên ngân hàng VN (Qua đêm ON · 1W · 2W)", sub: "Vĩ mô Việt Nam · Nhiệt kế thanh khoản hệ thống NHNN", tab: "fx", selector: "#sec-vn-interbank", kw: "lai suat lai xuat lien ngan hang qua dem vnibor nhnn sbv thanh khoan" },
    { icon: "🥇", title: "Giá Vàng SJC · Vàng Nhẫn & Vàng Thế giới (XAU)", sub: "Vĩ mô Việt Nam · Chênh lệch SJC vs Thế giới", tab: "fx", selector: "#gold-updated-tag", kw: "vang sjc nhan xau gold gia vang" },
    { icon: "🇺🇸", title: "Lãi suất Fed & FedWatch (Kỳ họp FOMC)", sub: "Vĩ mô Mỹ & Fed · Xác suất cắt/giữ/tăng lãi suất", tab: "rates", selector: "#chart-fedwatch", kw: "fed fedwatch fomc lai suat mi lai xuat my us" },
    { icon: "📈", title: "Đường cong Lợi suất Mỹ (10Y – 2Y)", sub: "Vĩ mô Mỹ & Fed · Tín hiệu suy thoái", tab: "rates", selector: "#chart-yield", kw: "loi suat trai phieu mi yield curve 10y 2y suy thoai" },
    { icon: "🔥", title: "Lạm phát Mỹ (CPI · Core PCE · PPI)", sub: "Vĩ mô Mỹ & Fed · Dữ liệu BLS & BEA", tab: "rates", selector: "#chart-inflation", kw: "lam phat cpi pce ppi inflation mi my" },
    { icon: "🏭", title: "PMI Sản xuất & Dịch vụ · Việc làm Mỹ (Nonfarm)", sub: "Vĩ mô Mỹ & Fed · Sức khỏe kinh tế thực", tab: "rates", selector: "#chart-pmi", kw: "pmi ism nonfarm viec lam that nghiep labor" },
    { icon: "📅", title: "Lịch Kinh tế Mỹ ★★★ & Tin Chính sách VN", sub: "Lịch công bố CPI, FOMC, NFP theo giờ VN", tab: "news", selector: null, kw: "lich kinh te tin tuc su kien fomc cpi nfp" },
    { icon: "🗣️", title: "Soi Tin Đồn Cổ Phiếu (NewF319 · Facebook · ≤ 30 ngày)", sub: "Chỉ lọc tin đồn tươi trong 30 ngày gần nhất — chống báo giả", tab: "integrity", selector: null, kw: "soi tin don newf319 f319 facebook doi nhom lai up bo thao tung tin xau" },
    { icon: "🧭", title: "Bản đồ Tư duy & Địa chính trị (Dầu Brent · VIX · USD/CNY)", sub: "Toàn cảnh 5 tầng Top-Down · Petrodollar · Hang Seng", tab: "mindmap", selector: null, kw: "ban do tu duy mindmap dia chinh tri dau brent vix hyg cny hang seng" },
    { icon: "🧠", title: "Bộ Não Suy Luận Vĩ Mô Hiện Đại (6 Chế độ · Đáo hạn Phái sinh · 9 Khiên)", sub: "Truyền dẫn Mỹ→VN · Radar Đáo hạn VN30F1M · Chống mâu thuẫn tự động", tab: "mindmap", selector: "#sec-macro-brain", kw: "bo nao suy luan vi mo che do kich ban truyen dan qua nhiet dinh lam goldilocks erp chong mau thuan dao han phai sinh vn30f1m basis atc" },
    { icon: "🎯", title: "Chiến lược Đầu tư & VN-Index (Tỷ trọng · Khối ngoại)", sub: "La bàn Vĩ mô · Phân bổ tài sản · Dòng tiền ngoại", tab: "strategy", selector: null, kw: "chien luoc vnindex vn index ty trong khoi ngoai phai sinh" },
    { icon: "💎", title: "Siêu Bộ lọc Hội tụ 3-in-1 & Dòng tiền Ngành", sub: "Vĩ mô 25% × BCTC 40% × Wyckoff 35% · 10 Ngành dẫn sóng", tab: "fusion", selector: null, kw: "hoi tu 3 in 1 backtest bao cao sang" },
    { icon: "🌊", title: "Radar Dòng tiền Luân chuyển 10 Ngành (Hút / Rút tiền)", sub: "Ngân hàng · Chứng khoán · BĐS · Thép · IT · Bán lẻ · Dầu khí", tab: "fusion", selector: "#sec-sector-flow", kw: "dong tien nganh luon chuyen dan song hut tien rut tien ngan hang chung khoan bds thep ban le dau khi cang bien" },
    { icon: "⚡", title: "Trading Ngắn hạn Pro (Nến EMA 34/89/200 · Radar Cực Xấu)", sub: "Đánh sóng ngắn hạn · 5 phương pháp kỹ thuật", tab: "trading", selector: null, kw: "trading ngan han nen ema 34 89 200 rsi macd bollinger cuc xau" },
    { icon: "📉", title: "Wyckoff VSA × Vĩ mô", sub: "Phân tích dòng tiền tạo lập · Spring · Ice · Creek", tab: "wyckoff", selector: null, kw: "wyckoff vsa tich luy phan phoi spring ice creek" },
    { icon: "📄", title: "BCTC × Vĩ mô Pro (Định giá 3 PP · Beneish M-Score)", sub: "Soi báo cáo tài chính · Định giá cổ phiếu", tab: "bctc", selector: null, kw: "bctc bao cao tai chinh dinh gia pe pb dcf beneish" },
    { icon: "💬", title: "Góp ý & Bình luận Cộng đồng (Quyền Admin: Xóa)", sub: "Đóng góp ý tưởng nâng cấp website & thảo luận vĩ mô", tab: "feedback", selector: null, kw: "gop y binh luan comment phan hoi cong dong bao loi" },
    { icon: "🏦", title: "Tỷ giá USD/VND 10 Ngân hàng & Vàng Nhẫn SJC 99,99%", sub: "So sánh VCB · BIDV · CTG · TCB · ACB · TPB & Vàng nhẫn SJC", tab: "fx", selector: "#vn-multibank-fx-mount", kw: "ty gia ti gia usd ngan hang bank bidv vietinbank techcombank acb tpbank vang nhan sjc 9999" },
  ];

  function jumpToSearchResult(item) {
    const tabBtn = document.querySelector(`#workspace-tabs .ws-tab[data-tab="${item.tab}"]`);
    if (tabBtn) tabBtn.click();
    if (item.action === "integrity_check" && item.ticker) {
      setTimeout(() => window.IntegrityModule?.checkTicker(item.ticker), 180);
      return;
    }
    if (item.action === "trading_open" && item.ticker) {
      setTimeout(() => {
        const inp = document.getElementById("tr-ticker-input");
        const form = document.getElementById("tr-search-form");
        if (inp && form) {
          inp.value = item.ticker;
          form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
        }
      }, 220);
      return;
    }
    if (item.selector) {
      setTimeout(() => {
        const target = document.querySelector(item.selector);
        if (target) {
          target.scrollIntoView({ behavior: "smooth", block: "center" });
          target.classList.remove("vimo-search-flash");
          void target.offsetWidth;
          target.classList.add("vimo-search-flash");
          setTimeout(() => target.classList.remove("vimo-search-flash"), 1700);
        }
      }, 220);
    }
  }

  function initSmartSearch() {
    const inp = document.getElementById("global-smart-search");
    const dd = document.getElementById("smart-search-dropdown");
    const wrap = document.getElementById("smart-search-wrap");
    if (!inp || !dd || !wrap) return;

    let activeIdx = 0;
    let currentItems = [];

    function computeMatches(raw) {
      const q = normVi(raw);
      if (!q) return SEARCH_INDEX.slice(0, 6);
      const tokens = q.split(" ").filter(Boolean);
      const scored = [];
      for (const it of SEARCH_INDEX) {
        const hay = normVi(`${it.title} ${it.sub} ${it.kw}`);
        let pts = 0;
        for (const tk of tokens) {
          if (hay.includes(tk)) pts += 2;
        }
        if (hay.includes(q)) pts += 4;
        if (pts > 0) scored.push({ pts, item: it });
      }
      scored.sort((a, b) => b.pts - a.pts);
      const out = scored.slice(0, 7).map((s) => s.item);

      // If user typed a 3-letter ticker (e.g. PNJ, FPT, VCB), add instant stock actions!
      const rawUp = String(raw || "").trim().toUpperCase();
      if (/^[A-Z0-9]{3}$/.test(rawUp)) {
        out.unshift(
          { icon: "🗣️", title: `Soi Tin Đồn mã ${rawUp} (≤ 30 ngày)`, sub: "Quét tin đồn tươi NewF319 · Đội nhóm · Báo chí", tab: "integrity", action: "integrity_check", ticker: rawUp },
          { icon: "⚡", title: `Phân tích Trading Ngắn hạn ${rawUp}`, sub: "Biểu đồ Nến EMA 34/89/200 · Radar Cực Xấu", tab: "trading", action: "trading_open", ticker: rawUp }
        );
      }
      return out.slice(0, 8);
    }

    const TAB_TAG = {
      fx: "Vĩ mô VN",
      rates: "Vĩ mô Mỹ",
      news: "Lịch & Tin",
      integrity: "Tin đồn",
      mindmap: "Bản đồ",
      strategy: "Chiến lược",
      fusion: "3-in-1",
      trading: "Trading",
      wyckoff: "Wyckoff",
      bctc: "BCTC",
      feedback: "Góp ý",
    };

    function renderDropdown() {
      currentItems = computeMatches(inp.value);
      activeIdx = 0;
      const head = `<div class="ss-dd-head"><span>⚡ TÌM NHANH TOÀN HỆ THỐNG</span><span>↑↓ · Enter</span></div>`;
      if (!currentItems.length) {
        dd.innerHTML = `${head}<div class="ss-empty">Không tìm thấy mục phù hợp. Thử gõ: <strong>tỷ giá</strong>, <strong>lãi suất</strong>, <strong>trái phiếu</strong>, <strong>vàng</strong>, <strong>PNJ</strong>...</div>`;
      } else {
        dd.innerHTML =
          head +
          currentItems
            .map(
              (it, i) => `
            <button type="button" class="ss-item ${i === activeIdx ? "active" : ""}" data-ss-idx="${i}" role="option">
              <span class="ss-ico">${esc(it.icon)}</span>
              <span class="ss-txt">
                <strong>${esc(it.title)}</strong>
                <small>${esc(it.sub)}</small>
              </span>
              <span class="ss-tag">${esc(TAB_TAG[it.tab] || "Mở")}</span>
            </button>`
            )
            .join("");
      }
      dd.classList.remove("hidden");
      dd.querySelectorAll("[data-ss-idx]").forEach((btn) => {
        btn.addEventListener("mousedown", (e) => {
          e.preventDefault();
          const idx = Number(btn.dataset.ssIdx);
          if (currentItems[idx]) {
            jumpToSearchResult(currentItems[idx]);
            dd.classList.add("hidden");
            inp.blur();
          }
        });
      });
    }

    inp.addEventListener("focus", renderDropdown);
    inp.addEventListener("input", renderDropdown);
    inp.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        dd.classList.add("hidden");
        inp.blur();
        return;
      }
      if (!currentItems.length) return;
      if (e.key === "ArrowDown") {
        e.preventDefault();
        activeIdx = (activeIdx + 1) % currentItems.length;
        dd.querySelectorAll(".ss-item").forEach((el, i) => el.classList.toggle("active", i === activeIdx));
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        activeIdx = (activeIdx - 1 + currentItems.length) % currentItems.length;
        dd.querySelectorAll(".ss-item").forEach((el, i) => el.classList.toggle("active", i === activeIdx));
      } else if (e.key === "Enter") {
        e.preventDefault();
        if (currentItems[activeIdx]) {
          jumpToSearchResult(currentItems[activeIdx]);
          dd.classList.add("hidden");
          inp.blur();
        }
      }
    });

    document.addEventListener("click", (e) => {
      if (!wrap.contains(e.target)) dd.classList.add("hidden");
    });

    window.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        inp.focus();
        inp.select();
      }
    });
  }

  function initMonthlyVisits() {
    const el = document.getElementById("footer-monthly-views");
    if (!el) return;
    const sessKey = "vimo_visit_counted_sess";
    const already = sessionStorage.getItem(sessKey) === "1";
    const url = already ? "/api/visits" : "/api/visits?hit=1";
    fetch(url, { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (!d || typeof d.month_views !== "number") return;
        sessionStorage.setItem(sessKey, "1");
        const mViews = d.month_views.toLocaleString("vi-VN");
        const tViews = Number(d.total_views || d.month_views).toLocaleString("vi-VN");
        el.textContent = `👁️ Lượt xem tháng ${d.month_label}: ${mViews} · Tổng: ${tViews}`;
      })
      .catch(() => {});
  }

  function boot() {
    document.getElementById("btn-admin-lock")?.addEventListener("click", () => openModal());
    updateTopbarBtn();
    refreshAdminStatus();
    initMobileBottomNav();
    initSmartSearch();
    initMonthlyVisits();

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
