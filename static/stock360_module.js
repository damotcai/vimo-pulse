/* ==========================================================================
   VĨ MÔ PULSE — Soi Cổ Phiếu 360° (CIO Dossier: Định hình · Định lượng · Định tính)
   Đồng bộ 1 mã duy nhất qua 5 góc nhìn: Hồ sơ 3 Trụ · BCTC · Wyckoff · Trading · Tin Đồn
   ========================================================================== */
(() => {
  "use strict";

  const STOCK_SUBTABS = new Set(["stock360", "bctc", "wyckoff", "trading", "integrity"]);
  const QUICK_TICKERS = ["FPT", "VCB", "HPG", "MBB", "SSI", "MWG", "GAS", "VHM"];

  const state = {
    ticker: (localStorage.getItem("vimo_stock360_ticker") || "FPT").toUpperCase(),
    subTab: "mindmap",
    loading: false,
    error: null,
    dossier: null,
    loadedTicker: null,
    syncedSubTabs: {},
    navVnd: Number(localStorage.getItem("vimo_nav_vnd")) || 500000000, // 500 triệu mặc định
    riskPct: Number(localStorage.getItem("vimo_risk_pct")) || 1.5,
  };

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtNum(v, d = 1) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    return Number(v).toLocaleString("vi-VN", { maximumFractionDigits: d, minimumFractionDigits: 0 });
  }

  function fmtVnd(v) {
    if (v === null || v === undefined || Number.isNaN(Number(v)) || Number(v) <= 0) return "—";
    return `${Math.round(Number(v)).toLocaleString("vi-VN")}đ`;
  }

  function fmtSignedPct(v, d = 1) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    return `${n > 0 ? "+" : ""}${n.toFixed(d)}%`;
  }

  function toneColor(tone) {
    if (tone === "emerald" || tone === "PASS") return "#10b981";
    if (tone === "rose" || tone === "FAIL") return "#f43f5e";
    if (tone === "amber" || tone === "WARN") return "#f59e0b";
    return "#38bdf8";
  }

  function updateShellBarUI() {
    const bar = document.getElementById("stock360-shell-bar");
    if (!bar) return;
    const isStockView = STOCK_SUBTABS.has(state.subTab);
    bar.classList.toggle("hidden", !isStockView);
    bar.style.display = isStockView ? "flex" : "none";

    const inp = document.getElementById("s360-ticker-input");
    if (inp && document.activeElement !== inp) {
      inp.value = state.ticker;
    }

    bar.querySelectorAll(".s360-subtab").forEach((btn) => {
      const act = btn.dataset.s360Tab === state.subTab;
      btn.classList.toggle("active", act);
      btn.setAttribute("aria-selected", act ? "true" : "false");
    });

    bar.querySelectorAll(".s360-chip").forEach((chip) => {
      chip.classList.toggle("active", chip.dataset.s360Tk === state.ticker);
    });
  }

  function syncUnderlyingSubTab(subTab, ticker) {
    if (!ticker || subTab === "stock360") return;
    if (state.syncedSubTabs[subTab] === ticker) return;
    state.syncedSubTabs[subTab] = ticker;

    if (subTab === "bctc") {
      const inp = document.getElementById("bctc-search-input");
      const form = document.getElementById("bctc-search-form");
      if (inp && form && inp.value.trim().toUpperCase() !== ticker) {
        inp.value = ticker;
        form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
      }
    } else if (subTab === "wyckoff") {
      const inp = document.getElementById("wy-ticker-input");
      const form = document.getElementById("wy-search-form");
      if (inp && form && inp.value.trim().toUpperCase() !== ticker) {
        inp.value = ticker;
        form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
      }
    } else if (subTab === "trading") {
      const inp = document.getElementById("tr-ticker-input");
      const form = document.getElementById("tr-search-form");
      if (inp && form && inp.value.trim().toUpperCase() !== ticker) {
        inp.value = ticker;
        form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
      }
    } else if (subTab === "integrity") {
      const inp = document.getElementById("int-ticker-input");
      const btn = document.getElementById("int-scan-btn");
      if (inp && btn && inp.value.trim().toUpperCase() !== ticker) {
        inp.value = ticker;
        btn.click();
      }
    }
  }

  async function loadDossier(ticker, force = false) {
    const clean = String(ticker || state.ticker || "FPT").trim().toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 10);
    if (!clean) return;
    state.ticker = clean;
    localStorage.setItem("vimo_stock360_ticker", clean);
    updateShellBarUI();

    if (!force && state.loadedTicker === clean && state.dossier) {
      renderDossier();
      return;
    }

    state.loading = true;
    state.error = null;
    renderDossier();

    try {
      const resp = await fetch(`/api/stock/dossier/${encodeURIComponent(clean)}`, { cache: "no-store" });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok || data.error) {
        throw new Error(data.error || `HTTP ${resp.status}`);
      }
      state.dossier = data;
      state.loadedTicker = clean;
    } catch (e) {
      state.error = e.message || "Không tải được Hồ sơ 3 Trụ.";
    } finally {
      state.loading = false;
      renderDossier();
    }
  }

  function computePositionSizing(pos) {
    const nav = Math.max(1000000, Number(state.navVnd) || 500000000);
    const riskPct = Math.max(0.2, Math.min(5.0, Number(state.riskPct) || 1.5));
    const price = Number(pos.current_price) || 0;
    const stop = Number(pos.stop_loss) || 0;
    const maxPosPct = Number(pos.max_single_pos_pct) || 0;

    if (price <= 0 || maxPosPct <= 0) {
      return {
        nav,
        riskPct,
        maxBudgetVnd: 0,
        riskBudgetVnd: Math.round((nav * riskPct) / 100),
        shares: 0,
        actualCostVnd: 0,
        actualPctNav: 0,
        maxLossVnd: 0,
        estGainTp1Vnd: 0,
        cappedBy: maxPosPct <= 0 ? "Vĩ mô / Kỷ luật khóa mua mới" : "Thiếu giá thị trường",
      };
    }

    const riskPerShare = Math.max(price * 0.02, price - stop);
    const riskBudgetVnd = (nav * riskPct) / 100.0;
    const sharesByRisk = Math.floor(riskBudgetVnd / riskPerShare / 100) * 100;

    const maxBudgetVnd = (nav * maxPosPct) / 100.0;
    const sharesByCap = Math.floor(maxBudgetVnd / price / 100) * 100;

    const shares = Math.max(0, Math.min(sharesByRisk, sharesByCap));
    const cappedBy = sharesByCap <= sharesByRisk
      ? `Khóa trần CIO (${maxPosPct}% NAV)`
      : `Khóa rủi ro cắt lỗ (${riskPct}% NAV)`;

    const actualCostVnd = shares * price;
    const actualPctNav = nav > 0 ? (actualCostVnd / nav) * 100.0 : 0;
    const maxLossVnd = shares * Math.max(0, price - stop);
    const tp1 = Number(pos.tp1) || price * 1.1;
    const estGainTp1Vnd = shares * Math.max(0, tp1 - price);

    return {
      nav,
      riskPct,
      maxBudgetVnd,
      riskBudgetVnd,
      shares,
      actualCostVnd,
      actualPctNav,
      maxLossVnd,
      estGainTp1Vnd,
      cappedBy,
    };
  }

  function updateSizingDomOnly() {
    const d = state.dossier;
    if (!d || !d.positioning) return;
    const sz = computePositionSizing(d.positioning);
    const elShares = document.getElementById("s360-sz-shares");
    const elCost = document.getElementById("s360-sz-cost");
    const elLoss = document.getElementById("s360-sz-loss");
    const elGain = document.getElementById("s360-sz-gain");
    const elCap = document.getElementById("s360-sz-cap");
    if (elShares) elShares.textContent = `${sz.shares.toLocaleString("vi-VN")} CP`;
    if (elCost) elCost.textContent = `${fmtNum(sz.actualCostVnd / 1e6, 1)} tr (${sz.actualPctNav.toFixed(1)}% NAV)`;
    if (elLoss) elLoss.textContent = `-${fmtNum(sz.maxLossVnd / 1e6, 1)} tr`;
    if (elGain) elGain.textContent = `+${fmtNum(sz.estGainTp1Vnd / 1e6, 1)} tr`;
    if (elCap) elCap.textContent = sz.cappedBy;
  }

  function renderDossier() {
    const mount = document.getElementById("stock360-dossier-mount");
    if (!mount) return;

    if (state.loading) {
      mount.innerHTML = `
        <div class="vimo-loading-box" style="margin:18px 0">
          <span class="vimo-spinner"></span>
          <span>Đang tổng hợp Hồ sơ 3 Trụ (Định hình · Định lượng · Định tính) cho <strong>${esc(state.ticker)}</strong>...</span>
        </div>`;
      return;
    }

    if (state.error) {
      mount.innerHTML = `
        <div class="panel" style="padding:18px;border-color:rgba(244,63,94,0.35)">
          <div style="color:#fb7185;font-weight:700;margin-bottom:6px">Không tải được dữ liệu cho ${esc(state.ticker)}</div>
          <div style="font-size:13px;color:var(--text-muted)">${esc(state.error)}</div>
        </div>`;
      return;
    }

    const d = state.dossier;
    if (!d) {
      mount.innerHTML = `<div class="panel" style="padding:18px;color:var(--text-muted)">Nhập mã cổ phiếu ở thanh phía trên để xem Hồ sơ Quyết định 3 Trụ.</div>`;
      return;
    }

    const pos = d.positioning || {};
    const quant = d.quantitative || {};
    const qual = d.qualitative || {};
    const moat = qual.moat || {};
    const rumors = qual.rumors_30d || {};
    const sz = computePositionSizing(pos);
    const vCol = toneColor(pos.verdict_tone);

    const checklistHtml = (pos.checklist || [])
      .map((c) => {
        const col = toneColor(c.status);
        const badge = c.status === "PASS" ? "ĐẠT" : c.status === "WARN" ? "LƯU Ý" : "CHẶN";
        return `
          <div class="s360-check-row">
            <span class="s360-check-badge" style="color:${col};border-color:${col}44;background:${col}14">${badge}</span>
            <div style="flex:1;min-width:0">
              <div style="font-size:12.5px;font-weight:600;color:var(--text-primary)">${esc(c.title)}</div>
              <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px">${esc(c.detail)}</div>
            </div>
          </div>`;
      })
      .join("");

    const moatPillarsHtml = (moat.pillars || [])
      .map((p) => {
        const pct = Math.min(100, Math.round((Number(p.score) / Math.max(1, Number(p.max))) * 100));
        return `
          <div style="margin-bottom:9px">
            <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:3px">
              <span style="font-weight:600;color:var(--text-primary)">${esc(p.name)}</span>
              <span class="mono" style="color:var(--text-secondary)">${esc(p.score)}/${esc(p.max)}</span>
            </div>
            <div style="height:5px;border-radius:999px;background:rgba(148,163,184,0.16);overflow:hidden">
              <div style="width:${pct}%;height:100%;background:${toneColor(moat.tone)};border-radius:999px"></div>
            </div>
            <div style="font-size:11px;color:var(--text-muted);margin-top:2px">${esc(p.detail)}</div>
          </div>`;
      })
      .join("");

    const catalystsHtml = (qual.catalysts || [])
      .map(
        (c) => `
        <li class="s360-list-item">
          <span class="s360-tag">${esc(c.type)}</span>
          <strong>${esc(c.title)}</strong>
          <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px">${esc(c.detail)}</div>
        </li>`
      )
      .join("");

    const killersHtml = (qual.thesis_killers || [])
      .map(
        (k) => `
        <li class="s360-list-item s360-killer-item">
          <span class="s360-tag s360-tag-danger">${esc(k.severity)}</span>
          <strong>${esc(k.rule)}</strong>
          <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px">Hành động: ${esc(k.action)}</div>
        </li>`
      )
      .join("");

    const rumorHeadlinesHtml = (rumors.top_headlines || []).length
      ? (rumors.top_headlines || [])
          .map(
            (h) => `
            <div style="font-size:11.5px;padding:6px 0;border-top:1px solid var(--border)">
              <a href="${esc(h.url || "#")}" target="_blank" rel="noopener noreferrer" style="color:var(--text-primary);text-decoration:none;font-weight:500">${esc(h.title)}</a>
              <div style="color:var(--text-muted);font-size:10.5px;margin-top:2px">${esc(h.source)} · ${esc(h.date)}</div>
            </div>`
          )
          .join("")
      : `<div style="font-size:12px;color:var(--text-muted);margin-top:6px">Không ghi nhận tin đồn tiêu cực nổi bật trong 30 ngày gần nhất.</div>`;

    mount.innerHTML = `
      <!-- EXECUTIVE HEADER STRIP (INSTITUTIONAL CALM) -->
      <section class="panel s360-hero">
        <div class="s360-hero-left">
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
            <span class="s360-ticker-badge mono">${esc(d.ticker)}</span>
            <span style="font-size:12px;color:var(--text-muted)">${esc(d.exchange)} · ${esc(d.sector_vi)}</span>
            <span style="font-size:11px;color:var(--text-muted)">Cập nhật ${esc(d.updated_at_vn)}</span>
          </div>
          <h2 style="margin:6px 0 4px;font-size:19px;font-weight:700;color:var(--text-primary)">${esc(d.company_name)}</h2>
          <div style="font-size:13px;color:var(--text-secondary);line-height:1.5;max-width:760px">${esc(pos.action_note)}</div>
        </div>
        <div class="s360-hero-right">
          <div class="s360-verdict-pill" style="color:${vCol};border-color:${vCol}44;background:${vCol}12">${esc(pos.verdict)}</div>
          <div class="s360-hero-kpis mono">
            <div><span>Thị giá</span><strong>${fmtVnd(pos.current_price)}</strong></div>
            <div><span>Giá hợp lý</span><strong style="color:${Number(quant.upside_pct) >= 0 ? "#10b981" : "#f43f5e"}">${fmtVnd(quant.fair_value)} (${fmtSignedPct(quant.upside_pct, 1)})</strong></div>
            <div><span>Kỷ luật</span><strong>${esc(pos.checklist_pass)}/${esc(pos.checklist_total)} ĐẠT</strong></div>
          </div>
        </div>
      </section>

      <!-- 3 TRỤ CỘT CHUYÊN GIA: ĐỊNH HÌNH · ĐỊNH LƯỢNG · ĐỊNH TÍNH -->
      <div class="s360-grid-3">

        <!-- TRỤ 1: ĐỊNH HÌNH (POSITIONING & CAPITAL DISCIPLINE) -->
        <article class="panel s360-pillar">
          <div class="s360-pillar-head">
            <span class="s360-pillar-kicker">TRỤ 1 · ĐỊNH HÌNH</span>
            <h3>Kế hoạch Vị thế &amp; Máy tính Đi vốn</h3>
          </div>

          <div class="s360-plan-strip mono">
            <div><span>Cắt lỗ cứng</span><strong style="color:#f43f5e">${fmtVnd(pos.stop_loss)} (-${fmtNum(pos.stop_loss_pct, 1)}%)</strong></div>
            <div><span>Mục tiêu 1</span><strong style="color:#10b981">${fmtVnd(pos.tp1)} (+${fmtNum(pos.reward_pct, 1)}%)</strong></div>
            <div><span>Tỷ lệ R:R</span><strong style="color:${Number(pos.rr_ratio) >= 1.8 ? "#10b981" : "#f59e0b"}">${fmtNum(pos.rr_ratio, 2)} : 1</strong></div>
          </div>

          <!-- Interactive NAV Position Sizing Calculator -->
          <div class="s360-calc-box">
            <div style="font-size:11.5px;font-weight:700;color:var(--text-secondary);margin-bottom:8px">
              Máy tính Đi vốn (Khóa trần CIO: ≤ ${fmtNum(pos.max_single_pos_pct, 0)}% NAV · Trần CP toàn DM: ${fmtNum(pos.brain_max_equity_pct, 0)}%)
            </div>
            <div class="s360-calc-inputs">
              <label>
                <span>Tổng vốn NAV (triệu đ)</span>
                <input type="number" id="s360-nav-input" min="10" step="10" value="${Math.round(sz.nav / 1e6)}" />
              </label>
              <label>
                <span>Rủi ro tối đa / lệnh (% NAV)</span>
                <input type="number" id="s360-risk-input" min="0.5" max="5" step="0.5" value="${sz.riskPct}" />
              </label>
            </div>
            <div class="s360-calc-results mono">
              <div><span>Khối lượng tối đa</span><strong id="s360-sz-shares">${sz.shares.toLocaleString("vi-VN")} CP</strong></div>
              <div><span>Giá trị giải ngân</span><strong id="s360-sz-cost">${fmtNum(sz.actualCostVnd / 1e6, 1)} tr (${sz.actualPctNav.toFixed(1)}% NAV)</strong></div>
              <div><span>Mất tối đa nếu cắt lỗ</span><strong id="s360-sz-loss" style="color:#f43f5e">-${fmtNum(sz.maxLossVnd / 1e6, 1)} tr</strong></div>
              <div><span>Lãi dự kiến tại TP1</span><strong id="s360-sz-gain" style="color:#10b981">+${fmtNum(sz.estGainTp1Vnd / 1e6, 1)} tr</strong></div>
            </div>
            <div style="font-size:11px;color:var(--text-muted);margin-top:6px">Giới hạn chi phối: <strong id="s360-sz-cap">${esc(sz.cappedBy)}</strong></div>
          </div>

          <div style="margin-top:14px">
            <div style="font-size:12px;font-weight:700;color:var(--text-secondary);margin-bottom:8px">Checklist 5 Tiêu chí Kỷ luật Trước khi Bấm lệnh</div>
            <div class="s360-checklist">${checklistHtml}</div>
          </div>
        </article>

        <!-- TRỤ 2: ĐỊNH LƯỢNG (HARD NUMBERS & MOMENTUM) -->
        <article class="panel s360-pillar">
          <div class="s360-pillar-head">
            <span class="s360-pillar-kicker">TRỤ 2 · ĐỊNH LƯỢNG</span>
            <h3>Số liệu BCTC · Định giá · Cấu trúc Giá</h3>
          </div>

          <div class="s360-quant-grid mono">
            <div class="s360-q-card"><span>Điểm BCTC × Vĩ mô</span><strong>${fmtNum(quant.bctc_score, 1)}/100</strong></div>
            <div class="s360-q-card"><span>Piotroski F-Score</span><strong>${quant.piotroski_score ?? "—"}/9</strong></div>
            <div class="s360-q-card"><span>Beneish M-Score</span><strong style="color:${quant.beneish_flagged ? "#f43f5e" : "#10b981"}">${quant.beneish_flagged ? "Cảnh báo" : "Sạch"}</strong></div>
            <div class="s360-q-card"><span>ROE / Cổ tức</span><strong>${fmtNum(quant.roe, 1)}% · ${fmtNum(quant.dividend_yield, 1)}%</strong></div>
            <div class="s360-q-card"><span>P/E · P/B</span><strong>${fmtNum(quant.pe, 1)}x · ${fmtNum(quant.pb, 2)}x</strong></div>
            <div class="s360-q-card"><span>Altman Z-Score</span><strong>${fmtNum(quant.altman_z, 2)}</strong></div>
          </div>

          <div class="s360-subbox">
            <div class="s360-subbox-title">Động lượng KQKD Quý gần nhất (YoY)</div>
            <div class="s360-plan-strip mono" style="margin-bottom:0">
              <div><span>Doanh thu YoY</span><strong style="color:${Number(quant.rev_yoy_q) >= 0 ? "#10b981" : "#f43f5e"}">${fmtSignedPct(quant.rev_yoy_q, 1)}</strong></div>
              <div><span>LNST YoY</span><strong style="color:${Number(quant.npat_yoy_q) >= 0 ? "#10b981" : "#f43f5e"}">${fmtSignedPct(quant.npat_yoy_q, 1)}</strong></div>
              <div><span>Tương thích Vĩ mô</span><strong>${fmtNum(quant.macro_fit_score, 0)}/100</strong></div>
            </div>
          </div>

          <div class="s360-subbox" style="margin-top:12px">
            <div class="s360-subbox-title">Cấu trúc Kỹ thuật (Wyckoff × EMA 34/89/200)</div>
            <div class="s360-kv-list">
              <div><span>Pha Wyckoff</span><strong>${esc(quant.wyckoff_stage)} ${quant.wyckoff_phase ? `(${esc(quant.wyckoff_phase)})` : ""}</strong></div>
              <div><span>Tín hiệu Trading</span><strong>${esc(quant.trading_signal)}</strong></div>
              <div><span>Cấu trúc EMA</span><strong>${esc(quant.ema_alignment || "Đang đồng bộ")}</strong></div>
              <div><span>RSI-14</span><strong class="mono">${fmtNum(quant.rsi14, 1)}</strong></div>
            </div>
          </div>

          <div class="s360-deep-links">
            <button type="button" class="btn-icon" data-jump-sub="bctc">Mở BCTC chi tiết →</button>
            <button type="button" class="btn-icon" data-jump-sub="wyckoff">Soi Wyckoff →</button>
            <button type="button" class="btn-icon" data-jump-sub="trading">Xem Nến EMA →</button>
          </div>
        </article>

        <!-- TRỤ 3: ĐỊNH TÍNH (MOAT · CATALYSTS · THESIS KILLERS) -->
        <article class="panel s360-pillar">
          <div class="s360-pillar-head">
            <span class="s360-pillar-kicker">TRỤ 3 · ĐỊNH TÍNH (DỮ LIỆU THẬT)</span>
            <h3>Con hào Kinh tế · Xúc tác · Điểm Phá vỡ</h3>
          </div>

          <div class="s360-moat-box">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px">
              <strong style="color:${toneColor(moat.tone)};font-size:13.5px">${esc(moat.rating || "Đang chấm")}</strong>
              <span class="mono" style="font-size:13px;font-weight:700;color:${toneColor(moat.tone)}">${fmtNum(moat.score, 0)}/100</span>
            </div>
            <div style="font-size:12px;color:var(--text-muted);margin-bottom:10px;line-height:1.45">${esc(moat.summary)}</div>
            ${moatPillarsHtml}
          </div>

          <div style="margin-top:12px">
            <div class="s360-subbox-title">Chất xúc tác 3–6 tháng tới (Catalysts)</div>
            <ul class="s360-list">${catalystsHtml}</ul>
          </div>

          <div style="margin-top:12px">
            <div class="s360-subbox-title" style="color:#fb7185">Điểm Phá vỡ Luận điểm (Khi nào mình SAI?)</div>
            <ul class="s360-list">${killersHtml}</ul>
          </div>

          <div class="s360-subbox" style="margin-top:12px">
            <div style="display:flex;justify-content:space-between;align-items:center">
              <span class="s360-subbox-title" style="margin:0">Tin đồn 30 ngày</span>
              <span style="font-size:11.5px;font-weight:700;color:${toneColor(rumors.tone)}">${esc(rumors.status_label)}</span>
            </div>
            ${rumorHeadlinesHtml}
            <div style="margin-top:8px">
              <button type="button" class="btn-icon" data-jump-sub="integrity" style="font-size:11.5px">Mở Soi Tin Đồn đầy đủ →</button>
            </div>
          </div>
        </article>
      </div>
    `;

    // Bind live NAV / Risk calculator inputs
    const navInp = document.getElementById("s360-nav-input");
    const riskInp = document.getElementById("s360-risk-input");
    if (navInp) {
      navInp.addEventListener("input", () => {
        const m = Number(navInp.value);
        if (m > 0) {
          state.navVnd = m * 1e6;
          localStorage.setItem("vimo_nav_vnd", String(state.navVnd));
          updateSizingDomOnly();
        }
      });
    }
    if (riskInp) {
      riskInp.addEventListener("input", () => {
        const r = Number(riskInp.value);
        if (r > 0 && r <= 10) {
          state.riskPct = r;
          localStorage.setItem("vimo_risk_pct", String(state.riskPct));
          updateSizingDomOnly();
        }
      });
    }

    // Bind deep-dive sub-tab buttons
    mount.querySelectorAll("[data-jump-sub]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sub = btn.dataset.jumpSub;
        if (sub && typeof window.VimoSwitchTab === "function") {
          window.VimoSwitchTab(sub);
        }
      });
    });
  }

  function initShellBarEvents() {
    const bar = document.getElementById("stock360-shell-bar");
    if (!bar || bar.dataset.bound === "1") return;
    bar.dataset.bound = "1";

    const form = document.getElementById("s360-search-form");
    const inp = document.getElementById("s360-ticker-input");
    if (form && inp) {
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const tk = inp.value.trim().toUpperCase();
        if (!tk) return;
        openStock360(tk, state.subTab);
      });
    }

    bar.querySelectorAll(".s360-subtab").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.s360Tab;
        if (target && typeof window.VimoSwitchTab === "function") {
          window.VimoSwitchTab(target);
        }
      });
    });

    const chipsWrap = document.getElementById("s360-quick-chips");
    if (chipsWrap) {
      chipsWrap.innerHTML = QUICK_TICKERS.map(
        (tk) => `<button type="button" class="s360-chip mono" data-s360-tk="${tk}">${tk}</button>`
      ).join("");
      chipsWrap.addEventListener("click", (e) => {
        const btn = e.target.closest(".s360-chip");
        if (!btn) return;
        openStock360(btn.dataset.s360Tk, state.subTab);
      });
    }
  }

  function openStock360(ticker, subTab = "stock360") {
    const clean = String(ticker || state.ticker || "FPT").trim().toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 10);
    if (!clean) return;
    const prev = state.ticker;
    state.ticker = clean;
    localStorage.setItem("vimo_stock360_ticker", clean);
    if (prev !== clean) {
      state.syncedSubTabs = {};
    }
    const dest = STOCK_SUBTABS.has(subTab) ? subTab : "stock360";
    if (typeof window.VimoSwitchTab === "function") {
      window.VimoSwitchTab(dest);
    }
    if (dest === "stock360") {
      loadDossier(clean, prev !== clean);
    } else {
      syncUnderlyingSubTab(dest, clean);
    }
  }

  function onShowTab(tab) {
    initShellBarEvents();
    state.subTab = tab;
    updateShellBarUI();
    if (tab === "stock360") {
      loadDossier(state.ticker, false);
    } else if (STOCK_SUBTABS.has(tab)) {
      syncUnderlyingSubTab(tab, state.ticker);
    }
  }

  window.VimoOpenStock360 = openStock360;
  window.Stock360Module = { onShowTab, loadDossier, openStock360, state };

  document.addEventListener("DOMContentLoaded", () => {
    initShellBarEvents();
    updateShellBarUI();
  });
})();
