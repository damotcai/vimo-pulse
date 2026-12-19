/**
 * static/macro_brain_module.js — Bộ Não Suy Luận Vĩ Mô (Institutional Calm UI · v46)
 * ===================================================================================
 * Minimalist, calm, high-signal layout:
 *   - Neutral slate surfaces & hairline borders (NO rainbow borders / neon overload).
 *   - Only 3 semantic colors (soft green / soft red / soft amber) reserved strictly for verdicts & numbers.
 *   - Progressive disclosure:
 *       Tier 1 (Always visible): Regime Header + CIO Thesis + Allocation & 3 Scenarios (+ Expiry Banner if active)
 *       Tier 2 (Compact): Unified Gemini AI Macro & Named-Stock Analyzer
 *       Tier 3 (Clean 4-Tab Deep Dive): Truyền dẫn 5 Nấc | Ngành & Tin nóng | Đi trước & Lịch sử | Phản biện & Kiểm tra
 */
(function () {
  "use strict";

  let activeDeepTab = "chain";

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function toneColor(tone) {
    if (tone === "good") return "var(--good, #22c55e)";
    if (tone === "bad") return "var(--bad, #ef4444)";
    if (tone === "warn") return "var(--warn, #eab308)";
    if (tone === "accent") return "var(--accent, #60a5fa)";
    return "var(--text-muted, #94a3b8)";
  }

  function toneBg(tone) {
    if (tone === "good") return "rgba(34,197,94,0.10)";
    if (tone === "bad") return "rgba(239,68,68,0.10)";
    if (tone === "warn") return "rgba(234,179,8,0.10)";
    if (tone === "accent") return "rgba(96,165,250,0.10)";
    return "rgba(148,163,184,0.08)";
  }

  function injectStyles() {
    let style = document.getElementById("macro-brain-styles");
    const css = `
      .mb-panel{background:var(--bg-panel,rgba(15,23,42,.72));border:1px solid var(--border,rgba(148,163,184,.16));border-radius:14px;padding:18px 20px;margin-top:16px}
      .mb-head{display:flex;flex-wrap:wrap;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:12px;padding-bottom:12px;border-bottom:1px solid var(--border,rgba(148,163,184,.14))}
      .mb-eyebrow{font-size:10.5px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--text-muted,#94a3b8);margin-bottom:4px}
      .mb-title{font-size:17px;font-weight:800;margin:0;color:var(--text-main,#f8fafc);display:flex;align-items:center;gap:8px;flex-wrap:wrap}
      .mb-badge{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:700;border:1px solid var(--border,rgba(148,163,184,.20))}
      .mb-meta-line{margin-top:6px;font-size:11.8px;color:var(--text-muted,#94a3b8);display:flex;flex-wrap:wrap;gap:8px;align-items:center}
      .mb-thesis{font-size:13.2px;line-height:1.6;color:var(--text-main,#e2e8f0);background:rgba(148,163,184,.05);border:1px solid var(--border,rgba(148,163,184,.14));padding:12px 14px;border-radius:10px;margin-bottom:12px}
      .mb-overrides{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}
      .mb-ov-chip{font-size:11.2px;font-weight:600;padding:3px 9px;border-radius:999px;background:rgba(148,163,184,.09);color:var(--text-main,#cbd5e1);border:1px solid var(--border,rgba(148,163,184,.20))}
      .mb-subhead{font-size:11.5px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--text-muted,#94a3b8);margin:0 0 9px}
      .mb-grid2{display:grid;grid-template-columns:1fr 1.2fr;gap:14px;margin-top:12px}
      @media(max-width:960px){.mb-grid2{grid-template-columns:1fr}}
      .mb-box{background:rgba(148,163,184,.035);border:1px solid var(--border,rgba(148,163,184,.14));border-radius:11px;padding:13px 14px}
      .mb-alloc-bar{display:flex;height:8px;border-radius:999px;overflow:hidden;margin:8px 0 11px;background:rgba(148,163,184,.14)}
      .mb-alloc-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}
      .mb-alloc-item{display:flex;align-items:center;justify-content:space-between;padding:7px 10px;border-radius:8px;background:rgba(148,163,184,.05);font-size:12px;color:var(--text-main,#e2e8f0)}
      .mb-alloc-pct{font-family:"JetBrains Mono",monospace;font-size:13.5px;font-weight:800}
      .mb-sectors{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px;font-size:11.8px}
      @media(max-width:560px){.mb-sectors{grid-template-columns:1fr}}
      .mb-sec-col{padding:9px 10px;border-radius:8px;background:rgba(148,163,184,.04);border:1px solid var(--border,rgba(148,163,184,.12))}
      .mb-sec-col ul{margin:5px 0 0 15px;padding:0;line-height:1.5;color:var(--text-muted,#cbd5e1)}
      .mb-scen-list{display:flex;flex-direction:column;gap:8px}
      .mb-scen{padding:9px 11px;border-radius:9px;background:rgba(148,163,184,.04);border:1px solid var(--border,rgba(148,163,184,.13))}
      .mb-scen-head{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:3px;font-size:12.6px;font-weight:700;color:var(--text-main,#f1f5f9)}
      .mb-scen-prob{font-family:"JetBrains Mono",monospace;font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px}
      .mb-scen-body{font-size:11.9px;line-height:1.46;color:var(--text-muted,#94a3b8)}
      .mb-scen-trig{font-size:11.5px;margin-top:4px;color:var(--text-main,#cbd5e1)}
      .mb-erp-bar{display:flex;flex-wrap:wrap;gap:8px;margin-top:9px;padding:7px 10px;border-radius:8px;background:rgba(148,163,184,.06);font-size:11.4px;font-family:"JetBrains Mono",monospace;color:var(--text-muted,#cbd5e1)}
      .mb-tabs-bar{display:flex;flex-wrap:wrap;gap:6px;margin-top:14px;padding-top:12px;border-top:1px solid var(--border,rgba(148,163,184,.14))}
      .mb-tab-btn{padding:6px 12px;border-radius:8px;border:1px solid var(--border,rgba(148,163,184,.18));background:transparent;color:var(--text-muted,#94a3b8);font-size:12px;font-weight:700;cursor:pointer;transition:all .15s}
      .mb-tab-btn:hover{color:var(--text-main,#f8fafc);background:rgba(148,163,184,.08)}
      .mb-tab-btn.active{background:rgba(96,165,250,.14);border-color:rgba(96,165,250,.40);color:var(--text-main,#f8fafc)}
      .mb-tab-body{margin-top:10px}
      .mb-chain{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:9px}
      @media(max-width:1180px){.mb-chain{grid-template-columns:repeat(2,minmax(0,1fr))}}
      @media(max-width:640px){.mb-chain{grid-template-columns:1fr}}
      .mb-link{background:rgba(148,163,184,.04);border:1px solid var(--border,rgba(148,163,184,.14));border-radius:10px;padding:10px 11px;display:flex;flex-direction:column;gap:5px}
      .mb-link-top{display:flex;align-items:center;justify-content:space-between;gap:6px}
      .mb-step{font-size:10.5px;font-weight:700;color:var(--text-muted,#94a3b8)}
      .mb-link-title{font-size:12.2px;font-weight:700;color:var(--text-main,#f1f5f9);line-height:1.35}
      .mb-link-metric{font-size:11.2px;font-family:"JetBrains Mono",monospace;color:var(--text-muted,#94a3b8)}
      .mb-link-impact{font-size:11.5px;line-height:1.45;color:var(--text-muted,#cbd5e1)}
      .mb-v2-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}
      @media(max-width:960px){.mb-v2-grid{grid-template-columns:1fr}}
      .mb-ll-bars{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:6px 0}
      .mb-ll-card{padding:8px 10px;border-radius:9px;background:rgba(148,163,184,.05);border:1px solid var(--border,rgba(148,163,184,.14))}
      .mb-ll-num{font-family:"JetBrains Mono",monospace;font-size:18px;font-weight:800;margin-top:2px}
      .mb-analog{padding:9px 11px;border-radius:9px;background:rgba(148,163,184,.04);border:1px solid var(--border,rgba(148,163,184,.14));margin-bottom:7px;font-size:11.9px;line-height:1.48}
      .mb-analog:last-child{margin-bottom:0}
      .mb-debate-cols{display:grid;grid-template-columns:1fr 1fr;gap:9px;margin:7px 0}
      @media(max-width:640px){.mb-debate-cols{grid-template-columns:1fr}}
      .mb-debate-col{padding:9px 11px;border-radius:9px;background:rgba(148,163,184,.04);border:1px solid var(--border,rgba(148,163,184,.13));font-size:11.9px;line-height:1.5}
      .mb-debate-col ul{margin:5px 0 0 15px;padding:0;color:var(--text-muted,#cbd5e1)}
      .mb-bridge-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px;margin-top:8px}
      @media(max-width:840px){.mb-bridge-grid{grid-template-columns:1fr}}
      .mb-audit-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px;margin-top:8px}
      @media(max-width:768px){.mb-audit-grid{grid-template-columns:1fr}}
      .mb-audit-row{padding:8px 10px;border-radius:8px;background:rgba(148,163,184,.04);border:1px solid var(--border,rgba(148,163,184,.12));font-size:11.6px;line-height:1.45}
      .mb-score-row{display:flex;justify-content:space-between;gap:8px;padding:6px 9px;border-radius:7px;background:rgba(148,163,184,.04);font-size:11.4px;font-family:"JetBrains Mono",monospace;margin-top:5px}
      .mb-btn-mini{padding:7px 13px;border-radius:8px;border:1px solid var(--border,rgba(148,163,184,.25));background:rgba(96,165,250,.14);color:var(--text-main,#f8fafc);font-size:12px;font-weight:700;cursor:pointer}
      .mb-btn-mini:hover{background:rgba(96,165,250,.24)}
    `;
    if (!style) {
      style = document.createElement("style");
      style.id = "macro-brain-styles";
      document.head.appendChild(style);
    }
    style.textContent = css;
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
    const ll = brain.leading_vs_lagging || null;
    const analogs = brain.historical_analogs || [];
    const debate = brain.bull_bear_debate || null;
    const scorecard = brain.prediction_scorecard || null;
    const exp = brain.derivatives_expiry || null;
    const train = brain.training_report || null;
    const bridge = brain.sector_bridge || null;
    const swan = brain.black_swan_radar || null;

    const regColor = toneColor(reg.tone);
    const regBg = toneBg(reg.tone);

    const overridesHtml = (audit.overrides || []).length
      ? `<div class="mb-overrides">${audit.overrides.slice(0, 4).map((o) => `<span class="mb-ov-chip">• ${esc(o)}</span>`).join("")}</div>`
      : "";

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
             <span>P/E VN: <b>${esc(val.vni_pe)}x</b></span>
             <span>·</span>
             <span>Gửi 12T: <b>${esc(val.deposit_12m_pct)}%</b></span>
             <span>·</span>
             <span>ERP: <b style="color:${toneColor(val.erp_pct >= 2 ? "good" : val.erp_pct < 1.5 ? "bad" : "warn")}">${val.erp_pct >= 0 ? "+" : ""}${esc(val.erp_pct)}%</b></span>
             <span>·</span>
             <span>Vay BĐS: <b>~${esc(val.bds_float_rate_pct)}%</b></span>
           </div>`
        : "";

    const sizing = alloc.position_sizing || null;
    const sizingHtml = sizing && sizing.rule_text
      ? `<div style="margin-top:8px;padding:7px 10px;border-radius:8px;background:rgba(148,163,184,.06);border:1px solid var(--border,rgba(148,163,184,.14));font-size:11.6px;color:var(--text-main,#e2e8f0)">
           <b>Kỷ luật đi lệnh:</b> ${esc(sizing.rule_text)}
         </div>`
      : "";

    const winnersHtml = (reg.sector_winners || []).map((x) => `<li>${esc(x)}</li>`).join("");
    const losersHtml = (reg.sector_losers || []).map((x) => `<li>${esc(x)}</li>`).join("");

    const scenHtml = scenarios
      .map((sc) => {
        const c = toneColor(sc.tone);
        const bg = toneBg(sc.tone);
        return `
          <div class="mb-scen">
            <div class="mb-scen-head">
              <span>${esc(sc.name)}</span>
              <span class="mb-scen-prob" style="background:${bg};color:${c}">XS ${esc(sc.prob_pct)}%</span>
            </div>
            <div class="mb-scen-body">${esc(sc.summary)}</div>
            <div class="mb-scen-trig"><b>Kích hoạt:</b> ${esc(sc.trigger)}</div>
            <div class="mb-scen-trig" style="color:${c}"><b>Hành động:</b> ${esc(sc.action)}</div>
          </div>`;
      })
      .join("");

    // Show Expiry Radar prominently ONLY during Expiry Week / Expiry Day; otherwise compact 1-line notice
    const expiryHtml = exp
      ? exp.is_expiry_week || exp.is_post_payback
        ? `<div class="mb-box" style="margin-top:12px">
             <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px">
               <div class="mb-subhead" style="margin:0">Radar Tuần Đáo Hạn Phái Sinh VN30F1M</div>
               <span class="mb-badge" style="background:${toneBg(exp.window_tone)};color:${toneColor(exp.window_tone)}">${esc(exp.window_label)}</span>
             </div>
             <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;font-size:12px;margin-bottom:6px">
               <span style="font-weight:700;color:${toneColor(exp.bias_tone)}">${esc(exp.bias_label)}</span>
               <span class="mono" style="font-size:11.5px;color:var(--text-muted,#94a3b8)">
                 ${exp.vn30f_close != null ? `F1M: <b>${esc(exp.vn30f_close)}</b>` : ""}
                 ${exp.vn30_spot != null ? ` · VN30: <b>${esc(exp.vn30_spot)}</b>` : ""}
                 ${exp.basis != null ? ` · Basis: <b>${exp.basis >= 0 ? "+" : ""}${esc(exp.basis)}đ</b>` : ""}
               </span>
             </div>
             <div style="font-size:11.8px;color:var(--text-muted,#cbd5e1);line-height:1.48">${esc(exp.action_rule)}</div>
           </div>`
        : `<div style="margin-top:10px;font-size:11.6px;color:var(--text-muted,#94a3b8)">📅 ${esc(exp.window_label)}</div>`
      : "";

    // Build 4 Deep-Dive Tabs (eliminates long vertical clutter!)
    const chainTabHtml = `
      <div class="mb-chain">
        ${chain
          .map(
            (lk) => `
          <div class="mb-link">
            <div class="mb-link-top">
              <span class="mb-step">Nấc ${esc(lk.step)}</span>
              <span style="font-size:10.8px;font-weight:700;color:${toneColor(lk.tone)}">${esc(lk.status)}</span>
            </div>
            <div class="mb-link-title">${esc(lk.title)}</div>
            <div class="mb-link-metric">${esc(lk.metric)}</div>
            <div class="mb-link-impact">➔ ${esc(lk.impact)}</div>
          </div>`
          )
          .join("")}
      </div>`;

    const renderBridgeCol = (title, items, tone) => `
      <div class="mb-sec-col">
        <b style="color:${toneColor(tone)}">${esc(title)}</b>
        ${items && items.length
          ? `<ul>${items.map((x) => `<li><b>${esc(x.name)}</b> (${esc(x.flow_score)}đ · ${esc((x.tickers || []).join(", "))})</li>`).join("")}</ul>`
          : `<div style="margin-top:4px;color:var(--text-muted,#94a3b8)">Chưa có nhóm ngành nổi bật.</div>`}
      </div>`;

    const sectorNewsTabHtml = `
      ${bridge && bridge.available ? `
        <div class="mb-box" style="margin-bottom:10px">
          <div class="mb-subhead">Cầu Nối Chế Độ Vĩ Mô × Dòng Tiền 10 Ngành</div>
          <div style="font-size:12px;color:var(--text-main,#e2e8f0)">${esc(bridge.summary)}</div>
          <div class="mb-bridge-grid">
            ${renderBridgeCol("Hội tụ (Thiên thời + Tiền vào)", bridge.convergence_leaders, "good")}
            ${renderBridgeCol("Ngành Bẫy (Lệch pha)", bridge.macro_traps, "warn")}
            ${renderBridgeCol("Áp lực Kép (Tránh)", bridge.double_avoid, "bad")}
          </div>
        </div>` : ""}
      ${swan ? `
        <div class="mb-box">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px">
            <div class="mb-subhead" style="margin:0">Xúc Tác Tin Nóng (Quét ${esc(swan.articles_scanned)} bản tin)</div>
            <span style="font-size:11.5px;font-weight:700;color:${toneColor(swan.mood_tone)}">${esc(swan.mood)}</span>
          </div>
          ${(swan.catalysts || []).length
            ? `<div class="mb-audit-grid">${swan.catalysts.map((c) => `
                <div class="mb-audit-row">
                  <b style="color:${toneColor(c.tone)}">${esc(c.label)} (${esc(c.count)} tin)</b>
                  <div style="color:var(--text-main,#e2e8f0);margin:2px 0">“${esc(c.sample_headline)}”</div>
                  <div style="color:var(--text-muted,#94a3b8)">➔ ${esc(c.impact)}</div>
                </div>`).join("")}</div>`
            : `<div style="font-size:12px;color:var(--text-muted,#94a3b8)">Không ghi nhận cú sốc tin tức mới bất thường hôm nay.</div>`}
        </div>` : ""}`;

    const leadingHistoryTabHtml = `
      <div class="mb-v2-grid">
        ${ll ? `
          <div class="mb-box">
            <div class="mb-subhead">Chỉ báo Đi trước (2–6 Tuần) vs Quá khứ</div>
            <div class="mb-ll-bars">
              <div class="mb-ll-card">
                <div style="font-size:10.5px;color:var(--text-muted,#94a3b8)">ĐI TRƯỚC (LEADING)</div>
                <div class="mb-ll-num" style="color:${toneColor(ll.leading_score >= 55 ? "good" : ll.leading_score < 45 ? "bad" : "warn")}">${esc(ll.leading_score)}/100</div>
              </div>
              <div class="mb-ll-card">
                <div style="font-size:10.5px;color:var(--text-muted,#94a3b8)">QUÁ KHỨ (LAGGING)</div>
                <div class="mb-ll-num" style="color:${toneColor(ll.lagging_score >= 55 ? "good" : ll.lagging_score < 45 ? "bad" : "warn")}">${esc(ll.lagging_score)}/100</div>
              </div>
            </div>
            <div style="font-size:12px;font-weight:700;color:${toneColor(ll.signal_tone)};margin-bottom:3px">${esc(ll.signal_label)}</div>
            <div style="font-size:11.6px;line-height:1.48;color:var(--text-muted,#94a3b8)">${esc(ll.summary)}</div>
          </div>` : ""}
        ${analogs.length ? `
          <div class="mb-box">
            <div class="mb-subhead">Ký ức Lịch sử VN-Index (Tương đồng nhất)</div>
            ${analogs.map((a) => `
              <div class="mb-analog">
                <div style="display:flex;justify-content:space-between;gap:8px;margin-bottom:3px">
                  <b>${esc(a.period)} · ${esc(a.title)}</b>
                  <span class="mono" style="font-weight:800;color:var(--accent,#60a5fa)">${esc(a.similarity_pct)}%</span>
                </div>
                <div style="color:var(--text-muted,#94a3b8)">
                  ${esc(a.vni_drawdown)} · ${esc(a.bottom_time)}<br/>
                  <b>Bài học:</b> ${esc(a.lesson)}
                </div>
              </div>`).join("")}
          </div>` : ""}
      </div>`;

    const debateAuditTabHtml = `
      ${debate ? `
        <div class="mb-box" style="margin-bottom:10px">
          <div class="mb-subhead">Phản biện 2 Chiều (Bull vs Bear)</div>
          <div style="font-size:12.2px;font-weight:700;color:var(--text-main,#f1f5f9);margin-bottom:4px">${esc(debate.verdict)}</div>
          <div class="mb-debate-cols">
            <div class="mb-debate-col">
              <b style="color:var(--good,#22c55e)">Phe Bò (Lý do Tích cực)</b>
              <ul>${(debate.bull_points || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
            </div>
            <div class="mb-debate-col">
              <b style="color:var(--bad,#ef4444)">Phe Gấu (Lý do Rủi ro)</b>
              <ul>${(debate.bear_points || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
            </div>
          </div>
          <div style="font-size:11.7px;color:var(--text-muted,#cbd5e1);margin-top:6px">
            <b>Biến số quyết định:</b> ${esc(debate.deciding_factor)}
          </div>
        </div>` : ""}
      <div class="mb-box">
        <div class="mb-subhead">9 Quy tắc Chống Mâu Thuẫn (${esc(audit.passed_rules)}/${esc(audit.total_rules)} ĐẠT) &amp; Sổ Tự Chấm Điểm</div>
        <div class="mb-audit-grid">
          ${(audit.checks || []).map((ck) => `
            <div class="mb-audit-row">
              <div style="display:flex;justify-content:space-between;gap:6px">
                <b>${esc(ck.name)}</b>
                <span style="color:${toneColor(ck.triggered ? "warn" : "good")};font-weight:700">${ck.triggered ? "Đang bảo vệ" : "Đạt"}</span>
              </div>
              <div style="color:var(--text-muted,#94a3b8);margin-top:2px">${esc(ck.detail)}</div>
            </div>`).join("")}
        </div>
        ${scorecard ? `<div style="margin-top:9px;font-size:11.6px;color:var(--text-muted,#94a3b8)">📊 ${esc(scorecard.summary)}</div>` : ""}
      </div>`;

    const tabMap = {
      chain: chainTabHtml,
      sector_news: sectorNewsTabHtml,
      leading: leadingHistoryTabHtml,
      audit: debateAuditTabHtml,
    };

    const metaLine = [
      shift.banner ? shift.banner : "",
      train && train.trained
        ? `Tự học ${train.sessions_trained} phiên (${train.overall_accuracy_pct}% · Max DD ${train.cio_brain_max_dd_pct}% · 18:00 T2–T6)`
        : "",
    ]
      .filter(Boolean)
      .join("  ·  ");

    mount.innerHTML = `
      <section class="mb-panel" id="sec-macro-brain">
        <div class="mb-head">
          <div>
            <div class="mb-eyebrow">TRUNG TÂM PHÂN TÍCH CIO BRAIN · ĐỒNG BỘ VĨ MÔ &amp; RỦI RO</div>
            <h2 class="mb-title">
              <span>Chế độ Vĩ mô:</span>
              <span class="mb-badge" style="background:${regBg};color:${regColor};border-color:${regColor}">${esc(reg.label)} · ${esc(reg.confidence_pct)}%</span>
            </h2>
            ${metaLine ? `<div class="mb-meta-line">${esc(metaLine)}</div>` : ""}
          </div>
          <div class="mb-badge" style="background:rgba(148,163,184,.08);color:var(--text-main,#e2e8f0)">
            ${esc(audit.badge_text || "9/9 Quy tắc ĐẠT")}
          </div>
        </div>

        <div class="mb-thesis">
          <b>Luận điểm CIO:</b> ${esc(reg.headline)}<br/>
          <span style="color:var(--text-muted,#94a3b8)">${esc(reg.cio_thesis)}</span>
        </div>

        ${overridesHtml}

        <div class="mb-grid2">
          <div class="mb-box">
            <div class="mb-subhead">Phân Bổ Tài Sản 4 Kênh (Trần CP tối đa: ${esc(alloc.max_equity_pct)}%)</div>
            <div class="mb-alloc-bar">${allocBarHtml}</div>
            <div class="mb-alloc-grid">${allocTilesHtml}</div>
            ${sizingHtml}
            ${erpHtml}
            <div class="mb-sectors">
              <div class="mb-sec-col">
                <b style="color:var(--good,#22c55e)">Ưu tiên</b>
                <ul>${winnersHtml}</ul>
              </div>
              <div class="mb-sec-col">
                <b style="color:var(--bad,#ef4444)">Hạn chế / Tránh</b>
                <ul>${losersHtml}</ul>
              </div>
            </div>
          </div>

          <div class="mb-box">
            <div class="mb-subhead">3 Kịch Bản 30–90 Ngày &amp; Điều Kiện Đảo Chiều</div>
            <div class="mb-scen-list">${scenHtml}</div>
          </div>
        </div>

        ${expiryHtml}

        <div class="mb-box" id="mb-gemini-box" style="margin-top:12px">
          <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px">
            <div class="mb-subhead" style="margin:0">Phân Tích AI Chuyên Sâu — Vĩ Mô &amp; Cổ Phiếu Đích Danh (Gemini)</div>
            <span id="mb-gem-meta" style="font-size:11.3px;color:var(--text-muted,#94a3b8)">Đang kiểm tra trạng thái...</span>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">
            <input type="text" id="mb-gem-ticker" maxlength="10" placeholder="Mã CP (VD: FPT)"
              style="width:125px;padding:7px 10px;border-radius:8px;border:1px solid var(--border,rgba(148,163,184,.22));background:rgba(15,23,42,.35);color:var(--text-main,#f8fafc);font-size:12.5px;font-weight:800;text-transform:uppercase" />
            <input type="text" id="mb-gem-question" maxlength="320" placeholder="Hỏi vĩ mô hoặc đích danh CP (VD: FPT vùng này nên gom hay đứng ngoài?)"
              style="flex:1;min-width:220px;padding:7px 11px;border-radius:8px;border:1px solid var(--border,rgba(148,163,184,.22));background:rgba(15,23,42,.35);color:var(--text-main,#f8fafc);font-size:12.5px" />
            <button type="button" class="mb-btn-mini" id="btn-mb-gem-think">Phân tích AI</button>
          </div>
          <div id="mb-gem-output" style="font-size:12.2px;line-height:1.55;color:var(--text-muted,#cbd5e1)"></div>
        </div>

        <div class="mb-tabs-bar" role="tablist">
          <button type="button" class="mb-tab-btn ${activeDeepTab === "chain" ? "active" : ""}" data-mb-tab="chain">Truyền dẫn 5 Nấc</button>
          <button type="button" class="mb-tab-btn ${activeDeepTab === "sector_news" ? "active" : ""}" data-mb-tab="sector_news">Ngành &amp; Tin nóng</button>
          <button type="button" class="mb-tab-btn ${activeDeepTab === "leading" ? "active" : ""}" data-mb-tab="leading">Đi trước &amp; Lịch sử</button>
          <button type="button" class="mb-tab-btn ${activeDeepTab === "audit" ? "active" : ""}" data-mb-tab="audit">Phản biện &amp; Kiểm tra</button>
        </div>
        <div class="mb-tab-body" id="mb-deep-tab-body">${tabMap[activeDeepTab] || chainTabHtml}</div>
      </section>
    `;

    // Deep-dive tab switcher
    mount.querySelectorAll("[data-mb-tab]").forEach((btn) => {
      btn.onclick = () => {
        activeDeepTab = btn.getAttribute("data-mb-tab") || "chain";
        mount.querySelectorAll("[data-mb-tab]").forEach((b) => b.classList.toggle("active", b === btn));
        const bodyEl = document.getElementById("mb-deep-tab-body");
        if (bodyEl) bodyEl.innerHTML = tabMap[activeDeepTab] || chainTabHtml;
      };
    });

    // Gemini AI renderer
    const renderGemResult = (res) => {
      const out = document.getElementById("mb-gem-output");
      const metaEl = document.getElementById("mb-gem-meta");
      if (!out) return;
      if (!res || !res.available) {
        if (metaEl) metaEl.textContent = res && res.configured ? "Đã lưu API Key · Sẵn sàng" : "Chưa nhập API Key";
        out.innerHTML = res && res.configured
          ? `Nhập <b>Mã CP</b> hoặc câu hỏi bất kỳ rồi bấm <b>Phân tích AI</b>.`
          : `Mở khóa <b>Admin</b> góc trên để nhập <b>Gemini API Key</b> (lưu cố định).`;
        return;
      }
      if (metaEl) {
        metaEl.textContent = `${res.model || "gemini"} · ${res.generated_at_vn || ""}${res.from_cache ? " (Cache)" : ""} · Trần CP ≤ ${res.guardrail_max_equity_pct}%`;
      }
      const risks = (res.hidden_risks || []).map((x) => `<li>${esc(x)}</li>`).join("");
      const opps = (res.hidden_opportunities || []).map((x) => `<li>${esc(x)}</li>`).join("");
      out.innerHTML = `
        ${res.target_ticker ? `<div style="margin-bottom:5px;font-size:12px;color:var(--accent,#60a5fa)"><b>Mã phân tích:</b> <span class="mono" style="font-weight:800">${esc(res.target_ticker)}</span></div>` : ""}
        ${res.custom_question ? `<div style="margin-bottom:5px;font-size:12px;color:var(--text-muted,#94a3b8)"><b>Câu hỏi:</b> ${esc(res.custom_question)}</div>` : ""}
        <div style="padding:9px 11px;border-radius:8px;background:rgba(148,163,184,.06);color:var(--text-main,#f8fafc);margin-bottom:8px">
          <b>Luận điểm AI:</b> ${esc(res.executive_thesis)}
        </div>
        <div class="mb-debate-cols">
          <div class="mb-debate-col">
            <b style="color:var(--bad,#ef4444)">Rủi ro ẩn</b>
            <ul>${risks}</ul>
          </div>
          <div class="mb-debate-col">
            <b style="color:var(--good,#22c55e)">Cơ hội ngầm</b>
            <ul>${opps}</ul>
          </div>
        </div>
        <div style="margin-top:6px;font-size:11.9px;color:var(--text-muted,#cbd5e1)">
          <div><b>Góc nhìn phản biện:</b> ${esc(res.contrarian_view)}</div>
          <div style="margin-top:3px;color:var(--text-main,#f1f5f9)"><b>Kế hoạch 7 ngày:</b> ${esc(res.action_plan_7d)}</div>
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
        const tk = document.getElementById("mb-gem-ticker")?.value.trim().toUpperCase() || "";
        const q = document.getElementById("mb-gem-question")?.value.trim() || "";
        btnGem.disabled = true;
        btnGem.textContent = "Đang phân tích...";
        if (out) out.textContent = tk ? `Đang phân tích mã ${tk} kết hợp vĩ mô...` : "Đang tổng hợp vĩ mô & tin nóng...";
        try {
          const r = await fetch("/api/macro-brain/ai-think", {
            method: "POST",
            headers: { "Content-Type": "application/json", ...(window.VimoAdmin ? window.VimoAdmin.authHeaders() : {}) },
            body: JSON.stringify({ ticker: tk, question: q, force: true }),
          });
          const rawTxt = await r.text();
          let res = {};
          try { res = JSON.parse(rawTxt); } catch (_e) { throw new Error(`HTTP ${r.status}`); }
          if (r.status === 401 && window.VimoAdmin) {
            window.VimoAdmin.openModal("Nhập Mã PIN Admin để gọi Gemini AI phân tích.");
            if (out) out.textContent = "Cần mở khóa Admin để kích hoạt phân tích AI.";
            return;
          }
          if (!r.ok || res.error) throw new Error(res.error || `HTTP ${r.status}`);
          renderGemResult(res);
        } catch (e) {
          if (out) out.textContent = `Lỗi: ${e.message || "Không thể gọi Gemini AI"}`;
        } finally {
          btnGem.disabled = false;
          btnGem.textContent = "Phân tích AI";
        }
      };
    }
  }

  window.VimoMacroBrain = {
    render: renderMacroBrain,
  };
})();
