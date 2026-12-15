/**
 * static/macro_brain_module.js — Bộ Não Suy Luận Vĩ Mô Hiện Đại (hoainguyen CIO Standard)
 * =======================================================================================
 * Renders the self-auditing 6-Regime Macro Clock, 5-Link US->VN Causal Transmission Chain,
 * 4-Asset Regime Allocation, 3-Scenario Probabilistic Playbook + Flip Triggers, and
 * 7 Anti-Paradox Self-Audit Invariants right inside the Mindmap landing workspace.
 */
(function () {
  "use strict";

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function toneColor(tone) {
    if (tone === "good") return "var(--good, #10b981)";
    if (tone === "bad") return "var(--bad, #f43f5e)";
    if (tone === "warn") return "var(--warn, #f59e0b)";
    if (tone === "accent") return "var(--accent, #3b82f6)";
    return "var(--text-muted, #94a3b8)";
  }

  function toneBg(tone) {
    if (tone === "good") return "rgba(16,185,129,0.12)";
    if (tone === "bad") return "rgba(244,63,94,0.12)";
    if (tone === "warn") return "rgba(245,158,11,0.12)";
    if (tone === "accent") return "rgba(59,130,246,0.12)";
    return "rgba(148,163,184,0.10)";
  }

  function injectStyles() {
    if (document.getElementById("macro-brain-styles")) return;
    const css = `
      .mb-panel{background:var(--bg-panel,rgba(15,23,42,.72));border:1px solid var(--border,rgba(148,163,184,.18));border-radius:16px;padding:18px 20px;margin-top:16px}
      .mb-head{display:flex;flex-wrap:wrap;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:14px}
      .mb-eyebrow{font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--accent,#38bdf8);margin-bottom:4px}
      .mb-title{font-size:18px;font-weight:800;margin:0;color:var(--text-main,#f8fafc);display:flex;align-items:center;gap:8px;flex-wrap:wrap}
      .mb-badge{display:inline-flex;align-items:center;gap:6px;padding:5px 11px;border-radius:999px;font-size:12px;font-weight:700;border:1px solid transparent}
      .mb-thesis{font-size:13.5px;line-height:1.58;color:var(--text-main,#e2e8f0);background:rgba(148,163,184,.06);border-left:3px solid var(--accent,#38bdf8);padding:11px 14px;border-radius:8px;margin-bottom:14px}
      .mb-overrides{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:14px}
      .mb-ov-chip{font-size:11.5px;font-weight:600;padding:4px 10px;border-radius:999px;background:rgba(244,63,94,.12);color:var(--bad,#fb7185);border:1px solid rgba(244,63,94,.28)}
      .mb-subhead{font-size:12px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;color:var(--text-muted,#94a3b8);margin:14px 0 9px}
      .mb-chain{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}
      @media(max-width:1180px){.mb-chain{grid-template-columns:repeat(2,minmax(0,1fr))}}
      @media(max-width:640px){.mb-chain{grid-template-columns:1fr}}
      .mb-link{background:rgba(148,163,184,.05);border:1px solid var(--border,rgba(148,163,184,.16));border-radius:12px;padding:11px 12px;display:flex;flex-direction:column;gap:6px;position:relative}
      .mb-link-top{display:flex;align-items:center;justify-content:space-between;gap:6px}
      .mb-step{font-size:10.5px;font-weight:800;padding:2px 7px;border-radius:6px;background:rgba(56,189,248,.14);color:var(--accent,#38bdf8)}
      .mb-link-title{font-size:12.5px;font-weight:700;color:var(--text-main,#f1f5f9);line-height:1.35}
      .mb-link-metric{font-size:11.5px;font-family:"JetBrains Mono",monospace;color:var(--text-muted,#94a3b8)}
      .mb-link-impact{font-size:11.8px;line-height:1.45;color:var(--text-main,#cbd5e1)}
      .mb-grid2{display:grid;grid-template-columns:1fr 1.25fr;gap:14px;margin-top:14px}
      @media(max-width:960px){.mb-grid2{grid-template-columns:1fr}}
      .mb-box{background:rgba(148,163,184,.04);border:1px solid var(--border,rgba(148,163,184,.15));border-radius:12px;padding:13px 14px}
      .mb-alloc-bar{display:flex;height:12px;border-radius:999px;overflow:hidden;margin:8px 0 12px;background:rgba(148,163,184,.15)}
      .mb-alloc-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
      .mb-alloc-item{display:flex;align-items:center;justify-content:space-between;padding:8px 10px;border-radius:9px;background:rgba(148,163,184,.06);font-size:12px}
      .mb-alloc-pct{font-family:"JetBrains Mono",monospace;font-size:14px;font-weight:800}
      .mb-sectors{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:11px;font-size:11.8px}
      @media(max-width:560px){.mb-sectors{grid-template-columns:1fr}}
      .mb-sec-col{padding:9px 10px;border-radius:9px;background:rgba(148,163,184,.05)}
      .mb-sec-col ul{margin:5px 0 0 15px;padding:0;line-height:1.5}
      .mb-scen-list{display:flex;flex-direction:column;gap:9px}
      .mb-scen{padding:10px 12px;border-radius:10px;background:rgba(148,163,184,.05);border:1px solid var(--border,rgba(148,163,184,.15))}
      .mb-scen-head{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:4px;font-size:12.8px;font-weight:700}
      .mb-scen-prob{font-family:"JetBrains Mono",monospace;font-size:11.5px;font-weight:800;padding:2px 8px;border-radius:999px}
      .mb-scen-body{font-size:12px;line-height:1.48;color:var(--text-muted,#cbd5e1)}
      .mb-scen-trig{font-size:11.6px;margin-top:5px;color:var(--text-main,#f1f5f9)}
      .mb-audit-det{margin-top:12px;border-top:1px dashed var(--border,rgba(148,163,184,.22));padding-top:10px}
      .mb-audit-det summary{cursor:pointer;font-size:12.5px;font-weight:700;color:var(--text-main,#e2e8f0);user-select:none}
      .mb-audit-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:10px}
      @media(max-width:768px){.mb-audit-grid{grid-template-columns:1fr}}
      .mb-audit-row{padding:8px 10px;border-radius:8px;background:rgba(148,163,184,.05);font-size:11.8px;line-height:1.45}
      .mb-erp-bar{display:flex;flex-wrap:wrap;gap:10px;margin-top:10px;padding:8px 10px;border-radius:9px;background:rgba(56,189,248,.07);font-size:11.8px;font-family:"JetBrains Mono",monospace}
      .mb-v2-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:14px}
      @media(max-width:960px){.mb-v2-grid{grid-template-columns:1fr}}
      .mb-ll-bars{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:8px 0}
      .mb-ll-card{padding:9px 11px;border-radius:10px;background:rgba(148,163,184,.06);border:1px solid var(--border,rgba(148,163,184,.16))}
      .mb-ll-num{font-family:"JetBrains Mono",monospace;font-size:20px;font-weight:800;margin-top:2px}
      .mb-analog{padding:10px 12px;border-radius:10px;background:rgba(148,163,184,.05);border:1px solid var(--border,rgba(148,163,184,.15));margin-bottom:8px;font-size:12px;line-height:1.48}
      .mb-analog:last-child{margin-bottom:0}
      .mb-debate-cols{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:8px 0}
      @media(max-width:640px){.mb-debate-cols{grid-template-columns:1fr}}
      .mb-debate-col{padding:10px 11px;border-radius:10px;background:rgba(148,163,184,.05);font-size:12px;line-height:1.5}
      .mb-debate-col ul{margin:6px 0 0 15px;padding:0}
      .mb-score-row{display:flex;justify-content:space-between;gap:8px;padding:6px 9px;border-radius:8px;background:rgba(148,163,184,.05);font-size:11.6px;font-family:"JetBrains Mono",monospace;margin-top:6px}
      .mb-train-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:8px 0}
      @media(max-width:768px){.mb-train-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}
      .mb-kpi-tile{padding:8px 10px;border-radius:9px;background:rgba(148,163,184,.06);border:1px solid var(--border,rgba(148,163,184,.15))}
      .mb-kpi-lbl{font-size:10.5px;font-weight:700;color:var(--text-muted,#94a3b8);text-transform:uppercase}
      .mb-kpi-val{font-family:"JetBrains Mono",monospace;font-size:16px;font-weight:800;margin-top:2px}
      .mb-bridge-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:8px}
      @media(max-width:840px){.mb-bridge-grid{grid-template-columns:1fr}}
      .mb-sim-controls{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:10px 0}
      @media(max-width:840px){.mb-sim-controls{grid-template-columns:repeat(2,minmax(0,1fr))}}
      .mb-sim-fld{background:rgba(148,163,184,.05);padding:8px 10px;border-radius:9px;font-size:11.5px}
      .mb-sim-fld input[type="range"]{width:100%;margin-top:4px;accent-color:var(--accent,#38bdf8)}
      .mb-btn-mini{padding:5px 10px;border-radius:8px;border:1px solid var(--border,rgba(148,163,184,.25));background:rgba(56,189,248,.12);color:var(--text-main,#f8fafc);font-size:11.5px;font-weight:700;cursor:pointer}
      .mb-btn-mini:hover{background:rgba(56,189,248,.22)}
    `;
    const style = document.createElement("style");
    style.id = "macro-brain-styles";
    style.textContent = css;
    document.head.appendChild(style);
  }

  function renderMacroBrain(data) {
    const mount = document.getElementById("macro-brain-mount");
    if (!mount) return;
    const brain = data && data.macro_brain ? data.macro_brain : null;
    if (!brain || !brain.regime) {
      mount.innerHTML = "";
      return;
    }
    injectStyles();

    const reg = brain.regime;
    const shift = brain.regime_shift || {};
    const chain = brain.transmission_chain || [];
    const audit = brain.paradox_audit || {};
    const alloc = brain.allocation || {};
    const buckets = alloc.buckets || [];
    const scenarios = brain.scenarios || [];
    const val = brain.valuation_anchor || {};

    const regColor = toneColor(reg.tone);
    const regBg = toneBg(reg.tone);

    const overridesHtml = (audit.overrides || []).length
      ? `<div class="mb-overrides">${audit.overrides
          .map((o) => `<span class="mb-ov-chip">🛡️ ${esc(o)}</span>`)
          .join("")}</div>`
      : "";

    const chainHtml = chain
      .map((lk) => {
        const c = toneColor(lk.tone);
        const bg = toneBg(lk.tone);
        return `
          <div class="mb-link" style="border-top:2px solid ${c}">
            <div class="mb-link-top">
              <span class="mb-step">Nấc ${esc(lk.step)}</span>
              <span style="font-size:11px;font-weight:700;padding:2px 7px;border-radius:999px;background:${bg};color:${c}">${esc(lk.status)}</span>
            </div>
            <div class="mb-link-title">${esc(lk.title)}</div>
            <div class="mb-link-metric">${esc(lk.metric)}</div>
            <div class="mb-link-impact">➔ ${esc(lk.impact)}</div>
          </div>`;
      })
      .join("");

    const allocBarHtml = buckets
      .map((b) => `<div style="width:${Number(b.pct) || 0}%;background:${toneColor(b.tone)}" title="${esc(b.label)}: ${esc(b.pct)}%"></div>`)
      .join("");

    const allocTilesHtml = buckets
      .map(
        (b) => `
          <div class="mb-alloc-item">
            <span>${esc(b.label)}</span>
            <span class="mb-alloc-pct" style="color:${toneColor(b.tone)}">${esc(b.pct)}%</span>
          </div>`
      )
      .join("");

    const erpHtml =
      val.erp_pct != null
        ? `<div class="mb-erp-bar">
             <span>P/E VN: <b>${esc(val.vni_pe)}x</b> (EY ${esc(val.earnings_yield_pct)}%)</span>
             <span>·</span>
             <span>Gửi 12T: <b>${esc(val.deposit_12m_pct)}%</b></span>
             <span>·</span>
             <span>ERP: <b style="color:${val.erp_pct >= 2 ? "var(--good,#10b981)" : val.erp_pct < 1.5 ? "var(--bad,#f43f5e)" : "var(--warn,#f59e0b)"}">${val.erp_pct >= 0 ? "+" : ""}${esc(val.erp_pct)}%</b></span>
             <span>·</span>
             <span>Vay BĐS: <b>~${esc(val.bds_float_rate_pct)}%</b></span>
           </div>`
        : "";

    const winnersHtml = (reg.sector_winners || []).map((x) => `<li>${esc(x)}</li>`).join("");
    const losersHtml = (reg.sector_losers || []).map((x) => `<li>${esc(x)}</li>`).join("");

    const scenHtml = scenarios
      .map((sc) => {
        const c = toneColor(sc.tone);
        const bg = toneBg(sc.tone);
        return `
          <div class="mb-scen" style="border-left:3px solid ${c}">
            <div class="mb-scen-head">
              <span>${esc(sc.name)}</span>
              <span class="mb-scen-prob" style="background:${bg};color:${c}">XS ${esc(sc.prob_pct)}%</span>
            </div>
            <div class="mb-scen-body">${esc(sc.summary)}</div>
            <div class="mb-scen-trig"><b>Điều kiện kích hoạt:</b> ${esc(sc.trigger)}</div>
            <div class="mb-scen-trig" style="color:${c}"><b>Hành động CIO:</b> ${esc(sc.action)}</div>
          </div>`;
      })
      .join("");

    const auditRowsHtml = (audit.checks || [])
      .map((ck) => {
        const badge = ck.triggered
          ? `<span style="color:var(--warn,#f59e0b);font-weight:700">🛡️ Đang bảo vệ</span>`
          : `<span style="color:var(--good,#10b981);font-weight:700">✅ Đạt chuẩn</span>`;
        return `
          <div class="mb-audit-row">
            <div style="display:flex;justify-content:space-between;gap:8px;margin-bottom:3px">
              <b>${esc(ck.name)}</b>${badge}
            </div>
            <div style="color:var(--text-muted,#94a3b8)">${esc(ck.detail)}</div>
          </div>`;
      })
      .join("");

    // v2.0 Right-Hemisphere Human-Like Reasoning blocks
    const ll = brain.leading_vs_lagging || null;
    const analogs = brain.historical_analogs || [];
    const debate = brain.bull_bear_debate || null;
    const scorecard = brain.prediction_scorecard || null;
    const exp = brain.derivatives_expiry || null;
    const train = brain.training_report || null;
    const bridge = brain.sector_bridge || null;
    const swan = brain.black_swan_radar || null;

    const trainHtml = train && train.trained
      ? `<div class="mb-box" style="margin-top:14px;border-top:2px solid var(--accent,#38bdf8)">
           <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px">
             <div class="mb-subhead" style="margin:0">🎓 Huấn Luyện Walk-Forward Lịch Sử VN-Index (${esc(train.period)})</div>
             <button type="button" class="mb-btn-mini" id="btn-mb-retrain">🔄 Huấn luyện lại Bộ Não</button>
           </div>
           <div class="mb-train-kpis" id="mb-train-kpis">
             <div class="mb-kpi-tile">
               <div class="mb-kpi-lbl">Phiên đã học</div>
               <div class="mb-kpi-val" style="color:var(--accent,#38bdf8)">${esc(train.sessions_trained)} phiên</div>
             </div>
             <div class="mb-kpi-tile">
               <div class="mb-kpi-lbl">Độ chính xác / Tránh bão</div>
               <div class="mb-kpi-val" style="color:var(--good,#10b981)">${esc(train.overall_accuracy_pct)}% · ${esc(train.defensive_hit_rate_pct)}%</div>
             </div>
             <div class="mb-kpi-tile">
               <div class="mb-kpi-lbl">Hiệu suất CIO vs Buy&amp;Hold</div>
               <div class="mb-kpi-val" style="color:${train.alpha_vs_bh_pct >= 0 ? "var(--good,#10b981)" : "var(--warn,#f59e0b)"}">${train.cio_brain_return_pct >= 0 ? "+" : ""}${esc(train.cio_brain_return_pct)}% (${train.alpha_vs_bh_pct >= 0 ? "+" : ""}${esc(train.alpha_vs_bh_pct)}%)</div>
             </div>
             <div class="mb-kpi-tile">
               <div class="mb-kpi-lbl">Max Drawdown (Cứu NAV)</div>
               <div class="mb-kpi-val" style="color:var(--good,#10b981)">${esc(train.cio_brain_max_dd_pct)}% vs ${esc(train.buy_hold_max_dd_pct)}%</div>
             </div>
           </div>
           <div id="mb-train-summary" style="font-size:11.9px;line-height:1.5;color:var(--text-muted,#cbd5e1)">${esc(train.summary)}</div>
           <div style="margin-top:6px;font-size:11.4px;color:var(--accent,#38bdf8)">
             🤖 <b>Vòng lặp Tự học hàng ngày:</b> Tự chạy ngầm lúc <b>${esc(train.auto_learn_schedule || "18:00 T2–T6")}</b> &amp; tự nạp trọng số tối ưu cho phiên kế tiếp.${(train.learning_journal || []).length ? ` (Gần nhất: ${esc(train.learning_journal[0].ran_at_vn)})` : ""}
           </div>
         </div>`
      : "";

    const renderBridgeCol = (title, items, color) => `
      <div class="mb-sec-col" style="border-top:2px solid ${color}">
        <b style="color:${color}">${esc(title)}</b>
        ${items && items.length
          ? `<ul>${items.map((x) => `<li><b>${esc(x.name)}</b> (${esc(x.flow_score)}đ · ${x.avg_pct_1d >= 0 ? "+" : ""}${esc(x.avg_pct_1d)}% · ${esc((x.tickers || []).join(", "))}) — <span style="color:var(--text-muted,#94a3b8)">${esc(x.verdict)}</span></li>`).join("")}</ul>`
          : `<div style="margin-top:5px;color:var(--text-muted,#94a3b8)">Chưa có nhóm ngành rơi vào vùng này hôm nay.</div>`}
      </div>`;

    const bridgeHtml = bridge && bridge.available
      ? `<div class="mb-box" style="margin-top:14px">
           <div class="mb-subhead" style="margin-top:0">🎯 Cầu Nối Thực Chiến: Chế Độ Vĩ Mô × Radar Dòng Tiền 10 Ngành</div>
           <div style="font-size:12.2px;font-weight:700;color:var(--text-main,#f8fafc);margin-bottom:4px">${esc(bridge.summary)}</div>
           <div class="mb-bridge-grid">
             ${renderBridgeCol("💎 Hội tụ (Thiên thời + Tiền vào)", bridge.convergence_leaders, "var(--good,#10b981)")}
             ${renderBridgeCol("⚠️ Ngành Bẫy (Lệch pha)", bridge.macro_traps, "var(--warn,#f59e0b)")}
             ${renderBridgeCol("🛡️ Áp lực Kép (Tránh)", bridge.double_avoid, "var(--bad,#f43f5e)")}
           </div>
         </div>`
      : "";

    const swanHtml = swan
      ? `<div class="mb-box" style="margin-top:14px">
           <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px">
             <div class="mb-subhead" style="margin:0">🌍 Radar Thiên Nga Đen &amp; Xúc Tác Tin Nóng (Quét ${esc(swan.articles_scanned)} bản tin)</div>
             <span class="mb-badge" style="background:${toneBg(swan.mood_tone)};color:${toneColor(swan.mood_tone)};border-color:${toneColor(swan.mood_tone)}">${esc(swan.mood)}</span>
           </div>
           ${(swan.catalysts || []).length
             ? `<div class="mb-audit-grid">${swan.catalysts.map((c) => `
                 <div class="mb-audit-row" style="border-left:3px solid ${toneColor(c.tone)}">
                   <b>${esc(c.label)} (${esc(c.count)} tin)</b>
                   <div style="color:var(--text-main,#e2e8f0);margin:2px 0">“${esc(c.sample_headline)}”</div>
                   <div style="color:var(--text-muted,#94a3b8)">➔ ${esc(c.impact)}</div>
                 </div>`).join("")}</div>`
             : `<div style="font-size:12px;color:var(--text-muted,#94a3b8)">Không ghi nhận chủ đề cú sốc mới bất thường trên dòng tin vĩ mô hôm nay.</div>`}
         </div>`
      : "";

    const simHtml = `
      <div class="mb-box" style="margin-top:14px;border-top:2px solid var(--warn,#f59e0b)">
        <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px">
          <div class="mb-subhead" style="margin:0">🎛️ Giả Lập Cú Sốc “Nếu… Thì…” (Stress-Test Trước Đêm FOMC / CPI)</div>
          <div style="display:flex;flex-wrap:wrap;gap:6px">
            <button type="button" class="mb-btn-mini" data-sim-preset="shock">🔥 Sốc Lạm phát</button>
            <button type="button" class="mb-btn-mini" data-sim-preset="pivot">🌱 Fed Cắt lãi</button>
            <button type="button" class="mb-btn-mini" data-sim-preset="fx">🚨 Bão Tỷ giá</button>
            <button type="button" class="mb-btn-mini" id="btn-mb-sim-run" style="background:rgba(16,185,129,.18);border-color:rgba(16,185,129,.4)">▶ Chạy Giả lập</button>
          </div>
        </div>
        <div class="mb-sim-controls">
          <div class="mb-sim-fld">US10Y: <b id="sim-val-y10">4.90%</b><input type="range" id="sim-y10" min="3.2" max="5.8" step="0.1" value="4.9" /></div>
          <div class="mb-sim-fld">DXY: <b id="sim-val-dxy">105.5</b><input type="range" id="sim-dxy" min="95" max="112" step="0.5" value="105.5" /></div>
          <div class="mb-sim-fld">Core PCE: <b id="sim-val-pce">3.20%</b><input type="range" id="sim-pce" min="1.8" max="4.5" step="0.1" value="3.2" /></div>
          <div class="mb-sim-fld">% Trần SBV: <b id="sim-val-fx">97.5%</b><input type="range" id="sim-fx" min="94.0" max="100.0" step="0.2" value="97.5" /></div>
        </div>
        <div id="mb-sim-output" style="font-size:12px;color:var(--text-muted,#cbd5e1);padding:8px 10px;border-radius:8px;background:rgba(148,163,184,.05)">
          Chọn 1 kịch bản nhanh ở trên hoặc kéo thanh trượt rồi bấm <b>Chạy Giả lập</b> để xem Bộ Não đổi Chế độ &amp; Trần Cổ phiếu tức thì.
        </div>
      </div>`;

    const expiryHtml = exp
      ? `<div class="mb-box" style="margin-top:14px;border-left:3px solid ${toneColor(exp.window_tone)}">
           <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px">
             <div class="mb-subhead" style="margin:0">📅 Radar Tuần Đáo Hạn Phái Sinh VN30F1M (Chống Nhiễu ATC)</div>
             <span class="mb-badge" style="background:${toneBg(exp.window_tone)};color:${toneColor(exp.window_tone)};border-color:${toneColor(exp.window_tone)}">${esc(exp.window_label)}</span>
           </div>
           <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px;font-size:12.2px">
             <span style="font-weight:700;color:${toneColor(exp.bias_tone)}">${esc(exp.bias_label)}</span>
             <span style="font-family:'JetBrains Mono',monospace;font-size:11.6px;color:var(--text-muted,#94a3b8)">
               ${exp.vn30f_close != null ? `VN30F1M: <b>${esc(exp.vn30f_close)}</b>` : ""}
               ${exp.vn30_spot != null ? ` · VN30: <b>${esc(exp.vn30_spot)}</b>` : ""}
               ${exp.basis != null ? ` · Basis: <b>${exp.basis >= 0 ? "+" : ""}${esc(exp.basis)}đ</b>` : ""}
               ${exp.vol_ratio != null ? ` · Vol: <b>${esc(exp.vol_ratio)}x</b>` : ""}
             </span>
           </div>
           <div class="mb-alloc-bar" style="height:10px;margin:6px 0 9px">
             <div style="width:${Number(exp.pull_up_prob_pct) || 50}%;background:var(--good,#10b981)" title="XS Kéo: ${esc(exp.pull_up_prob_pct)}%"></div>
             <div style="width:${Number(exp.push_down_prob_pct) || 50}%;background:var(--bad,#f43f5e)" title="XS Đạp: ${esc(exp.push_down_prob_pct)}%"></div>
           </div>
           <ul style="margin:0 0 8px 16px;padding:0;font-size:11.9px;line-height:1.5;color:var(--text-muted,#cbd5e1)">
             ${(exp.drivers || []).map((d) => `<li>${esc(d)}</li>`).join("")}
           </ul>
           <div style="font-size:12px;line-height:1.48;padding:8px 10px;border-radius:8px;background:rgba(245,158,11,.10);color:var(--text-main,#f8fafc)">
             <b>🛡️ Kỷ luật Tuần Đáo Hạn:</b> ${esc(exp.action_rule)}
           </div>
         </div>`
      : "";

    const llHtml = ll
      ? `<div class="mb-box">
           <div class="mb-subhead" style="margin-top:0">📡 Chỉ báo Đi trước (2–6 Tuần) vs Xác nhận Quá khứ</div>
           <div class="mb-ll-bars">
             <div class="mb-ll-card" style="border-top:2px solid ${toneColor(ll.leading_score >= 55 ? "good" : ll.leading_score < 45 ? "bad" : "warn")}">
               <div style="font-size:11px;font-weight:700;color:var(--text-muted,#94a3b8)">ĐI TRƯỚC (LEADING · US10Y, DXY, NGOẠI)</div>
               <div class="mb-ll-num" style="color:${toneColor(ll.leading_score >= 55 ? "good" : ll.leading_score < 45 ? "bad" : "warn")}">${esc(ll.leading_score)}/100</div>
             </div>
             <div class="mb-ll-card" style="border-top:2px solid ${toneColor(ll.lagging_score >= 55 ? "good" : ll.lagging_score < 45 ? "bad" : "warn")}">
               <div style="font-size:11px;font-weight:700;color:var(--text-muted,#94a3b8)">QUÁ KHỨ (LAGGING · PCE, PMI, VIỆC LÀM)</div>
               <div class="mb-ll-num" style="color:${toneColor(ll.lagging_score >= 55 ? "good" : ll.lagging_score < 45 ? "bad" : "warn")}">${esc(ll.lagging_score)}/100</div>
             </div>
           </div>
           <div style="font-size:12.2px;font-weight:700;color:${toneColor(ll.signal_tone)};margin-bottom:4px">${esc(ll.signal_label)}</div>
           <div style="font-size:11.9px;line-height:1.5;color:var(--text-muted,#cbd5e1)">${esc(ll.summary)}</div>
         </div>`
      : "";

    const analogsHtml = analogs.length
      ? `<div class="mb-box">
           <div class="mb-subhead" style="margin-top:0">🕰️ Kho Ký ức Lịch sử VN-Index (Giai đoạn Giống Hôm nay Nhất)</div>
           ${analogs
             .map(
               (a) => `
               <div class="mb-analog" style="border-left:3px solid var(--accent,#38bdf8)">
                 <div style="display:flex;justify-content:space-between;gap:8px;margin-bottom:4px">
                   <b>${esc(a.period)} · ${esc(a.title)}</b>
                   <span style="font-family:'JetBrains Mono',monospace;font-weight:800;color:var(--accent,#38bdf8)">Giống ${esc(a.similarity_pct)}%</span>
                 </div>
                 <div style="color:var(--text-muted,#cbd5e1)">
                   • <b>Diễn biến VNI:</b> ${esc(a.vni_drawdown)} (${esc(a.bottom_time)})<br/>
                   • <b>Ngành hồi mạnh:</b> ${esc(a.winning_sectors)}<br/>
                   • <b>Bài học CIO:</b> ${esc(a.lesson)}
                 </div>
               </div>`
             )
             .join("")}
         </div>`
      : "";

    const debateHtml = debate
      ? `<div class="mb-box" style="margin-top:14px">
           <div class="mb-subhead" style="margin-top:0">⚖️ Tòa án Tự Phản biện (Bull vs Bear · Devil's Advocate)</div>
           <div style="font-size:12.5px;font-weight:700;color:var(--text-main,#f8fafc);margin-bottom:6px">${esc(debate.verdict)}</div>
           <div class="mb-debate-cols">
             <div class="mb-debate-col" style="border-top:2px solid var(--good,#10b981)">
               <b style="color:var(--good,#10b981)">🐂 Phe Bò cãi gì? (Lý do Tích cực)</b>
               <ul>${(debate.bull_points || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
             </div>
             <div class="mb-debate-col" style="border-top:2px solid var(--bad,#f43f5e)">
               <b style="color:var(--bad,#f43f5e)">🐻 Phe Gấu cãi gì? (Lý do Rủi ro)</b>
               <ul>${(debate.bear_points || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
             </div>
           </div>
           <div style="font-size:12px;line-height:1.5;margin-top:6px;padding:8px 11px;border-radius:8px;background:rgba(56,189,248,.08)">
             <b>🔑 Biến số quyết định tuần này:</b> ${esc(debate.deciding_factor)}<br/>
             <b>🔄 Điều kiện Phản biện (khi nào luận điểm này SAI):</b> ${esc(debate.invalidation_rule)}
           </div>
         </div>`
      : "";

    const scorecardHtml = scorecard
      ? `<details class="mb-audit-det">
           <summary>📊 Sổ Tự Chấm Điểm Phán Đoán CIO (${scorecard.accuracy_pct != null ? `Chuẩn ${esc(scorecard.accuracy_pct)}%` : `Đã ghi ${esc(scorecard.total_logged)} phiên`})</summary>
           <div style="font-size:12px;color:var(--text-muted,#cbd5e1);margin-top:8px">${esc(scorecard.summary)}</div>
           ${(scorecard.recent_log || [])
             .map(
               (r) => `<div class="mb-score-row">
                 <span>${esc(r.date_vn)} · ${esc(r.regime_short)} (Trần CP ${esc(r.eq_cap)}%)</span>
                 <span>VNI ${esc(r.vni)} · <b>${esc(r.status)}</b></span>
               </div>`
             )
             .join("")}
         </details>`
      : "";

    const shiftHtml = shift.banner
      ? `<div style="margin-top:6px;font-size:12px;font-weight:700;color:${shift.shifted ? "var(--warn,#f59e0b)" : "var(--text-muted,#94a3b8)"}">${esc(shift.banner)}</div>`
      : "";

    mount.innerHTML = `
      <section class="mb-panel" id="sec-macro-brain">
        <div class="mb-head">
          <div>
            <div class="mb-eyebrow">BỘ NÃO SUY LUẬN VĨ MÔ HIỆN ĐẠI · TỰ KIỂM TRA MÂU THUẪN (CIO BRAIN v${esc(brain.version || "1.1")})</div>
            <h2 class="mb-title">
              <span>🧠 Chế độ Vĩ mô:</span>
              <span class="mb-badge" style="background:${regBg};color:${regColor};border-color:${regColor}">${esc(reg.label)} · Tin cậy ${esc(reg.confidence_pct)}%</span>
            </h2>
            ${shiftHtml}
          </div>
          <div class="mb-badge" style="background:rgba(16,185,129,.12);color:var(--good,#10b981);border-color:rgba(16,185,129,.3)">
            ${esc(audit.badge_text || "✅ 8/8 Quy tắc Chống Mâu Thuẫn ĐẠT")}
          </div>
        </div>

        <div class="mb-thesis" style="border-left-color:${regColor}">
          <b>Luận điểm CIO:</b> ${esc(reg.headline)}<br/>
          <span style="color:var(--text-muted,#cbd5e1)">${esc(reg.cio_thesis)}</span>
        </div>

        ${overridesHtml}

        <div class="mb-subhead">🔗 Cầu Truyền Dẫn Nhân Quả 5 Nấc (Mỹ / Fed ➔ DXY &amp; US10Y ➔ Tỷ giá SBV ➔ Lãi suất VN ➔ VN-Index)</div>
        <div class="mb-chain">${chainHtml}</div>

        <div class="mb-grid2">
          <div class="mb-box">
            <div class="mb-subhead" style="margin-top:0">💼 Phân Bổ Tài Sản 4 Kênh Chuẩn Chế Độ (Trần CP tối đa: ${esc(alloc.max_equity_pct)}%)</div>
            <div class="mb-alloc-bar">${allocBarHtml}</div>
            <div class="mb-alloc-grid">${allocTilesHtml}</div>
            ${erpHtml}
            <div class="mb-sectors">
              <div class="mb-sec-col" style="border-top:2px solid var(--good,#10b981)">
                <b style="color:var(--good,#10b981)">✅ Nhóm Hưởng lợi / Ưu tiên</b>
                <ul>${winnersHtml}</ul>
              </div>
              <div class="mb-sec-col" style="border-top:2px solid var(--bad,#f43f5e)">
                <b style="color:var(--bad,#f43f5e)">⛔ Nhóm Chịu áp lực / Tránh</b>
                <ul>${losersHtml}</ul>
              </div>
            </div>
          </div>

          <div class="mb-box">
            <div class="mb-subhead" style="margin-top:0">🎯 3 Kịch Bản Xác Suất 30–90 Ngày &amp; Điều Kiện Đảo Chiều (Flip Triggers)</div>
            <div class="mb-scen-list">${scenHtml}</div>
          </div>
        </div>

        ${expiryHtml}

        ${trainHtml}

        ${bridgeHtml}

        ${swanHtml}

        <div class="mb-box" id="mb-gemini-box" style="margin-top:14px;border-top:2px solid #a855f7">
          <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px">
            <div class="mb-subhead" style="margin:0;color:#c084fc">✨ Bán Cầu Phải Mở — Tư Duy Tự Do Gemini AI (Khóa Kỷ Luật Bán Cầu Trái)</div>
            <span id="mb-gem-meta" style="font-size:11.5px;color:var(--text-muted,#94a3b8)">Đang kiểm tra trạng thái Gemini AI...</span>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px">
            <input type="text" id="mb-gem-question" maxlength="320" placeholder="Hỏi Bộ Não AI bất kỳ kịch bản nào (VD: Mỹ đánh thuế VN thì ngành nào sống sót?)"
              style="flex:1;min-width:220px;padding:8px 12px;border-radius:9px;border:1px solid var(--border,rgba(148,163,184,.25));background:rgba(15,23,42,.35);color:var(--text-main,#f8fafc);font-size:12.5px" />
            <button type="button" class="mb-btn-mini" id="btn-mb-gem-think" style="background:rgba(168,85,247,.20);border-color:rgba(168,85,247,.45)">🧠 Suy luận AI ngay</button>
          </div>
          <div id="mb-gem-output" style="font-size:12.3px;line-height:1.55;color:var(--text-muted,#cbd5e1)"></div>
        </div>

        ${simHtml}

        <div class="mb-v2-grid">
          ${llHtml}
          ${analogsHtml}
        </div>

        ${debateHtml}

        <details class="mb-audit-det">
          <summary>🛡️ Xem chi tiết ${esc(audit.total_rules || 8)} Quy tắc Tự kiểm tra Chống Mâu Thuẫn (Paradox Audit — ${esc(audit.passed_rules)}/${esc(audit.total_rules)} ĐẠT)</summary>
          <div class="mb-audit-grid">${auditRowsHtml}</div>
        </details>

        ${scorecardHtml}
      </section>
    `;

    // Bind interactive v3.0 handlers (Retrain & Stress-Test Simulator)
    const btnRetrain = document.getElementById("btn-mb-retrain");
    if (btnRetrain) {
      btnRetrain.onclick = async () => {
        btnRetrain.disabled = true;
        btnRetrain.textContent = "⏳ Đang huấn luyện...";
        try {
          const r = await fetch("/api/macro-brain/train", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: "{}",
          });
          const res = await r.json();
          const sumEl = document.getElementById("mb-train-summary");
          if (sumEl && res && res.summary) sumEl.textContent = "✅ " + res.summary;
          btnRetrain.textContent = "✅ Đã huấn luyện xong";
        } catch (_e) {
          btnRetrain.textContent = "⚠️ Thử lại";
        } finally {
          btnRetrain.disabled = false;
        }
      };
    }

    const bindRange = (id, lblId, suffix) => {
      const el = document.getElementById(id);
      const lb = document.getElementById(lblId);
      if (el && lb) {
        el.oninput = () => { lb.textContent = Number(el.value).toFixed(suffix === "" ? 1 : 2) + suffix; };
      }
    };
    bindRange("sim-y10", "sim-val-y10", "%");
    bindRange("sim-dxy", "sim-val-dxy", "");
    bindRange("sim-pce", "sim-val-pce", "%");
    bindRange("sim-fx", "sim-val-fx", "%");

    const runSim = async () => {
      const out = document.getElementById("mb-sim-output");
      if (!out) return;
      out.textContent = "⏳ Bộ Não v3.0 đang chạy giả lập cú sốc...";
      try {
        const body = {
          us10y: Number(document.getElementById("sim-y10")?.value || 4.9),
          dxy: Number(document.getElementById("sim-dxy")?.value || 105.5),
          core_pce: Number(document.getElementById("sim-pce")?.value || 3.2),
          fx_ceiling_ratio: Number(document.getElementById("sim-fx")?.value || 97.5),
        };
        const r = await fetch("/api/macro-brain/simulate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        const res = await r.json();
        if (res && res.regime) {
          const bks = (res.allocation?.buckets || []).map((b) => `${esc(b.label)}: <b>${esc(b.pct)}%</b>`).join(" · ");
          out.innerHTML = `
            <div style="font-weight:800;color:${toneColor(res.regime.tone)};margin-bottom:4px">
              Kết quả Giả lập: ${esc(res.regime.label)} · Trần Cổ phiếu: ${esc(res.allocation?.max_equity_pct)}% (Điểm ${esc(res.total_score)}/100 · Dài hạn ${esc(res.cycle_score)} · Ngắn hạn ${esc(res.pulse_score)})
            </div>
            <div>${bks}</div>
            <div style="margin-top:4px;color:var(--text-main,#e2e8f0)">${esc(res.regime.headline)}</div>`;
        }
      } catch (_e) {
        out.textContent = "⚠️ Không thể chạy giả lập lúc này.";
      }
    };

    const btnSim = document.getElementById("btn-mb-sim-run");
    if (btnSim) btnSim.onclick = runSim;

    // Bind Open-World Gemini AI Right-Hemisphere panel
    const renderGemResult = (res) => {
      const out = document.getElementById("mb-gem-output");
      const metaEl = document.getElementById("mb-gem-meta");
      if (!out) return;
      if (!res || !res.available) {
        if (metaEl) metaEl.textContent = res && res.configured ? "Đã cài Key · Chưa chạy phân tích" : "Chưa cài API Key";
        out.innerHTML = res && res.configured
          ? `Đã sẵn sàng Gemini AI! Bấm <b>🧠 Suy luận AI ngay</b> (cần mở khóa 🔒 Admin) để Bộ Não phân tích chuyên sâu không giới hạn.`
          : `Mở khóa <b>🔒 Admin</b> ở góc trên → dán <b>Gemini API Key</b> để kích hoạt Bán cầu Phải Mở (tư duy linh hoạt mọi kịch bản &amp; thiên nga đen).`;
        return;
      }
      if (metaEl) {
        metaEl.textContent = `Model: ${res.model || "gemini"} · ${res.generated_at_vn || ""}${res.from_cache ? " (Cache)" : ""} · Khóa trần CP ≤ ${res.guardrail_max_equity_pct}%`;
      }
      const risks = (res.hidden_risks || []).map((x) => `<li>${esc(x)}</li>`).join("");
      const opps = (res.hidden_opportunities || []).map((x) => `<li>${esc(x)}</li>`).join("");
      out.innerHTML = `
        ${res.custom_question ? `<div style="margin-bottom:6px;font-size:12px;color:#c084fc"><b>Câu hỏi chủ quỹ:</b> ${esc(res.custom_question)}</div>` : ""}
        <div style="padding:10px 12px;border-radius:9px;background:rgba(168,85,247,.09);border-left:3px solid #a855f7;color:var(--text-main,#f8fafc);margin-bottom:9px">
          <b>Luận điểm CIO AI:</b> ${esc(res.executive_thesis)}
        </div>
        <div class="mb-debate-cols">
          <div class="mb-debate-col" style="border-top:2px solid var(--bad,#f43f5e)">
            <b style="color:var(--bad,#f43f5e)">⚠️ Rủi ro ẩn / Thiên nga đen</b>
            <ul>${risks}</ul>
          </div>
          <div class="mb-debate-col" style="border-top:2px solid var(--good,#10b981)">
            <b style="color:var(--good,#10b981)">💎 Cơ hội ngầm / Bất đối xứng</b>
            <ul>${opps}</ul>
          </div>
        </div>
        <div style="margin-top:8px;padding:8px 10px;border-radius:8px;background:rgba(148,163,184,.06)">
          <div><b>🔄 Góc nhìn ngược đám đông:</b> ${esc(res.contrarian_view)}</div>
          <div style="margin-top:4px;color:var(--accent,#38bdf8)"><b>🎯 Kế hoạch 7 ngày tới:</b> ${esc(res.action_plan_7d)}</div>
        </div>`;
    };

    fetch("/api/macro-brain/ai-latest", { cache: "no-store" })
      .then((r) => r.json())
      .then(renderGemResult)
      .catch(() => {});

    const btnGem = document.getElementById("btn-mb-gem-think");
    if (btnGem) {
      btnGem.onclick = async () => {
        const out = document.getElementById("mb-gem-output");
        const q = document.getElementById("mb-gem-question")?.value.trim() || "";
        btnGem.disabled = true;
        btnGem.textContent = "⏳ AI đang suy luận...";
        if (out) out.textContent = "⏳ Gemini AI đang đọc toàn bộ vĩ mô, dòng tiền & tin nóng để suy luận...";
        try {
          const r = await fetch("/api/macro-brain/ai-think", {
            method: "POST",
            headers: { "Content-Type": "application/json", ...(window.VimoAdmin ? window.VimoAdmin.authHeaders() : {}) },
            body: JSON.stringify({ question: q, force: true }),
          });
          const res = await r.json();
          if (r.status === 401 && window.VimoAdmin) {
            window.VimoAdmin.openModal("🔒 Nhập Mã PIN Admin để gọi Gemini AI suy luận (bảo vệ quota API Key của bạn).");
            if (out) out.textContent = "🔒 Cần mở khóa Admin để kích hoạt suy luận Gemini AI.";
            return;
          }
          if (!r.ok) throw new Error(res.error || `HTTP ${r.status}`);
          renderGemResult(res);
        } catch (e) {
          if (out) out.textContent = `⚠️ ${e.message || "Lỗi gọi Gemini AI"}`;
        } finally {
          btnGem.disabled = false;
          btnGem.textContent = "🧠 Suy luận AI ngay";
        }
      };
    }
    mount.querySelectorAll("[data-sim-preset]").forEach((btn) => {
      btn.onclick = () => {
        const mode = btn.getAttribute("data-sim-preset");
        const setVal = (id, lblId, val, sfx) => {
          const el = document.getElementById(id);
          const lb = document.getElementById(lblId);
          if (el) el.value = val;
          if (lb) lb.textContent = Number(val).toFixed(sfx === "" ? 1 : 2) + sfx;
        };
        if (mode === "shock") {
          setVal("sim-y10", "sim-val-y10", 5.3, "%");
          setVal("sim-dxy", "sim-val-dxy", 108.5, "");
          setVal("sim-pce", "sim-val-pce", 3.6, "%");
          setVal("sim-fx", "sim-val-fx", 99.6, "%");
        } else if (mode === "pivot") {
          setVal("sim-y10", "sim-val-y10", 3.8, "%");
          setVal("sim-dxy", "sim-val-dxy", 99.0, "");
          setVal("sim-pce", "sim-val-pce", 2.3, "%");
          setVal("sim-fx", "sim-val-fx", 96.0, "%");
        } else if (mode === "fx") {
          setVal("sim-y10", "sim-val-y10", 5.0, "%");
          setVal("sim-dxy", "sim-val-dxy", 107.0, "");
          setVal("sim-pce", "sim-val-pce", 3.1, "%");
          setVal("sim-fx", "sim-val-fx", 99.8, "%");
        }
        runSim();
      };
    });
  }

  window.VimoMacroBrain = {
    render: renderMacroBrain,
  };
})();
