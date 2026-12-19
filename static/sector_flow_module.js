/* ============================================================================
   VĨ MÔ PULSE — RADAR DÒNG TIỀN LUÂN CHUYỂN 10 NGÀNH CHỨNG KHOÁN VN
   - Đo GTGD (tỷ VNĐ), tỷ trọng % dòng tiền, đột biến Vol vs MA20, % 1P/5P/20P
   - Tự động nhận diện LIVE 15s (trong giờ khớp lệnh 09:00–14:45 T2–T6) vs EOD
   - Bấm vào mã dẫn đầu nhảy thẳng sang phân tích Trading Ngắn hạn
   ============================================================================ */
(() => {
  "use strict";

  const state = {
    inited: false,
    loading: false,
    data: null,
    timer: null,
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

  function fmtPct(v) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    return `${n >= 0 ? "+" : ""}${n.toFixed(2)}%`;
  }

  function pctCol(v) {
    if (v == null) return "var(--text-muted)";
    return Number(v) >= 0 ? "#34d399" : "#fb7185";
  }

  function barCol(score) {
    if (score >= 66) return "#34d399";
    if (score >= 52) return "#38bdf8";
    if (score >= 38) return "#fbbf24";
    return "#fb7185";
  }

  async function loadFlow(force = false, silent = false) {
    if (!silent) {
      state.loading = true;
      render();
    }
    try {
      const resp = await fetch(`/api/sector-flow?force=${force ? 1 : 0}`, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      state.data = await resp.json();
      state.error = "";
    } catch (e) {
      if (!silent) state.error = `Không tải được Dòng tiền Ngành: ${e.message}`;
    } finally {
      state.loading = false;
      render();
    }
  }

  function startSmartPolling() {
    if (state.timer) return;
    state.timer = setInterval(() => {
      if (document.hidden) return;
      if (!state.data || !state.data.market_open) return;
      const pane = document.querySelector('.ws-pane[data-pane="fusion"]');
      if (pane && pane.classList.contains("active")) {
        loadFlow(false, true);
      }
    }, 15000);
  }

  function openTickerInTrading(ticker) {
    if (typeof window.VimoOpenStock360 === "function") {
      window.VimoOpenStock360(ticker, "stock360");
      return;
    }
    if (typeof window.VimoSwitchTab === "function") {
      window.VimoSwitchTab("trading");
    }
    setTimeout(() => {
      const inp = document.getElementById("tr-ticker-input");
      const form = document.getElementById("tr-search-form");
      if (inp && form) {
        inp.value = ticker;
        form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
      }
    }, 220);
  }

  function render() {
    const mount = document.getElementById("sector-flow-mount");
    if (!mount) return;

    const d = state.data;
    if (!d && state.loading) {
      mount.innerHTML = `<section class="section" id="sec-sector-flow"><div class="vimo-loading-box"><span class="vimo-spinner"></span><span>Đang quét dòng tiền luân chuyển 10 ngành (34 cổ phiếu đầu ngành)...</span></div></section>`;
      return;
    }

    const sectors = (d && d.sectors) || [];
    const topIn = d && d.top_inflow;
    const topOut = d && d.top_outflow;
    const isLive = Boolean(d && d.market_open);

    const rowsHtml = sectors
      .map((s) => {
        const bc = barCol(s.flow_score);
        const pillBg =
          s.tone === "good"
            ? "rgba(16,185,129,0.16)"
            : s.tone === "accent"
              ? "rgba(56,189,248,0.16)"
              : s.tone === "warn"
                ? "rgba(245,158,11,0.16)"
                : "rgba(244,63,94,0.16)";
        const pillCol =
          s.tone === "good" ? "#34d399" : s.tone === "accent" ? "#38bdf8" : s.tone === "warn" ? "#fbbf24" : "#fb7185";
        const leadersHtml = (s.leaders || [])
          .map((m) => {
            const isSusp = Boolean(m.suspended_transfer);
            const tagText = isSusp ? "Chuyển sàn" : fmtPct(m.chg_1d_pct);
            const tagCol = isSusp ? "#94a3b8" : pctCol(m.chg_1d_pct);
            const tip = isSusp
              ? `${m.ticker}: Tạm ngừng giao dịch chuyển sàn (không tính vào thanh khoản hôm nay)`
              : `Bấm soi Trading ${m.ticker} (${fmtPct(m.chg_1d_pct)})`;
            return `<button type="button" class="btn-icon" data-sf-tk="${esc(m.ticker)}" style="padding:2px 7px;font-size:11px;margin:2px 3px 2px 0;${isSusp ? "opacity:0.7" : ""}" title="${esc(tip)}">
                <strong class="mono">${esc(m.ticker)}</strong>
                <span class="mono" style="color:${tagCol};margin-left:3px">${esc(tagText)}</span>
              </button>`;
          })
          .join("");
        return `
          <tr>
            <td><strong>${esc(s.icon)} ${esc(s.name)}</strong></td>
            <td style="min-width:130px">
              <div style="display:flex;align-items:center;gap:8px">
                <div style="flex:1;height:8px;border-radius:999px;background:rgba(148,163,184,0.18);overflow:hidden">
                  <div style="width:${Math.min(100, Math.max(4, s.flow_score))}%;height:100%;background:${bc};border-radius:999px"></div>
                </div>
                <strong class="mono" style="font-size:12px;color:${bc};min-width:30px;text-align:right">${esc(s.flow_score)}</strong>
              </div>
            </td>
            <td><span style="display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;background:${pillBg};color:${pillCol};white-space:nowrap">${esc(s.status_label)}</span></td>
            <td class="mono"><strong>${Math.round(s.val_bn).toLocaleString("vi-VN")} tỷ</strong> <span style="font-size:11px;color:var(--text-muted)">(${esc(s.val_share_pct)}%)</span></td>
            <td class="mono" style="color:${s.vol_ratio >= 1.2 ? "#38bdf8" : "var(--text-muted)"};font-weight:${s.vol_ratio >= 1.2 ? "700" : "500"}">${esc(s.vol_ratio)}x</td>
            <td class="mono" style="font-weight:700;color:${pctCol(s.chg_1d_pct)}">${esc(fmtPct(s.chg_1d_pct))}</td>
            <td class="mono" style="font-weight:700;color:${pctCol(s.chg_5d_pct)}">${esc(fmtPct(s.chg_5d_pct))}</td>
            <td class="mono" style="color:${pctCol(s.chg_20d_pct)}">${esc(fmtPct(s.chg_20d_pct))}</td>
            <td>${leadersHtml}</td>
          </tr>`;
      })
      .join("");

    mount.innerHTML = `
      <section class="section" id="sec-sector-flow">
        <div class="section-head">
          <div>
            <span class="eyebrow">DÒNG TIỀN LUÂN CHUYỂN 10 NGÀNH CỐT LÕI · RỔ 34 CỔ PHIẾU DẪN DẮT</span>
            <h2 class="section-title">🌊 Radar Dòng tiền Luân chuyển Theo Ngành</h2>
            <p class="section-desc">Phát hiện chính xác dòng tiền lớn đang đổ vào ngành nào &amp; rút ra khỏi ngành nào dựa trên GTGD thực tế, đột biến thanh khoản và động lượng 1P–5P–20P</p>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <span class="source-tag" style="${isLive ? "border-color:rgba(16,185,129,0.45);color:#34d399" : ""}">
              ${isLive ? `<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:#34d399;margin-right:5px"></span>` : ""}${esc((d && d.mode_label) || "Đang đồng bộ...")} · ${esc((d && d.updated_at_vn) || "")}
            </span>
            <button type="button" class="btn-icon" id="btn-sf-refresh">↻ Quét lại dòng tiền</button>
          </div>
        </div>

        ${state.error ? `<div style="color:#fb7185;font-size:12.5px;margin-bottom:8px">⚠️ ${esc(state.error)}</div>` : ""}

        <div class="panel">
          <div class="vrs-kpi-strip" style="margin-bottom:12px">
            <div class="vrs-kpi">
              <span>🟢 Ngành hút tiền #1</span>
              <strong style="color:#34d399">${topIn ? `${esc(topIn.icon)} ${esc(topIn.name)} (${esc(topIn.flow_score)}đ)` : "—"}</strong>
              <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px">${topIn ? `${esc(topIn.val_share_pct)}% GTGD · 5P: ${esc(fmtPct(topIn.chg_5d_pct))}` : ""}</div>
            </div>
            <div class="vrs-kpi">
              <span>🔴 Ngành rút tiền mạnh nhất</span>
              <strong style="color:#fb7185">${topOut ? `${esc(topOut.icon)} ${esc(topOut.name)} (${esc(topOut.flow_score)}đ)` : "—"}</strong>
              <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px">${topOut ? `${esc(topOut.val_share_pct)}% GTGD · 5P: ${esc(fmtPct(topOut.chg_5d_pct))}` : ""}</div>
            </div>
            <div class="vrs-kpi">
              <span>💰 Tổng GTGD rổ 34 mã trụ</span>
              <strong class="mono">${d && d.total_val_bn ? `${Math.round(d.total_val_bn).toLocaleString("vi-VN")} tỷ` : "—"}</strong>
              <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px">Phiên: ${esc(window.fmtDateVN ? window.fmtDateVN(d && d.latest_session) : (d && d.latest_session) || "—")}</div>
            </div>
            <div class="vrs-kpi">
              <span>⚖️ Tỷ lệ Ngành Hút / Rút</span>
              <strong class="mono"><span style="color:#34d399">${esc((d && d.inflow_sectors_count) ?? 0)} vào</span> · <span style="color:#fb7185">${esc((d && d.outflow_sectors_count) ?? 0)} rút</span></strong>
              <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px">Trong tổng số ${sectors.length} ngành</div>
            </div>
          </div>

          ${
            d && d.summary
              ? `<div style="padding:10px 12px;border-radius:10px;background:rgba(56,189,248,0.08);border:1px solid rgba(56,189,248,0.28);font-size:12.5px;margin-bottom:12px">
                  <strong>💡 Nhận định Dòng tiền:</strong> ${esc(d.summary)}
                </div>`
              : ""
          }

          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Nhóm Ngành</th>
                  <th>Điểm Hút tiền (0–100)</th>
                  <th>Trạng thái</th>
                  <th>GTGD · Tỷ trọng</th>
                  <th>Vol / MA20</th>
                  <th>1 Phiên</th>
                  <th>5 Phiên</th>
                  <th>20 Phiên</th>
                  <th>Mã dẫn dắt (Bấm để soi)</th>
                </tr>
              </thead>
              <tbody>${rowsHtml || `<tr><td colspan="9" style="text-align:center;color:var(--text-muted);padding:14px">Chưa có dữ liệu dòng tiền ngành.</td></tr>`}</tbody>
            </table>
          </div>
        </div>
      </section>`;

    mount.querySelector("#btn-sf-refresh")?.addEventListener("click", () => loadFlow(true, false));
    mount.querySelectorAll("[data-sf-tk]").forEach((btn) => {
      btn.addEventListener("click", () => openTickerInTrading(btn.dataset.sfTk));
    });
  }

  window.SectorFlowModule = {
    init() {
      startSmartPolling();
      if (!state.inited) {
        state.inited = true;
        render();
        loadFlow(false, false);
      } else {
        render();
      }
    },
    refresh: () => loadFlow(true, false),
  };
})();
