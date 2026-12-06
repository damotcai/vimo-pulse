/* ============================================================================
   VĨ MÔ PULSE — TAB RIÊNG: BỘ NÃO LIÊM CHÍNH & TRUNG TÂM TÌNH BÁO TIN XẤU
   - Soi 1 mã 3 lớp nhất quán (KHÔNG BAO GIỜ tự mâu thuẫn với Sổ đen Gian lận)
   - Tổng hợp & Phân loại 6 nhóm Tin xấu từ NewF319.com · Facebook/Đội nhóm/Lái · Báo chí
   - Cổng nạp tin đồn Facebook / Zalo / Đội lái kín (lưu bền vững SQLite + Turso)
   - Sổ đen Liêm chính (Cấm mua tuyệt đối) & Radar Dự báo Sớm Rò rỉ (OHLCV thật)
   ============================================================================ */
(() => {
  "use strict";

  const state = {
    inited: false,
    blacklist: [],
    categories: {},
    hub: null,
    loadingHub: false,
    filterCat: "ALL",
    filterSource: "ALL",
    radar: [],
    checkResult: null,
    checking: false,
    scanningRadar: false,
    error: "",
  };

  function esc(v) {
    return String(v ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeUrl(url) {
    const raw = String(url ?? "").trim();
    return /^https?:\/\//i.test(raw) ? esc(raw) : "#";
  }

  async function loadBlacklist(scanRadar = false) {
    if (scanRadar) {
      state.scanningRadar = true;
      render();
    }
    try {
      const url = scanRadar ? "/api/integrity/blacklist?scan=1" : "/api/integrity/blacklist";
      const resp = await fetch(url, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      state.blacklist = data.blacklist || [];
      state.categories = data.categories || {};
      if (scanRadar) state.radar = data.radar || [];
      state.error = "";
    } catch (e) {
      state.error = `Không tải được Sổ đen Liêm chính: ${e.message}`;
    } finally {
      state.scanningRadar = false;
      render();
    }
  }

  async function loadRumorHub(force = false) {
    state.loadingHub = true;
    render();
    try {
      const resp = await fetch(`/api/integrity/rumors?force=${force ? 1 : 0}`, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      state.hub = await resp.json();
      state.error = "";
    } catch (e) {
      state.error = `Không tải được Trung tâm Tin xấu: ${e.message}`;
    } finally {
      state.loadingHub = false;
      render();
    }
  }

  async function checkTicker(ticker) {
    const tk = String(ticker || "").trim().toUpperCase();
    if (!tk) return;
    state.checking = true;
    state.error = "";
    render();
    try {
      const resp = await fetch(`/api/integrity/check/${encodeURIComponent(tk)}?force=1`, { cache: "no-store" });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      state.checkResult = data;
    } catch (e) {
      state.error = e.message || "Lỗi kiểm tra mã.";
    } finally {
      state.checking = false;
      render();
    }
  }

  async function mutateBlacklist(action, ticker, reason = "", category = "PRODUCT_FRAUD") {
    try {
      const resp = await fetch("/api/integrity/blacklist", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(window.VimoAdmin ? window.VimoAdmin.authHeaders() : {}) },
        body: JSON.stringify({ action, ticker, reason, category }),
      });
      const data = await resp.json();
      if (resp.status === 401 && window.VimoAdmin) {
        window.VimoAdmin.openModal("🔒 Cần nhập Mã PIN Admin (hoainguyen) để thêm/gỡ mã trong Sổ đen Liêm chính.");
        return;
      }
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      state.blacklist = data.blacklist || [];
      state.categories = data.categories || state.categories;
      if (state.checkResult && state.checkResult.ticker === String(ticker).toUpperCase()) {
        await checkTicker(ticker);
        return;
      }
      render();
    } catch (e) {
      state.error = e.message || "Lỗi cập nhật Sổ đen.";
      render();
    }
  }

  async function submitUserRumor(ticker, title, source_channel, category, link) {
    try {
      const resp = await fetch("/api/integrity/rumors", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(window.VimoAdmin ? window.VimoAdmin.authHeaders() : {}) },
        body: JSON.stringify({ action: "add", ticker, title, source_channel, category, link }),
      });
      const data = await resp.json();
      if (resp.status === 401 && window.VimoAdmin) {
        window.VimoAdmin.openModal("🔒 Cần nhập Mã PIN Admin (hoainguyen) để nạp tin đồn vào hệ thống.");
        return;
      }
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      if (data.hub) state.hub = data.hub;
      state.error = "";
      render();
    } catch (e) {
      state.error = e.message || "Lỗi nạp tin đồn.";
      render();
    }
  }

  async function deleteUserRumor(id) {
    try {
      const resp = await fetch("/api/integrity/rumors", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(window.VimoAdmin ? window.VimoAdmin.authHeaders() : {}) },
        body: JSON.stringify({ action: "delete", id }),
      });
      const data = await resp.json();
      if (resp.status === 401 && window.VimoAdmin) {
        window.VimoAdmin.openModal("🔒 Cần nhập Mã PIN Admin (hoainguyen) để xóa tin đồn.");
        return;
      }
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      if (data.hub) state.hub = data.hub;
      render();
    } catch (e) {
      state.error = e.message || "Lỗi xóa tin đồn.";
      render();
    }
  }

  function renderCheckCard() {
    if (state.checking) {
      return `<div class="vimo-loading-box" style="margin-top:12px">Đang soi 3 lớp: Sổ đen Gian lận · Tin đồn NewF319/Facebook/Báo chí · Dấu chân xả hàng OHLCV...</div>`;
    }
    const r = state.checkResult;
    if (!r) return "";

    const isBlacklisted = Boolean(r.blacklisted);
    const borderCol = r.tone === "bad" ? "rgba(244,63,94,0.60)" : r.tone === "warn" ? "rgba(245,158,11,0.55)" : "rgba(16,185,129,0.45)";
    const bgCol = r.tone === "bad" ? "rgba(244,63,94,0.09)" : r.tone === "warn" ? "rgba(245,158,11,0.08)" : "rgba(16,185,129,0.07)";
    const badgeCol = r.tone === "bad" ? "#fb7185" : r.tone === "warn" ? "#fbbf24" : "#34d399";

    const leakSigs = (r.early_leak && r.early_leak.signals) || [];
    const newsHits = (r.news_scan && r.news_scan.hits) || [];
    const dangerIdx = r.danger_index != null ? r.danger_index : 100 - (r.integrity_score || 0);

    // ZERO CONTRADICTION UI: NEVER show green ✅ for a blacklisted fraudster!
    const leakHtml = leakSigs.length
      ? leakSigs
          .map(
            (s) => `
          <div style="padding:8px 10px;border-radius:8px;background:rgba(244,63,94,0.12);border:1px solid rgba(244,63,94,0.32);margin-top:6px">
            <strong style="color:#fb7185;font-size:12.5px">🚨 ${esc(s.title)}</strong>
            <div style="font-size:12px;color:var(--text-muted);margin-top:3px">${esc(s.detail)}</div>
          </div>`
          )
          .join("")
      : isBlacklisted
        ? `<div style="padding:8px 10px;border-radius:8px;background:rgba(244,63,94,0.12);border:1px solid rgba(244,63,94,0.35);margin-top:6px;font-size:12.5px;color:#fda4af">
            ${esc((r.early_leak && r.early_leak.summary) || "🚫 Mã thuộc Sổ đen Gian lận — KHÔNG ĐƯỢC PHÉP MUA dù kỹ thuật chưa xả.")}
          </div>`
        : `<div style="font-size:12.5px;color:var(--text-muted);margin-top:6px">✅ ${esc((r.early_leak && r.early_leak.summary) || "Đồ thị chưa thấy cú xả đột biến.")}</div>`;

    const newsHtml = newsHits.length
      ? newsHits
          .map(
            (h) => `
          <div style="padding:7px 10px;border-radius:8px;background:rgba(245,158,11,0.10);border:1px solid rgba(245,158,11,0.30);margin-top:6px">
            ${
              h.link
                ? `<a href="${safeUrl(h.link)}" target="_blank" rel="noopener noreferrer" style="color:var(--text);font-weight:600;font-size:12.5px;text-decoration:none">📰 ${esc(h.title)} ↗</a>`
                : `<div style="color:var(--text);font-weight:600;font-size:12.5px">🗣️ ${esc(h.title)}</div>`
            }
            <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px">
              <strong style="color:#38bdf8">${esc(h.source_label || "Tin tức")}</strong> · ${esc(h.category_label)} · ${esc(h.date_vn || "")}
            </div>
          </div>`
          )
          .join("")
      : isBlacklisted
        ? `<div style="padding:8px 10px;border-radius:8px;background:rgba(244,63,94,0.12);border:1px solid rgba(244,63,94,0.35);margin-top:6px;font-size:12.5px;color:#fda4af">
            🚫 <strong>Hồ sơ Sổ đen (${esc(r.blacklist_entry?.category_label || "Gian lận")})</strong>: ${esc(r.blacklist_entry?.reason || "")} — Không chờ báo chí đăng tin mới tránh!
          </div>`
        : `<div style="font-size:12.5px;color:var(--text-muted);margin-top:6px">✅ Không phát hiện tin gian lận / tin đồn xấu trên NewF319, Mạng XH &amp; Báo chí.</div>`;

    const toggleBtn = isBlacklisted
      ? `<button type="button" class="btn-icon" data-ig-unban="${esc(r.ticker)}">Gỡ ${esc(r.ticker)} khỏi Sổ đen</button>`
      : `<button type="button" style="height:34px;padding:0 12px;border-radius:8px;background:#e11d48;color:#fff;border:none;font-weight:700;font-size:12.5px;cursor:pointer" data-ig-quickban="${esc(r.ticker)}">🚫 Đưa ${esc(r.ticker)} vào Sổ đen Cấm mua</button>`;

    return `
      <div style="margin-top:14px;padding:16px;border-radius:12px;border:1.5px solid ${borderCol};background:${bgCol}">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
          <div>
            <span style="font-weight:800;font-size:15.5px;color:${badgeCol}">${esc(r.ticker)} · ${esc(r.verdict_label)}</span>
            <span class="mono" style="margin-left:10px;font-size:12.5px;color:var(--text-muted)">
              Điểm Liêm chính: <strong style="color:${badgeCol}">${esc(r.integrity_score)}/100</strong> ·
              Mức Nguy hiểm: <strong style="color:${dangerIdx >= 50 ? "#fb7185" : dangerIdx >= 25 ? "#fbbf24" : "#34d399"}">${esc(dangerIdx)}/100</strong> ·
              Xả hàng KT: <strong>${esc((r.early_leak && r.early_leak.leak_score) || 0)}/100</strong>
            </span>
          </div>
          <div>${toggleBtn}</div>
        </div>
        <p style="margin:8px 0 12px;font-size:13px;color:var(--text);font-weight:500">${esc(r.action_note)}</p>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px">
          <div>
            <div style="font-size:11.5px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--text-muted)">Lớp 1 · Hồ sơ Đạo đức &amp; Dấu chân Xả hàng OHLCV</div>
            ${leakHtml}
          </div>
          <div>
            <div style="font-size:11.5px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--text-muted)">Lớp 2 · Quét Tin xấu (NewF319 · Facebook/Đội nhóm · Báo chí)</div>
            ${newsHtml}
          </div>
        </div>
      </div>`;
  }

  function renderRumorHubPanel(catOptions) {
    const hub = state.hub;
    const meta = (hub && hub.category_meta) || {
      PRODUCT_FRAUD: { icon: "💎", short: "Gian lận SP / Lừa đảo", tone: "bad" },
      LEGAL_INVESTIGATION: { icon: "⚖️", short: "Điều tra / Khởi tố", tone: "bad" },
      MARKET_MANIPULATION: { icon: "🎭", short: "Đội lái / Úp bô", tone: "bad" },
      ACCOUNTING_FRAUD: { icon: "📊", short: "BCTC / Trái phiếu", tone: "bad" },
      INSIDER_EXODUS: { icon: "🚪", short: "Lãnh đạo thoái vốn", tone: "warn" },
      RUMOR_SOCIAL: { icon: "🗣️", short: "Tin đồn F319 / FB", tone: "warn" },
    };
    const byCat = (hub && hub.by_category) || {};
    const bySrc = (hub && hub.by_source) || { NEWF319: 0, SOCIAL_GROUP: 0, PRESS_LEGAL: 0 };

    const catCards = Object.entries(meta)
      .map(([code, m]) => {
        const cnt = byCat[code] || 0;
        const active = state.filterCat === code;
        const bd = active ? "var(--accent)" : m.tone === "bad" ? "rgba(244,63,94,0.35)" : "rgba(245,158,11,0.35)";
        const bg = active ? "rgba(56,189,248,0.14)" : "var(--bg-card)";
        return `
          <button type="button" data-ig-cat="${esc(code)}" style="text-align:left;padding:10px 12px;border-radius:10px;border:1.5px solid ${bd};background:${bg};cursor:pointer;color:var(--text)">
            <div style="display:flex;justify-content:space-between;align-items:center">
              <span style="font-size:15px">${esc(m.icon)}</span>
              <strong class="mono" style="font-size:16px;color:${cnt > 0 && m.tone === "bad" ? "#fb7185" : cnt > 0 ? "#fbbf24" : "var(--text-muted)"}">${esc(cnt)}</strong>
            </div>
            <div style="font-size:11.5px;font-weight:700;margin-top:4px;color:var(--text)">${esc(m.short)}</div>
          </button>`;
      })
      .join("");

    let items = (hub && hub.items) || [];
    if (state.filterCat !== "ALL") items = items.filter((it) => it.category === state.filterCat);
    if (state.filterSource !== "ALL") items = items.filter((it) => it.source_group === state.filterSource);

    const rowsHtml = state.loadingHub && !hub
      ? `<tr><td colspan="5" style="text-align:center;padding:18px;color:var(--text-muted)">Đang tổng hợp tin xấu trực tiếp từ NewF319.com, Facebook/Đội nhóm &amp; Báo chí...</td></tr>`
      : items.length
        ? items
            .slice(0, 40)
            .map((it) => {
              const m = meta[it.category] || { icon: "⚠️", short: it.category_label || "Cảnh báo", tone: "warn" };
              const srcCol = it.source_group === "NEWF319" ? "#38bdf8" : it.source_group === "SOCIAL_GROUP" ? "#c084fc" : "#fbbf24";
              const tkBtn = it.ticker
                ? `<button type="button" class="btn-icon" style="padding:2px 8px;font-size:11.5px;font-weight:700" data-ig-check="${esc(it.ticker)}">${esc(it.ticker)}</button>`
                : `<span style="color:var(--text-muted);font-size:11.5px">TT chung</span>`;
              const delBtn = it.user_submitted
                ? `<button type="button" class="btn-icon" style="padding:2px 6px;font-size:11px;margin-left:4px" data-ig-delrumor="${esc(it.id)}" title="Xóa tin đã nạp">✕</button>`
                : "";
              return `
                <tr>
                  <td>${tkBtn}</td>
                  <td><span style="display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;background:${m.tone === "bad" ? "rgba(244,63,94,0.16)" : "rgba(245,158,11,0.16)"};color:${m.tone === "bad" ? "#fb7185" : "#fbbf24"}">${esc(m.icon)} ${esc(m.short)}</span></td>
                  <td><span style="font-size:11.5px;font-weight:700;color:${srcCol}">${esc(it.source_label)}</span></td>
                  <td style="font-size:12.5px">
                    ${
                      it.link
                        ? `<a href="${safeUrl(it.link)}" target="_blank" rel="noopener noreferrer" style="color:var(--text);text-decoration:none;font-weight:600">${esc(it.title)} ↗</a>`
                        : `<strong style="color:var(--text)">${esc(it.title)}</strong>`
                    }
                    ${(it.keywords || []).length ? `<div style="font-size:11px;color:var(--text-muted);margin-top:2px">Từ khóa: ${esc(it.keywords.join(", "))}</div>` : ""}
                  </td>
                  <td class="mono" style="font-size:11.5px;white-space:nowrap;text-align:right">${esc(it.date_vn || "")}${delBtn}</td>
                </tr>`;
            })
            .join("")
        : `<tr><td colspan="5" style="text-align:center;padding:16px;color:var(--text-muted)">Không có tin xấu nào khớp bộ lọc hiện tại.</td></tr>`;

    return `
      <div class="panel mt-sm">
        <div class="panel-head compact">
          <div>
            <h3 class="panel-title">📡 Trung tâm Tổng hợp &amp; Phân loại Tin xấu (NewF319 · Facebook/Đội nhóm · Báo chí)</h3>
            <p class="panel-sub">Gom tự động từ <strong>newf319.com</strong>, tin đồn đội lái / Facebook / báo chí &amp; phân loại thành 6 nhóm rủi ro — bấm vào từng thẻ để lọc</p>
          </div>
          <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
            <span class="source-tag">Cập nhật ${esc((hub && hub.updated_at_vn) || "...")}</span>
            <button type="button" class="btn-icon" id="ig-hub-refresh-btn">↻ Quét lại NewF319 &amp; Tin xấu</button>
          </div>
        </div>

        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px;margin-bottom:12px">
          ${catCards}
        </div>

        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:12px">
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <button type="button" class="seg-btn ${state.filterSource === "ALL" ? "active" : ""}" data-ig-src="ALL">Tất cả (${esc((hub && hub.total_count) || 0)})</button>
            <button type="button" class="seg-btn ${state.filterSource === "NEWF319" ? "active" : ""}" data-ig-src="NEWF319">NewF319.com (${esc(bySrc.NEWF319 || 0)})</button>
            <button type="button" class="seg-btn ${state.filterSource === "SOCIAL_GROUP" ? "active" : ""}" data-ig-src="SOCIAL_GROUP">Facebook / Đội nhóm / Lái (${esc(bySrc.SOCIAL_GROUP || 0)})</button>
            <button type="button" class="seg-btn ${state.filterSource === "PRESS_LEGAL" ? "active" : ""}" data-ig-src="PRESS_LEGAL">Báo chí &amp; Pháp lý (${esc(bySrc.PRESS_LEGAL || 0)})</button>
          </div>
          ${state.filterCat !== "ALL" ? `<button type="button" class="btn-icon" data-ig-cat="ALL">✕ Bỏ lọc loại tin</button>` : ""}
        </div>

        <form id="ig-rumor-form" style="display:grid;grid-template-columns:92px 175px 195px 1fr auto;gap:8px;align-items:center;margin-bottom:12px;padding:10px;border-radius:10px;background:rgba(192,132,252,0.07);border:1px dashed rgba(192,132,252,0.35)">
          <input type="text" id="ig-rm-ticker" style="height:34px;padding:0 9px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:12.5px;text-transform:uppercase" maxlength="10" placeholder="Mã CP..." required />
          <select id="ig-rm-src" style="height:34px;padding:0 8px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:12px">
            <option value="Facebook / Đội nhóm">Facebook / Hội nhóm</option>
            <option value="Đội lái / Zalo kín">Đội lái / Zalo kín</option>
            <option value="NewF319.com">NewF319.com</option>
            <option value="Tin nội bộ / Rò rỉ">Tin nội bộ / Rò rỉ</option>
          </select>
          <select id="ig-rm-cat" style="height:34px;padding:0 8px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:12px">
            <option value="">Tự động phân loại...</option>
            ${catOptions}
          </select>
          <input type="text" id="ig-rm-title" style="height:34px;padding:0 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:12.5px" maxlength="260" placeholder="Dán tin đồn từ group Facebook / đội lái / Zalo để Bộ não ghi nhớ &amp; cảnh báo..." required />
          <button type="submit" style="height:34px;padding:0 12px;border-radius:8px;background:#7c3aed;color:#fff;border:none;font-weight:700;font-size:12px;cursor:pointer;white-space:nowrap">+ Nạp tin đồn</button>
        </form>

        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Mã</th>
                <th>Phân loại tin xấu</th>
                <th>Nguồn</th>
                <th>Nội dung tin đồn / Cảnh báo</th>
                <th style="text-align:right">Thời gian</th>
              </tr>
            </thead>
            <tbody>${rowsHtml}</tbody>
          </table>
        </div>
      </div>`;
  }

  function render() {
    const mount = document.getElementById("integrity-shield-mount");
    if (!mount) return;

    const catOptions = Object.entries(
      Object.keys(state.categories).length
        ? state.categories
        : {
            PRODUCT_FRAUD: "Gian lận Sản phẩm / Hàng giả / Lừa đảo",
            LEGAL_INVESTIGATION: "Điều tra / Khởi tố / Bắt bớ / Thanh tra",
            MARKET_MANIPULATION: "Đội lái / Thao túng / Úp bô / Bán chui",
            ACCOUNTING_FRAUD: "Gian lận BCTC / Lãi ảo / Trái phiếu / Lỗ nặng",
            INSIDER_EXODUS: "Lãnh đạo thoái vốn / Từ nhiệm / Nội bộ lục đục",
            RUMOR_SOCIAL: "Tin đồn bất lợi (NewF319 · Facebook · Đội nhóm)",
          }
    )
      .map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`)
      .join("");

    const blRows = state.blacklist.length
      ? state.blacklist
          .map(
            (b) => `
          <tr>
            <td><strong class="mono" style="color:#fb7185">${esc(b.ticker)}</strong></td>
            <td><span style="display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;background:rgba(244,63,94,0.16);color:#fb7185">${esc(b.category_label)}</span></td>
            <td style="font-size:12.5px">${esc(b.reason)}</td>
            <td class="mono" style="font-size:12px;white-space:nowrap">${esc(b.added_at_vn)}</td>
            <td style="text-align:right;white-space:nowrap">
              <button type="button" class="btn-icon" style="padding:3px 9px;font-size:12px" data-ig-check="${esc(b.ticker)}">Soi</button>
              <button type="button" class="btn-icon" style="padding:3px 9px;font-size:12px;margin-left:4px" data-ig-unban="${esc(b.ticker)}">Gỡ</button>
            </td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="5" style="text-align:center;color:var(--text-muted);padding:14px">Chưa có mã nào trong Sổ đen.</td></tr>`;

    const radarHtml = state.scanningRadar
      ? `<div class="vimo-loading-box" style="margin-top:10px">Đang quét song song dữ liệu nến OHLCV 100 phiên &amp; Sổ đen để phát hiện xả hàng sớm...</div>`
      : state.radar.length
        ? `<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(225px,1fr));gap:10px;margin-top:10px">
            ${state.radar
              .map((it) => {
                const col = it.tone === "bad" ? "#fb7185" : it.tone === "warn" ? "#fbbf24" : "#34d399";
                const bd = it.tone === "bad" ? "rgba(244,63,94,0.50)" : it.tone === "warn" ? "rgba(245,158,11,0.42)" : "rgba(16,185,129,0.28)";
                const dIdx = it.danger_index != null ? it.danger_index : 100 - (it.integrity_score || 0);
                return `
                  <div style="padding:10px 12px;border-radius:10px;border:1.5px solid ${bd};background:var(--bg-card);cursor:pointer" data-ig-check="${esc(it.ticker)}">
                    <div style="display:flex;justify-content:space-between;align-items:center">
                      <strong class="mono" style="font-size:14.5px">${esc(it.ticker)}</strong>
                      <span class="mono" style="font-size:12px;font-weight:700;color:${col}">Liêm chính ${esc(it.integrity_score)}/100</span>
                    </div>
                    <div style="font-size:11.5px;color:${col};font-weight:700;margin-top:4px">${esc(it.verdict_label)}</div>
                    <div style="font-size:11.5px;color:var(--text-muted);margin-top:4px">
                      Nguy hiểm: <strong style="color:${dIdx >= 50 ? "#fb7185" : "var(--text)"}">${esc(dIdx)}/100</strong> ·
                      Xả hàng KT: <strong>${esc((it.early_leak && it.early_leak.leak_score) || 0)}đ</strong>
                    </div>
                  </div>`;
              })
              .join("")}
          </div>`
        : `<div style="font-size:12.5px;color:var(--text-muted);margin-top:8px">Bấm <strong>"🛰️ Quét Radar Rò rỉ Sớm"</strong> để máy quét nến OHLCV 100 phiên của toàn rổ cổ phiếu + Sổ đen, cảnh báo sớm mã bị tay to xả hàng trước khi tin xấu lên mặt báo.</div>`;

    mount.innerHTML = `
      <section class="section" id="sec-integrity-shield">
        <div class="section-head">
          <div>
            <span class="eyebrow">BỘ NÃO LIÊM CHÍNH HOAINGUYEN · NEWF319 · FACEBOOK / ĐỘI NHÓM · RADAR RÒ RỈ SỚM</span>
            <h2 class="section-title">🛡️ Bộ não Liêm chính &amp; Tình báo Tin xấu Thị trường</h2>
            <p class="section-desc">Tránh xa 100% doanh nghiệp gian lận kinh doanh / lừa đảo (VD: PNJ), gom &amp; phân loại tin đồn từ NewF319, đội nhóm Facebook/lái và cảnh báo sớm xả hàng nội bộ trước khi lên báo</p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <form id="ig-check-form" style="display:flex;gap:6px;align-items:center">
              <input type="text" id="ig-check-input" style="width:140px;height:36px;padding:0 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:13px;text-transform:uppercase" maxlength="10" placeholder="Soi mã (VD: PNJ)" />
              <button type="submit" class="btn-primary">🔍 Soi Liêm chính</button>
            </form>
            <button type="button" class="btn-icon" id="ig-radar-scan-btn">🛰️ Quét Radar Rò rỉ Sớm</button>
          </div>
        </div>

        ${state.error ? `<div style="color:#fb7185;font-size:12.5px;margin-bottom:8px">⚠️ ${esc(state.error)}</div>` : ""}
        ${renderCheckCard()}
        ${renderRumorHubPanel(catOptions)}

        <div class="panel mt-sm">
          <div class="panel-head compact">
            <div>
              <h3 class="panel-title">🚫 Sổ đen Liêm chính — Danh sách Cấm mua Tuyệt đối (${state.blacklist.length} mã)</h3>
              <p class="panel-sub">Mọi mã trong Sổ đen luôn bị chấm 0/100 Liêm chính (100/100 Nguy hiểm) và tự động VETO CẤM MUA trên Hội tụ 3-in-1 &amp; Trading Ngắn hạn</p>
            </div>
          </div>

          <form id="ig-add-form" style="display:grid;grid-template-columns:100px 250px 1fr auto;gap:8px;align-items:center;margin-bottom:12px">
            <input type="text" id="ig-add-ticker" style="height:36px;padding:0 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:13px;text-transform:uppercase" maxlength="10" placeholder="Mã CP..." required />
            <select id="ig-add-cat" style="height:36px;padding:0 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:12.5px">${catOptions}</select>
            <input type="text" id="ig-add-reason" style="height:36px;padding:0 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:13px" maxlength="260" placeholder="Lý do tránh xa (VD: gian lận kinh doanh, hàng giả, lừa đảo...)" required />
            <button type="submit" style="height:36px;padding:0 14px;border-radius:8px;background:#e11d48;color:#fff;border:none;font-weight:700;font-size:12.5px;cursor:pointer;white-space:nowrap">+ Cấm mua</button>
          </form>

          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Mã</th>
                  <th>Loại vi phạm</th>
                  <th>Lý do tránh xa (Quy tắc Liêm chính)</th>
                  <th>Ngày ghi nhận</th>
                  <th style="text-align:right">Thao tác</th>
                </tr>
              </thead>
              <tbody>${blRows}</tbody>
            </table>
          </div>
        </div>

        <div class="panel mt-sm">
          <div class="panel-head compact">
            <div>
              <h3 class="panel-title">🛰️ Radar Dự báo Sớm Rò rỉ Tin xấu (OHLCV 100 phiên thật)</h3>
              <p class="panel-sub">Phát hiện xả hàng đột biến (Vol &ge; 2.2x), phân phối âm thầm, Gap giảm thanh khoản lớn &amp; gãy nền ngược thị trường</p>
            </div>
          </div>
          ${radarHtml}
        </div>
      </section>`;

    bindEvents(mount);
  }

  function bindEvents(mount) {
    const checkForm = mount.querySelector("#ig-check-form");
    if (checkForm) {
      checkForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const inp = mount.querySelector("#ig-check-input");
        if (inp && inp.value.trim()) checkTicker(inp.value.trim());
      });
    }
    const addForm = mount.querySelector("#ig-add-form");
    if (addForm) {
      addForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const tk = (mount.querySelector("#ig-add-ticker")?.value || "").trim().toUpperCase();
        const cat = mount.querySelector("#ig-add-cat")?.value || "PRODUCT_FRAUD";
        const reason = (mount.querySelector("#ig-add-reason")?.value || "").trim();
        if (!tk) return;
        await mutateBlacklist("add", tk, reason, cat);
      });
    }
    const rmForm = mount.querySelector("#ig-rumor-form");
    if (rmForm) {
      rmForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const tk = (mount.querySelector("#ig-rm-ticker")?.value || "").trim().toUpperCase();
        const src = mount.querySelector("#ig-rm-src")?.value || "Facebook / Đội nhóm";
        const cat = mount.querySelector("#ig-rm-cat")?.value || "";
        const title = (mount.querySelector("#ig-rm-title")?.value || "").trim();
        if (!tk || !title) return;
        await submitUserRumor(tk, title, src, cat, "");
      });
    }
    const radarBtn = mount.querySelector("#ig-radar-scan-btn");
    if (radarBtn) radarBtn.addEventListener("click", () => loadBlacklist(true));

    const hubRefBtn = mount.querySelector("#ig-hub-refresh-btn");
    if (hubRefBtn) hubRefBtn.addEventListener("click", () => loadRumorHub(true));

    mount.querySelectorAll("[data-ig-cat]").forEach((el) => {
      el.addEventListener("click", () => {
        const c = el.dataset.igCat;
        state.filterCat = state.filterCat === c ? "ALL" : c;
        render();
      });
    });
    mount.querySelectorAll("[data-ig-src]").forEach((el) => {
      el.addEventListener("click", () => {
        state.filterSource = el.dataset.igSrc;
        render();
      });
    });
    mount.querySelectorAll("[data-ig-check]").forEach((el) => {
      el.addEventListener("click", () => checkTicker(el.dataset.igCheck));
    });
    mount.querySelectorAll("[data-ig-unban]").forEach((el) => {
      el.addEventListener("click", () => mutateBlacklist("remove", el.dataset.igUnban));
    });
    mount.querySelectorAll("[data-ig-quickban]").forEach((el) => {
      el.addEventListener("click", () => {
        const tk = el.dataset.igQuickban;
        mutateBlacklist("add", tk, "Đưa vào Sổ đen Liêm chính (hoainguyen) — nghi vấn gian lận / lừa đảo — KHÔNG MUA.", "PRODUCT_FRAUD");
      });
    });
    mount.querySelectorAll("[data-ig-delrumor]").forEach((el) => {
      el.addEventListener("click", () => deleteUserRumor(el.dataset.igDelrumor));
    });
  }

  window.IntegrityModule = {
    init() {
      if (!state.inited) {
        state.inited = true;
        render();
        loadBlacklist(false);
        loadRumorHub(false);
      }
    },
    checkTicker,
    mutateBlacklist,
  };
})();
