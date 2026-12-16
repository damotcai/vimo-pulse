/* ============================================================================
   VĨ MÔ PULSE — TỶ GIÁ USD/VND 10 NGÂN HÀNG (CHỌN BANK) & VÀNG NHẪN SJC 99,99%
   ============================================================================ */
(() => {
  "use strict";

  const state = {
    bankData: null,
    selectedBank: "ALL",
    loading: false,
    goldVn: null,
  };

  function esc(v) {
    return String(v ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtVnd(v) {
    if (v == null || isNaN(Number(v))) return "—";
    return Number(v).toLocaleString("vi-VN") + "₫";
  }

  async function loadMultiBank(force = false) {
    state.loading = true;
    render();
    try {
      const resp = await fetch(`/api/vn/bank-fx?force=${force ? 1 : 0}`, { cache: "no-store" });
      if (resp.ok) state.bankData = await resp.json();
    } catch (_e) {
      // silent fallback
    } finally {
      state.loading = false;
      render();
    }
  }

  function render(dashData) {
    if (dashData && dashData.gold_vn) {
      state.goldVn = dashData.gold_vn;
    }
    const fxMount = document.getElementById("vn-multibank-fx-mount");
    if (!fxMount) return;

    const bd = state.bankData || {};
    const banks = bd.banks || [];
    const sum = bd.summary || {};

    const filteredBanks =
      state.selectedBank === "ALL"
        ? banks
        : banks.filter((b) => b.code === state.selectedBank);

    const bankOptions = [
      `<option value="ALL" ${state.selectedBank === "ALL" ? "selected" : ""}>Tất cả ${banks.length} ngân hàng (So sánh)</option>`,
      ...banks.map((b) => `<option value="${esc(b.code)}" ${state.selectedBank === b.code ? "selected" : ""}>${esc(b.name)} (${esc(b.code)}) — Bán ${fmtVnd(b.sell)}</option>`),
    ].join("");

    const bankHtml = `
      <div class="panel" style="padding:16px 18px;margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px">
          <div>
            <span class="eyebrow" style="color:#38bdf8">TỶ GIÁ USD/VND ĐA NGÂN HÀNG · SO SÁNH BIG4 &amp; TMCP</span>
            <h3 class="panel-title" style="margin:3px 0 0;font-size:16px">🏦 Tỷ giá USD/VND các Ngân hàng Việt Nam</h3>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <select id="sel-vn-bank-fx" style="padding:6px 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg-elevated,rgba(15,23,42,.6));color:var(--text-1);font-size:12.5px;font-weight:700">
              ${bankOptions}
            </select>
            <button type="button" id="btn-vn-bank-fx-refresh" class="btn-ghost-sm" style="padding:6px 11px;font-size:12px">
              ${state.loading ? "⏳ Đang tải..." : "🔄 Cập nhật"}
            </button>
          </div>
        </div>

        ${sum.lowest_sell_bank ? `
          <div style="display:flex;gap:12px;flex-wrap:wrap;font-size:12px;margin-bottom:10px;padding:8px 11px;border-radius:8px;background:rgba(148,163,184,.06)">
            <span>🟢 Bán USD rẻ nhất: <b>${esc(sum.lowest_sell_bank)} (${fmtVnd(sum.lowest_sell_rate)})</b></span>
            <span>·</span>
            <span>🔵 Mua CK cao nhất: <b>${esc(sum.best_buy_bank)} (${fmtVnd(sum.best_buy_rate)})</b></span>
            <span>·</span>
            <span style="color:var(--text-3)">Cập nhật: ${esc(bd.updated_at_vn || "")}</span>
          </div>` : ""}

        ${banks.length ? `
          <div style="overflow-x:auto">
            <table style="width:100%;border-collapse:collapse;font-size:12.5px">
              <thead>
                <tr style="border-bottom:1px solid var(--border);color:var(--text-3);text-align:left">
                  <th style="padding:7px 8px">Ngân hàng</th>
                  <th style="padding:7px 8px">Nhóm</th>
                  <th style="padding:7px 8px;text-align:right">Mua tiền mặt</th>
                  <th style="padding:7px 8px;text-align:right">Mua chuyển khoản</th>
                  <th style="padding:7px 8px;text-align:right">Bán ra</th>
                  <th style="padding:7px 8px;text-align:right">Chênh lệch</th>
                </tr>
              </thead>
              <tbody>
                ${filteredBanks.map((b) => `
                  <tr style="border-bottom:1px solid rgba(148,163,184,.10)">
                    <td style="padding:8px;font-weight:800;color:var(--text-1)">${esc(b.name)} <span class="mono" style="font-size:11px;color:var(--text-3)">(${esc(b.code)})</span></td>
                    <td style="padding:8px"><span style="padding:2px 7px;border-radius:999px;font-size:10.5px;font-weight:700;background:${b.group === "Big4" ? "rgba(56,189,248,.14)" : "rgba(148,163,184,.12)"};color:${b.group === "Big4" ? "#38bdf8" : "var(--text-2)"}">${esc(b.group)}</span></td>
                    <td class="mono" style="padding:8px;text-align:right">${fmtVnd(b.buy_cash)}</td>
                    <td class="mono" style="padding:8px;text-align:right;color:#34d399;font-weight:700">${fmtVnd(b.buy_transfer)}</td>
                    <td class="mono" style="padding:8px;text-align:right;color:#fb7185;font-weight:800">${fmtVnd(b.sell)}</td>
                    <td class="mono" style="padding:8px;text-align:right;color:var(--text-3)">${fmtVnd(b.spread)}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        ` : `<div style="padding:14px;color:var(--text-3);font-size:12.5px">Đang tải bảng tỷ giá USD/VND từ 10 ngân hàng Việt Nam...</div>`}
      </div>
    `;

    fxMount.innerHTML = bankHtml;

    document.getElementById("sel-vn-bank-fx")?.addEventListener("change", (e) => {
      state.selectedBank = e.target.value || "ALL";
      render();
    });
    document.getElementById("btn-vn-bank-fx-refresh")?.addEventListener("click", () => loadMultiBank(true));
  }

  function init(dashData) {
    render(dashData);
    if (!state.bankData && !state.loading) {
      loadMultiBank(false);
    }
  }

  window.VnFxGoldExtras = { init, render, loadMultiBank };
})();
