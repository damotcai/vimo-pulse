/* ============================================================================
   VĨ MÔ PULSE — Bộ não Liêm chính Doanh nghiệp & Radar Dự báo Sớm Rò rỉ Tin xấu
   - Quản lý Sổ đen Liêm chính (Cấm mua tuyệt đối, lưu bền vững SQLite + Turso)
   - Quét 3 lớp theo mã: Sổ đen + Quét Tin gian lận Live + Dấu chân xả hàng nội bộ
   - Radar Quét Sớm Rò rỉ Tin xấu song song trước khi lên mặt báo
   ============================================================================ */
(() => {
  "use strict";

  const state = {
    inited: false,
    blacklist: [],
    categories: {},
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
      state.error = `Không tải được dữ liệu Liêm chính: ${e.message}`;
    } finally {
      state.scanningRadar = false;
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

  async function mutateBlacklist(action, ticker, reason = "", category = "BUSINESS_FRAUD") {
    try {
      const resp = await fetch("/api/integrity/blacklist", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, ticker, reason, category }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      state.blacklist = data.blacklist || [];
      state.categories = data.categories || state.categories;
      // Refresh active check result if matching ticker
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

  function renderCheckCard() {
    if (state.checking) {
      return `<div class="vimo-loading-box" style="margin-top:12px">Đang quét 3 lớp: Sổ đen · Tin gian lận Live · Dấu chân xả hàng nội bộ...</div>`;
    }
    const r = state.checkResult;
    if (!r) return "";

    const borderCol = r.tone === "bad" ? "rgba(244,63,94,0.55)" : r.tone === "warn" ? "rgba(245,158,11,0.55)" : "rgba(16,185,129,0.45)";
    const bgCol = r.tone === "bad" ? "rgba(244,63,94,0.08)" : r.tone === "warn" ? "rgba(245,158,11,0.08)" : "rgba(16,185,129,0.07)";
    const badgeCol = r.tone === "bad" ? "#fb7185" : r.tone === "warn" ? "#fbbf24" : "#34d399";

    const leakSigs = (r.early_leak && r.early_leak.signals) || [];
    const newsHits = (r.news_scan && r.news_scan.hits) || [];

    const leakHtml = leakSigs.length
      ? leakSigs
          .map(
            (s) => `
          <div style="padding:8px 10px;border-radius:8px;background:rgba(244,63,94,0.10);border:1px solid rgba(244,63,94,0.28);margin-top:6px">
            <strong style="color:#fb7185;font-size:12.5px">🚨 ${esc(s.title)}</strong>
            <div style="font-size:12px;color:var(--text-muted);margin-top:3px">${esc(s.detail)}</div>
          </div>`
          )
          .join("")
      : `<div style="font-size:12.5px;color:var(--text-muted);margin-top:4px">✅ ${esc((r.early_leak && r.early_leak.summary) || "Chưa thấy dấu chân xả hàng nội bộ bất thường.")}</div>`;

    const newsHtml = newsHits.length
      ? newsHits
          .map(
            (h) => `
          <div style="padding:7px 10px;border-radius:8px;background:rgba(245,158,11,0.09);border:1px solid rgba(245,158,11,0.28);margin-top:6px">
            <a href="${safeUrl(h.link)}" target="_blank" rel="noopener noreferrer" style="color:var(--text);font-weight:600;font-size:12.5px;text-decoration:none">📰 ${esc(h.title)} ↗</a>
            <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px">${esc(h.category_label)} · ${esc(h.date_vn || "Gần đây")} · Từ khóa: <strong style="color:#fbbf24">${esc((h.keywords || []).join(", "))}</strong></div>
          </div>`
          )
          .join("")
      : `<div style="font-size:12.5px;color:var(--text-muted);margin-top:4px">✅ Không phát hiện tiêu đề tin gian lận/khởi tố/hàng giả trong ${esc((r.news_scan && r.news_scan.checked_count) || 0)} tin gần nhất.</div>`;

    const toggleBtn = r.blacklisted
      ? `<button type="button" class="btn btn-outline btn-sm" data-ig-unban="${esc(r.ticker)}">Gỡ ${esc(r.ticker)} khỏi Sổ đen</button>`
      : `<button type="button" class="btn btn-sm" style="background:#e11d48;color:#fff;border:none" data-ig-quickban="${esc(r.ticker)}">🚫 Đưa ${esc(r.ticker)} vào Sổ đen Cấm mua</button>`;

    return `
      <div style="margin-top:14px;padding:14px 16px;border-radius:12px;border:1px solid ${borderCol};background:${bgCol}">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
          <div>
            <span style="font-weight:800;font-size:15px;color:${badgeCol}">${esc(r.ticker)} · ${esc(r.verdict_label)}</span>
            <span class="mono" style="margin-left:10px;font-size:12.5px;color:var(--text-muted)">Điểm Liêm chính: <strong>${esc(r.integrity_score)}/100</strong> · Điểm Rò rỉ: <strong>${esc((r.early_leak && r.early_leak.leak_score) || 0)}/100</strong></span>
          </div>
          <div>${toggleBtn}</div>
        </div>
        <p style="margin:8px 0 10px;font-size:13px;color:var(--text)">${esc(r.action_note)}</p>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px">
          <div>
            <div style="font-size:11.5px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--text-muted)">Lớp 1 · Radar Rò rỉ Sớm (Giá &amp; Khối lượng trước tin)</div>
            ${leakHtml}
          </div>
          <div>
            <div style="font-size:11.5px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--text-muted)">Lớp 2 · Quét Tin Gian lận / Đạo đức / Pháp lý</div>
            ${newsHtml}
          </div>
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
            PRODUCT_FRAUD: "Gian lận sản phẩm / Hàng giả / Kém chất lượng",
            BUSINESS_FRAUD: "Gian lận kinh doanh / Đạo đức lãnh đạo",
            LEGAL_INVESTIGATION: "Điều tra / Khởi tố / Thanh tra pháp lý",
            MARKET_MANIPULATION: "Thao túng giá / Bán chui / Xử phạt UBCKNN",
            ACCOUNTING_FRAUD: "Gian lận BCTC / Kiểm toán ngoại trừ / Trái phiếu",
            INSIDER_EXODUS: "Lãnh đạo thoái vốn / Từ nhiệm bất thường",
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
            <td><span class="badge badge-danger" style="font-size:11px">${esc(b.category_label)}</span></td>
            <td style="font-size:12.5px">${esc(b.reason)}</td>
            <td class="mono" style="font-size:12px;white-space:nowrap">${esc(b.added_at_vn)}</td>
            <td style="text-align:right;white-space:nowrap">
              <button type="button" class="btn btn-outline btn-sm" data-ig-check="${esc(b.ticker)}" title="Soi chi tiết">Soi</button>
              <button type="button" class="btn btn-outline btn-sm" data-ig-unban="${esc(b.ticker)}" title="Gỡ khỏi Sổ đen">Gỡ</button>
            </td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="5" style="text-align:center;color:var(--text-muted);padding:14px">Chưa có mã nào trong Sổ đen.</td></tr>`;

    const radarHtml = state.scanningRadar
      ? `<div class="vimo-loading-box" style="margin-top:10px">Đang quét song song dấu hiệu rò rỉ tin xấu &amp; tin gian lận trên rổ cổ phiếu...</div>`
      : state.radar.length
        ? `<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px;margin-top:10px">
            ${state.radar
              .map((it) => {
                const col = it.tone === "bad" ? "#fb7185" : it.tone === "warn" ? "#fbbf24" : "#34d399";
                const bd = it.tone === "bad" ? "rgba(244,63,94,0.45)" : it.tone === "warn" ? "rgba(245,158,11,0.40)" : "rgba(16,185,129,0.28)";
                return `
                  <div style="padding:10px 12px;border-radius:10px;border:1px solid ${bd};background:var(--bg-card);cursor:pointer" data-ig-check="${esc(it.ticker)}">
                    <div style="display:flex;justify-content:space-between;align-items:center">
                      <strong class="mono" style="font-size:14px">${esc(it.ticker)}</strong>
                      <span class="mono" style="font-size:12px;font-weight:700;color:${col}">${esc(it.integrity_score)}/100</span>
                    </div>
                    <div style="font-size:11.5px;color:${col};font-weight:700;margin-top:4px">${esc(it.verdict_label)}</div>
                    <div style="font-size:11.5px;color:var(--text-muted);margin-top:4px">Rò rỉ sớm: <strong>${esc((it.early_leak && it.early_leak.leak_score) || 0)}đ</strong> · Tin xấu: <strong>${esc((it.news_scan && it.news_scan.hit_count) || 0)}</strong></div>
                  </div>`;
              })
              .join("")}
          </div>`
        : `<div style="font-size:12.5px;color:var(--text-muted);margin-top:8px">Bấm <strong>"🛰️ Quét Radar Rò rỉ Sớm"</strong> để máy tự phát hiện cổ phiếu đang bị tay to xả hàng bất thường trước khi tin xấu lên mặt báo.</div>`;

    mount.innerHTML = `
      <section class="section" id="sec-integrity-shield">
        <div class="section-head">
          <div>
            <h2 class="section-title">🛡️ Bộ não Liêm chính &amp; Radar Dự báo Sớm Rò rỉ Tin xấu</h2>
            <p class="section-sub">Quy tắc thép (hoainguyen): Tuyệt đối tránh xa doanh nghiệp gian lận kinh doanh, hàng giả/kém chất lượng &amp; cảnh báo sớm dấu hiệu xả hàng nội bộ trước khi tin ra báo</p>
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

        <div class="panel mt-sm">
          <div class="panel-head compact">
            <div>
              <h3 class="panel-title">🚫 Sổ đen Liêm chính — Danh sách Cấm mua Tuyệt đối (${state.blacklist.length} mã)</h3>
              <p class="panel-sub">Mọi mã trong Sổ đen sẽ tự động bị VETO CẤM MUA trên cả Hội tụ 3-in-1 và Trading Ngắn hạn</p>
            </div>
          </div>

          <form id="ig-add-form" style="display:grid;grid-template-columns:100px 250px 1fr auto;gap:8px;align-items:center;margin-bottom:12px">
            <input type="text" id="ig-add-ticker" style="height:36px;padding:0 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:13px;text-transform:uppercase" maxlength="10" placeholder="Mã CP..." required />
            <select id="ig-add-cat" style="height:36px;padding:0 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:12.5px">${catOptions}</select>
            <input type="text" id="ig-add-reason" style="height:36px;padding:0 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);font-size:13px" maxlength="260" placeholder="Lý do tránh xa (VD: nghi vấn hàng giả, gian lận kinh doanh...)" required />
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
              <h3 class="panel-title">🛰️ Radar Dự báo Sớm Rò rỉ Tin xấu (Trước khi lên mặt báo)</h3>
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
        const cat = mount.querySelector("#ig-add-cat")?.value || "BUSINESS_FRAUD";
        const reason = (mount.querySelector("#ig-add-reason")?.value || "").trim();
        if (!tk) return;
        await mutateBlacklist("add", tk, reason, cat);
      });
    }
    const radarBtn = mount.querySelector("#ig-radar-scan-btn");
    if (radarBtn) {
      radarBtn.addEventListener("click", () => loadBlacklist(true));
    }
    mount.querySelectorAll("[data-ig-check]").forEach((el) => {
      el.addEventListener("click", () => checkTicker(el.dataset.igCheck));
    });
    mount.querySelectorAll("[data-ig-unban]").forEach((el) => {
      el.addEventListener("click", () => mutateBlacklist("remove", el.dataset.igUnban));
    });
    mount.querySelectorAll("[data-ig-quickban]").forEach((el) => {
      el.addEventListener("click", () => {
        const tk = el.dataset.igQuickban;
        mutateBlacklist("add", tk, "Đưa vào Sổ đen Liêm chính (hoainguyen) — nghi vấn gian lận / rò rỉ tin xấu — KHÔNG MUA.", "BUSINESS_FRAUD");
      });
    });
  }

  window.IntegrityModule = {
    init() {
      if (!state.inited) {
        state.inited = true;
        render();
        loadBlacklist(false);
      }
    },
    checkTicker,
    mutateBlacklist,
  };
})();
