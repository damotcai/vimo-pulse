/* ============================================================================
   VĨ MÔ PULSE — TAB SOI TIN ĐỒN THỊ TRƯỜNG (TƯƠI MỚI ≤ 30 NGÀY GẦN NHẤT)
   - Chỉ giữ lại đúng chức năng Soi Tin Đồn (loại bỏ chấm điểm Liêm chính / Sổ đen gây báo giả)
   - Lọc cứng độ tươi <= 30 ngày (loại bỏ hoàn toàn tin cũ nhiều tháng / nhiều năm trước)
   - Nguồn: NewF319.com · Facebook / Đội nhóm / Lái · Báo chí (when:30d) · Sổ ghi chú tin đồn kín
   ============================================================================ */
(() => {
  "use strict";

  const state = {
    inited: false,
    hub: null,
    loadingHub: false,
    filterCat: "ALL",
    filterSource: "ALL",
    checkResult: null,
    checking: false,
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

  async function loadRumorHub(force = false) {
    state.loadingHub = true;
    render();
    try {
      const resp = await fetch(`/api/integrity/rumors?force=${force ? 1 : 0}`, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      state.hub = await resp.json();
      state.error = "";
    } catch (e) {
      state.error = `Không tải được bảng tin đồn: ${e.message}`;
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
      state.error = e.message || "Lỗi tra cứu tin đồn mã cổ phiếu.";
    } finally {
      state.checking = false;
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
      return `<div class="vimo-loading-box" style="margin-top:12px">Đang quét tin đồn tươi mới (≤ 30 ngày) trên NewF319 · Đội nhóm · Báo chí...</div>`;
    }
    const r = state.checkResult;
    if (!r) return "";

    const hits = (r.news_scan && r.news_scan.hits) || [];
    const hasRumors = hits.length > 0;
    const borderCol = hasRumors ? "rgba(245,158,11,0.55)" : "rgba(16,185,129,0.45)";
    const bgCol = hasRumors ? "rgba(245,158,11,0.08)" : "rgba(16,185,129,0.07)";
    const badgeCol = hasRumors ? "#fbbf24" : "#34d399";

    return `
      <div style="margin-top:14px;padding:15px 17px;border-radius:12px;border:1.5px solid ${borderCol};background:${bgCol}">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
            <span class="mono" style="font-size:20px;font-weight:900;color:var(--text-1)">${esc(r.ticker)}</span>
            <span style="padding:4px 12px;border-radius:999px;font-size:12px;font-weight:800;color:${badgeCol};border:1px solid ${borderCol}">
              ${hasRumors ? `🗣️ Có ${hits.length} tin đồn / cảnh báo trong 30 ngày gần nhất` : "✅ Sạch tin đồn bất lợi (30 ngày gần nhất)"}
            </span>
          </div>
          <span class="mono" style="font-size:11.5px;color:var(--text-3)">Quét lúc ${esc(r.updated_at_vn || "")}</span>
        </div>

        ${hasRumors ? `
          <div style="margin-top:12px;display:flex;flex-direction:column;gap:8px">
            ${hits.slice(0, 10).map((h) => `
              <div style="padding:10px 12px;border-radius:9px;background:rgba(15,23,42,0.28);border:1px solid var(--border);font-size:12.5px">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px">
                  <span style="font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:rgba(245,158,11,0.14);color:#fbbf24">${esc(h.source_label || "Tin đồn")}</span>
                  <span class="mono" style="font-size:11px;color:var(--text-3)">${esc(h.date_vn || "")}${h.age_days != null ? ` (${esc(h.age_days)} ngày trước)` : ""}</span>
                </div>
                ${h.link
                  ? `<a href="${safeUrl(h.link)}" target="_blank" rel="noopener noreferrer" style="color:var(--text-1);text-decoration:none;font-weight:700;line-height:1.45">${esc(h.title)}</a>`
                  : `<div style="color:var(--text-1);font-weight:700;line-height:1.45">${esc(h.title)}</div>`}
                <div style="margin-top:4px;font-size:11.5px;color:var(--text-3)">
                  Phân loại: <b>${esc(h.category_label || "Tin đồn")}</b>${(h.keywords || []).length ? ` · Từ khóa: ${esc(h.keywords.slice(0, 4).join(", "))}` : ""}
                </div>
              </div>
            `).join("")}
          </div>
        ` : `
          <div style="margin-top:10px;font-size:12.8px;color:var(--text-2);line-height:1.5">
            Không ghi nhận tin đồn bất lợi mới trên NewF319, Đội nhóm hay Báo chí trong vòng <b>30 ngày gần nhất</b>. (Tin cũ hơn 30 ngày đã được tự động loại bỏ để tránh báo động giả.)
          </div>
        `}
      </div>
    `;
  }

  function renderRumorHub() {
    const hub = state.hub;
    if (state.loadingHub && !hub) {
      return `<div class="vimo-loading-box">Đang tổng hợp tin đồn mới nhất từ NewF319.com &amp; Đội nhóm (≤ 30 ngày)...</div>`;
    }
    if (!hub) return "";

    const meta = hub.category_meta || {};
    const bySrc = hub.by_source || {};
    let items = hub.items || [];
    if (state.filterSource !== "ALL") {
      items = items.filter((it) => it.source_group === state.filterSource);
    }
    if (state.filterCat !== "ALL") {
      items = items.filter((it) => it.category === state.filterCat);
    }

    const srcBtns = [
      { key: "ALL", label: `Tất cả (${hub.total_count || 0})` },
      { key: "NEWF319", label: `NewF319 (${bySrc.NEWF319 || 0})` },
      { key: "SOCIAL_GROUP", label: `Facebook / Đội nhóm (${bySrc.SOCIAL_GROUP || 0})` },
      { key: "PRESS_LEGAL", label: `Báo chí ≤ 30N (${bySrc.PRESS_LEGAL || 0})` },
    ];

    const catBtns = [{ key: "ALL", label: "Mọi nhóm tin" }].concat(
      Object.entries(meta).map(([k, v]) => ({ key: k, label: `${v.icon || "•"} ${v.short || v.label}` }))
    );

    return `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px">
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          ${srcBtns.map((b) => `
            <button type="button" class="btn-ghost-sm" data-src-filter="${esc(b.key)}"
              style="padding:5px 11px;font-size:12px;border-radius:8px;${state.filterSource === b.key ? "background:rgba(56,189,248,0.18);border-color:rgba(56,189,248,0.5);color:#38bdf8;font-weight:800" : ""}">
              ${esc(b.label)}
            </button>`).join("")}
        </div>
        <button type="button" id="btn-rumor-refresh" class="btn-ghost-sm" style="padding:5px 12px;font-size:12px">
          ${state.loadingHub ? "⏳ Đang quét..." : "🔄 Quét tin mới"}
        </button>
      </div>

      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px">
        ${catBtns.map((b) => `
          <button type="button" class="btn-ghost-sm" data-cat-filter="${esc(b.key)}"
            style="padding:4px 10px;font-size:11.5px;border-radius:999px;${state.filterCat === b.key ? "background:rgba(245,158,11,0.16);border-color:rgba(245,158,11,0.45);color:#fbbf24;font-weight:700" : ""}">
            ${esc(b.label)}
          </button>`).join("")}
      </div>

      ${items.length ? `
        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:10px">
          ${items.slice(0, 40).map((it) => {
            const isCrit = it.severity === "CRITICAL" || it.severity === "HIGH";
            const badgeBg = isCrit ? "rgba(244,63,94,0.14)" : "rgba(245,158,11,0.14)";
            const badgeCol = isCrit ? "#fb7185" : "#fbbf24";
            return `
              <div style="padding:11px 13px;border-radius:10px;border:1px solid var(--border);background:rgba(15,23,42,0.22);display:flex;flex-direction:column;gap:6px">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap">
                  <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                    ${it.ticker ? `<button type="button" data-quick-rumor-tk="${esc(it.ticker)}" class="mono" style="padding:2px 8px;border-radius:6px;border:1px solid rgba(56,189,248,0.4);background:rgba(56,189,248,0.12);color:#38bdf8;font-weight:800;font-size:11.5px;cursor:pointer">${esc(it.ticker)}</button>` : ""}
                    <span style="padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;background:${badgeBg};color:${badgeCol}">${esc(it.source_label || "Tin đồn")}</span>
                  </div>
                  <span class="mono" style="font-size:11px;color:var(--text-3)">${esc(it.date_vn || "")}</span>
                </div>
                <div style="font-size:12.6px;font-weight:700;line-height:1.45;color:var(--text-1)">
                  ${it.link
                    ? `<a href="${safeUrl(it.link)}" target="_blank" rel="noopener noreferrer" style="color:inherit;text-decoration:none">${esc(it.title)}</a>`
                    : esc(it.title)}
                </div>
                <div style="display:flex;justify-content:space-between;align-items:center;font-size:11.2px;color:var(--text-3)">
                  <span>${esc(it.category_label || "Tin đồn")}</span>
                  ${it.user_submitted ? `<button type="button" data-del-rumor="${esc(it.id)}" style="background:none;border:none;color:#fb7185;cursor:pointer;font-size:11.5px;font-weight:700">Xóa</button>` : ""}
                </div>
              </div>
            `;
          }).join("")}
        </div>
      ` : `<div style="padding:18px;text-align:center;color:var(--text-3);font-size:13px">Chưa có tin đồn mới nào khớp bộ lọc trong 30 ngày gần nhất.</div>`}
    `;
  }

  function render() {
    const root = document.getElementById("integrity-shield-mount") || document.getElementById("integrity-root-mount");
    if (!root) return;

    root.innerHTML = `
      <div class="panel" style="padding:18px 20px;margin-bottom:16px">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;margin-bottom:12px">
          <div>
            <span class="eyebrow" style="color:#fbbf24">SOI TIN ĐỒN THỊ TRƯỜNG · CHỈ LỌC TIN TƯƠI ≤ 30 NGÀY GẦN NHẤT</span>
            <h2 class="panel-title" style="margin-top:4px;font-size:19px">🗣️ Soi Tin Đồn Cổ Phiếu (NewF319 · Facebook · Đội nhóm · Báo chí)</h2>
            <p class="panel-sub">Tự động loại bỏ hoàn toàn tin cũ quá 30 ngày để tránh cảnh báo giả. Chỉ tổng hợp tin đồn đang lan truyền thực tế.</p>
          </div>
        </div>

        <form id="rumor-check-form" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <input id="rumor-check-input" type="text" maxlength="10" placeholder="Nhập mã CP cần soi tin đồn (VD: SSI, DIG, HPG, NVL...)"
            style="flex:1;min-width:220px;padding:10px 14px;border-radius:10px;border:1px solid var(--border);background:var(--bg-elevated,rgba(15,23,42,0.5));color:var(--text-1);font-size:13.5px;font-weight:700;text-transform:uppercase" />
          <button type="submit" class="btn-primary" style="padding:10px 18px;border-radius:10px;font-weight:800;font-size:13px;cursor:pointer">
            🔍 Soi Tin Đồn (≤ 30N)
          </button>
        </form>

        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:10px;align-items:center">
          <span style="font-size:11.5px;color:var(--text-3)">Soi nhanh:</span>
          ${["SSI", "HPG", "VHM", "DIG", "NVL", "FPT", "STB"].map((tk) => `
            <button type="button" data-quick-rumor-tk="${tk}" class="btn-ghost-sm mono" style="padding:3px 10px;font-size:11.5px;font-weight:700">${tk}</button>
          `).join("")}
        </div>

        ${state.error ? `<div style="margin-top:10px;padding:9px 12px;border-radius:8px;background:rgba(244,63,94,0.12);color:#fb7185;font-size:12.5px">⚠️ ${esc(state.error)}</div>` : ""}
        ${renderCheckCard()}
      </div>

      <div class="panel" style="padding:18px 20px">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px">
          <div>
            <h3 class="panel-title" style="font-size:16px;margin:0">🔥 Bảng Tin Đồn Thị Trường Mới Nhất (≤ 30 Ngày)</h3>
            <p class="panel-sub" style="margin:3px 0 0">Tổng hợp &amp; phân loại tự động từ NewF319.com, Facebook/Đội nhóm và tin mới trong 30 ngày.</p>
          </div>
        </div>

        ${renderRumorHub()}

        <details style="margin-top:16px;border-top:1px dashed var(--border);padding-top:12px">
          <summary style="cursor:pointer;font-size:12.5px;font-weight:700;color:var(--text-2)">➕ Ghi chú tin đồn từ nhóm Facebook / Zalo kín (Admin)</summary>
          <form id="rumor-submit-form" style="display:grid;grid-template-columns:100px 1fr 160px auto;gap:8px;margin-top:10px">
            <input id="rm-ticker" type="text" maxlength="10" placeholder="Mã CP" required style="padding:8px 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-elevated,rgba(15,23,42,0.5));color:var(--text-1);text-transform:uppercase;font-weight:700" />
            <input id="rm-title" type="text" maxlength="240" placeholder="Nội dung tin đồn nghe được từ đội nhóm / Facebook..." required style="padding:8px 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-elevated,rgba(15,23,42,0.5));color:var(--text-1)" />
            <input id="rm-source" type="text" maxlength="50" value="Facebook / Đội nhóm" style="padding:8px 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-elevated,rgba(15,23,42,0.5));color:var(--text-1)" />
            <button type="submit" class="btn-primary" style="padding:8px 14px;border-radius:8px;font-weight:700;cursor:pointer">Lưu tin</button>
          </form>
        </details>
      </div>
    `;

    // Bind events
    const form = document.getElementById("rumor-check-form");
    if (form) {
      form.onsubmit = (e) => {
        e.preventDefault();
        const inp = document.getElementById("rumor-check-input");
        if (inp && inp.value.trim()) checkTicker(inp.value.trim());
      };
    }

    root.querySelectorAll("[data-quick-rumor-tk]").forEach((btn) => {
      btn.onclick = () => {
        const tk = btn.getAttribute("data-quick-rumor-tk");
        const inp = document.getElementById("rumor-check-input");
        if (inp) inp.value = tk;
        checkTicker(tk);
      };
    });

    root.querySelectorAll("[data-src-filter]").forEach((btn) => {
      btn.onclick = () => {
        state.filterSource = btn.getAttribute("data-src-filter") || "ALL";
        render();
      };
    });

    root.querySelectorAll("[data-cat-filter]").forEach((btn) => {
      btn.onclick = () => {
        state.filterCat = btn.getAttribute("data-cat-filter") || "ALL";
        render();
      };
    });

    const btnRef = document.getElementById("btn-rumor-refresh");
    if (btnRef) btnRef.onclick = () => loadRumorHub(true);

    const subForm = document.getElementById("rumor-submit-form");
    if (subForm) {
      subForm.onsubmit = async (e) => {
        e.preventDefault();
        const tk = document.getElementById("rm-ticker")?.value.trim();
        const title = document.getElementById("rm-title")?.value.trim();
        const src = document.getElementById("rm-source")?.value.trim() || "Facebook / Đội nhóm";
        if (tk && title) {
          await submitUserRumor(tk, title, src, "RUMOR_SOCIAL", "");
        }
      };
    }

    root.querySelectorAll("[data-del-rumor]").forEach((btn) => {
      btn.onclick = () => deleteUserRumor(btn.getAttribute("data-del-rumor"));
    });
  }

  function init() {
    if (!state.inited) {
      state.inited = true;
      render();
      loadRumorHub(false);
    }
  }

  window.IntegrityModule = {
    init,
    render,
    checkTicker,
    loadRumorHub,
  };
})();
