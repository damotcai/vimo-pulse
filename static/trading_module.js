/* ============================================================================
 * VĨ MÔ PULSE — Short-Term Trading Pro Module (v20)
 * - Institutional EMA Wave Stack: EMA 34 · 89 · 100 · 200 on 3-Pane Candlestick
 * - 6-Flag Extreme Danger / Crash Radar (Full Bear EMA, Distribution Days,
 *   20D Breakdown, Bear Momentum, Bear Candle Trap, Macro Red Resonance)
 * - User-Selectable 5 Technical Methods + Expert Wave x Macro Commentary
 * - 20-Stock Liquid VN Scanner (Wave / Danger / Pullback / Breakout filters)
 * ============================================================================ */

(function () {
  "use strict";

  const state = {
    ticker: "SAB",
    oscMode: "rsi", // "rsi" | "macd"
    scanFilter: "all", // "all" | "wave" | "danger" | "pullback" | "breakout"
    selectedMethods: new Set(["ema", "macd", "rsi_bb", "vol_pa", "rr_sr"]),
    scanData: null,
    scanLoading: false,
    tickerData: null,
    tickerLoading: false,
    chart: null,
    initialized: false,
  };

  function esc(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtNum(v, d = 2) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    return Number(v).toFixed(d);
  }

  function fmtSigned(v, d = 2, suf = "%") {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    return (n > 0 ? "+" : "") + n.toFixed(d) + suf;
  }

  function isLight() {
    return document.documentElement.getAttribute("data-theme") === "light";
  }

  function sigMeta(sig) {
    if (sig === "BUY") return { label: "MUA", cls: "good", icon: "🟢" };
    if (sig === "SELL") return { label: "BÁN / TRÁNH", cls: "bad", icon: "🔴" };
    return { label: "TRUNG TÍNH", cls: "warn", icon: "🟠" };
  }

  function computeCustomConfluence(td) {
    const allM = td.methods || [];
    const activeM = allM.filter((m) => state.selectedMethods.has(m.id));
    const list = activeM.length ? activeM : allM;
    const total = list.length || 1;
    let bull = 0;
    let bear = 0;
    let pts = 0;
    list.forEach((m) => {
      if (m.signal === "BUY") {
        bull += 1;
        pts += 100 / total;
      } else if (m.signal === "SELL") {
        bear += 1;
        pts += 20 / total;
      } else {
        pts += 55 / total;
      }
    });
    const score = Math.round(pts * 10) / 10;
    const ratio = bull / total;
    const dangerActive = !!(td.extreme_danger && td.extreme_danger.active);
    let action = "THEO DÕI (CHỜ ĐIỂM CHUNG)";
    let tone = "amber";
    if (dangerActive) {
      action = "🛑 CỰC XẤU · CẤM BẮT ĐÁY";
      tone = "rose";
    } else if (ratio >= 0.75 && score >= 74) {
      action = "MUA MẠNH (HỘI TỤ CAO)";
      tone = "emerald";
    } else if (ratio >= 0.55 && score >= 60) {
      action = "CANH MUA T+ (ĐỒNG THUẬN)";
      tone = "emerald";
    } else if (bear / total >= 0.55 || score < 42) {
      action = "TRÁNH / HẠ TỶ TRỌNG";
      tone = "rose";
    }
    return { bull, bear, total, score, action, tone, activeMethods: list };
  }

  function buildExpertWaveCommentary(td, customCf) {
    const tp = td.trade_plan || {};
    const emas = td.emas || {};
    const ed = td.extreme_danger || {};
    const tags = (td.confluence && td.confluence.tags) || [];
    const dash = window.__vimoLatestDash || {};
    const mScore = (dash.strategy && dash.strategy.total_score) ?? null;
    const eg = (dash.strategy && dash.strategy.event_guard) || {};

    let wavePhase = `${emas.stack_label || "Pha đi ngang"} — chờ dòng tiền xác nhận rõ hướng.`;
    if (ed.active) wavePhase = `BÁO ĐỘNG ĐỎ (${ed.flags_count}/6 cờ gãy sóng): ${emas.stack_label || "Cấu trúc Gấu"}. Mọi cú nảy nhẹ đều tiềm ẩn bẫy Bull-Trap.`;
    else if (tags.includes("BREAKOUT_20D")) wavePhase = "Sóng đẩy Breakout vượt đỉnh 20 phiên kèm dòng tiền nổ — nhịp đánh theo đà mạnh nhất.";
    else if (tags.includes("PULLBACK_EMA34")) wavePhase = "Sóng hồi kéo ngược sát EMA 34 trong xu hướng tăng — điểm mua có tỷ lệ R:R tối ưu.";
    else if (tags.includes("PULLBACK_EMA89")) wavePhase = "Giá đang test phòng tuyến trung hạn EMA 89 — vùng đỡ quan trọng của dòng tiền tổ chức.";
    else if (tags.includes("OVERSOLD_RSI")) wavePhase = "Sóng hồi bắt đáy quá bán (RSI thấp sát dải dưới BB) — chỉ phù hợp lướt nhanh T+2.5.";
    else if (customCf.tone === "emerald") wavePhase = `Sóng tăng đang hình thành (${emas.stack_label || "EMA34 > EMA89"}) với sự đồng thuận từ các chỉ báo bạn chọn.`;

    let macroLine = "Ưu tiên kỷ luật cắt lỗ 100%, không bình quân giá xuống.";
    if (mScore !== null) {
      if (mScore < 45 || eg.level === "CRITICAL") {
        macroLine = `Vĩ mô hiện đang PHÒNG THỦ (${mScore}/100${eg.has_upcoming_event ? ` · cận FOMC ${eg.event_date_vn}` : ""}): Chỉ đánh T+ thăm dò tỷ trọng nhỏ (≤ 15–20%), tuyệt đối không dùng margin.`;
      } else if (mScore >= 62) {
        macroLine = `Vĩ mô đang THUẬN LỢI (${mScore}/100): Có thể đánh theo sóng đẩy khi giá giữ vững trên EMA 34 & EMA 89 kèm Volume > 1.3x MA20.`;
      } else {
        macroLine = `Vĩ mô PHÂN HÓA (${mScore}/100): Chỉ chọn mã có ≥ 3 phương pháp đồng thuận trên cụm EMA 34–89, tránh mua đuổi phiên xanh mạnh.`;
      }
    }

    const planLine = ed.active || customCf.tone === "rose"
      ? `Kịch bản phòng thủ: Đứng ngoài / hạ tỷ trọng khi hồi về kháng cự ${fmtNum(tp.resist_20)}. ${ed.clear_condition || ""}`
      : `Kịch bản đánh sóng: Canh vào quanh ${fmtNum(tp.entry)} (cắt lỗ dứt khoát nếu đóng cửa thủng ${fmtNum(tp.stop_loss)}, rủi ro ${fmtSigned(tp.sl_pct, 1, "%")}); chốt từng phần tại TP1 ${fmtNum(tp.tp1)} (+${fmtNum(tp.tp1_pct, 1)}%) và TP2 ${fmtNum(tp.tp2)} (R:R ${fmtNum(tp.rr_ratio, 1)}:1).`;

    return { wavePhase, macroLine, planLine };
  }

  function renderCandlestickChart(data) {
    const el = document.getElementById("chart-trading-candle");
    if (!el || !window.echarts || !data || !(data.chart || []).length) return;

    if (state.chart && !state.chart.isDisposed()) {
      state.chart.dispose();
    }
    state.chart = window.echarts.init(el);

    const light = isLight();
    const ink = light ? "#334155" : "#cbd5e1";
    const gridLine = light ? "rgba(15,23,42,0.08)" : "rgba(148,163,184,0.11)";
    const bars = data.chart;
    const tp = data.trade_plan || {};

    const dates = bars.map((b) => b.date);
    const ohlc = bars.map((b) => [b.open, b.close, b.low, b.high]);
    const vols = bars.map((b) => ({
      value: b.volume,
      itemStyle: { color: b.close >= b.open ? "rgba(16,185,129,0.65)" : "rgba(244,63,94,0.65)" },
    }));
    const ema34 = bars.map((b) => b.ema34);
    const ema89 = bars.map((b) => b.ema89);
    const ema200 = bars.map((b) => b.ema200);
    const bbUp = bars.map((b) => b.bb_up);
    const bbLo = bars.map((b) => b.bb_lo);
    const volMa = bars.map((b) => b.vol_ma20);
    const rsi = bars.map((b) => b.rsi14);
    const macd = bars.map((b) => b.macd);
    const macdSig = bars.map((b) => b.macd_sig);
    const macdHist = bars.map((b) => ({
      value: b.macd_hist,
      itemStyle: { color: (b.macd_hist || 0) >= 0 ? "#10b981" : "#f43f5e" },
    }));

    const markLines = [];
    if (tp.entry) markLines.push({ yAxis: tp.entry, name: "Entry", lineStyle: { color: "#38bdf8", type: "dashed", width: 1.4 }, label: { formatter: `Entry ${tp.entry}`, color: "#38bdf8", fontSize: 10 } });
    if (tp.stop_loss) markLines.push({ yAxis: tp.stop_loss, name: "SL", lineStyle: { color: "#f43f5e", type: "dashed", width: 1.4 }, label: { formatter: `SL ${tp.stop_loss}`, color: "#f43f5e", fontSize: 10 } });
    if (tp.tp1) markLines.push({ yAxis: tp.tp1, name: "TP1", lineStyle: { color: "#10b981", type: "dashed", width: 1.4 }, label: { formatter: `TP1 ${tp.tp1}`, color: "#10b981", fontSize: 10 } });

    const oscSeries = state.oscMode === "macd"
      ? [
          { name: "MACD Hist", type: "bar", xAxisIndex: 2, yAxisIndex: 2, data: macdHist },
          { name: "MACD", type: "line", xAxisIndex: 2, yAxisIndex: 2, data: macd, showSymbol: false, lineStyle: { width: 1.6, color: "#38bdf8" } },
          { name: "Signal", type: "line", xAxisIndex: 2, yAxisIndex: 2, data: macdSig, showSymbol: false, lineStyle: { width: 1.4, color: "#f59e0b" } },
        ]
      : [
          {
            name: "RSI(14)",
            type: "line",
            xAxisIndex: 2,
            yAxisIndex: 2,
            data: rsi,
            showSymbol: false,
            lineStyle: { width: 1.8, color: "#c084fc" },
            markLine: {
              silent: true,
              symbol: "none",
              lineStyle: { color: "rgba(148,163,184,0.45)", type: "dashed", width: 1 },
              label: { fontSize: 10, color: ink },
              data: [{ yAxis: 70 }, { yAxis: 30 }],
            },
          },
        ];

    state.chart.setOption({
      animationDuration: 300,
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "cross" },
        backgroundColor: light ? "rgba(255,255,255,0.96)" : "rgba(15,23,42,0.95)",
        borderColor: light ? "#cbd5e1" : "rgba(148,163,184,0.28)",
        textStyle: { color: light ? "#0f172a" : "#f1f5f9", fontSize: 12 },
      },
      axisPointer: { link: [{ xAxisIndex: "all" }] },
      legend: {
        top: 2,
        textStyle: { color: ink, fontSize: 11 },
        data: ["Nến giá", "EMA 34", "EMA 89", "EMA 200", "BB Trên", "BB Dưới"],
      },
      grid: [
        { left: 56, right: 66, top: 34, height: "52%" },
        { left: 56, right: 66, top: "63%", height: "13%" },
        { left: 56, right: 66, top: "80%", height: "13%" },
      ],
      xAxis: [
        { type: "category", data: dates, axisLine: { lineStyle: { color: gridLine } }, axisLabel: { show: false } },
        { type: "category", gridIndex: 1, data: dates, axisLine: { lineStyle: { color: gridLine } }, axisLabel: { show: false } },
        { type: "category", gridIndex: 2, data: dates, axisLine: { lineStyle: { color: gridLine } }, axisLabel: { color: ink, fontSize: 10 } },
      ],
      yAxis: [
        { scale: true, axisLabel: { color: ink, fontSize: 11 }, splitLine: { lineStyle: { color: gridLine } } },
        { scale: true, gridIndex: 1, splitNumber: 2, axisLabel: { show: false }, splitLine: { show: false } },
        {
          scale: state.oscMode === "macd",
          min: state.oscMode === "rsi" ? 15 : undefined,
          max: state.oscMode === "rsi" ? 85 : undefined,
          gridIndex: 2,
          splitNumber: 2,
          axisLabel: { color: ink, fontSize: 10 },
          splitLine: { lineStyle: { color: gridLine } },
        },
      ],
      dataZoom: [
        { type: "inside", xAxisIndex: [0, 1, 2], start: 30, end: 100 },
        { type: "slider", xAxisIndex: [0, 1, 2], top: "95%", height: 14, start: 30, end: 100 },
      ],
      series: [
        {
          name: "Nến giá",
          type: "candlestick",
          data: ohlc,
          itemStyle: { color: "#10b981", color0: "#f43f5e", borderColor: "#10b981", borderColor0: "#f43f5e" },
          markLine: { silent: true, symbol: "none", data: markLines },
        },
        { name: "EMA 34", type: "line", data: ema34, showSymbol: false, lineStyle: { width: 1.9, color: "#38bdf8" } },
        { name: "EMA 89", type: "line", data: ema89, showSymbol: false, lineStyle: { width: 2.0, color: "#fbbf24" } },
        { name: "EMA 200", type: "line", data: ema200, showSymbol: false, lineStyle: { width: 2.2, color: "#c084fc" } },
        { name: "BB Trên", type: "line", data: bbUp, showSymbol: false, lineStyle: { width: 1, type: "dotted", color: "rgba(148,163,184,0.5)" } },
        { name: "BB Dưới", type: "line", data: bbLo, showSymbol: false, lineStyle: { width: 1, type: "dotted", color: "rgba(148,163,184,0.5)" } },
        { name: "Volume", type: "bar", xAxisIndex: 1, yAxisIndex: 1, data: vols },
        { name: "Vol MA20", type: "line", xAxisIndex: 1, yAxisIndex: 1, data: volMa, showSymbol: false, lineStyle: { width: 1.3, color: "#fbbf24" } },
        ...oscSeries,
      ],
    });
  }

  function renderUI() {
    const mount = document.getElementById("trading-pro-mount");
    if (!mount) return;

    const td = state.tickerData;
    const sd = state.scanData;
    const scanItems = (sd && sd.items) || [];

    const filteredScan = scanItems.filter((it) => {
      const tags = it.tags || [];
      if (state.scanFilter === "wave") return tags.includes("EMA34_89_BULL") || it.bull_count >= 3;
      if (state.scanFilter === "danger") return it.danger_active || (it.danger_flags || 0) >= 2;
      if (state.scanFilter === "pullback") return tags.includes("PULLBACK_EMA34") || tags.includes("PULLBACK_EMA89");
      if (state.scanFilter === "breakout") return tags.includes("BREAKOUT_20D") || tags.includes("VOL_SURGE") || it.vol_ratio >= 1.4;
      return true;
    });

    const scanRowsHtml = filteredScan
      .map((it) => {
        const toneCls = it.tone === "emerald" ? "good" : it.tone === "rose" ? "bad" : "warn";
        const chgCls = it.chg_1d_pct > 0 ? "up" : it.chg_1d_pct < 0 ? "down" : "";
        const dots = (it.methods_summary || [])
          .map((m) => `<span title="${esc(m.name)}: ${esc(m.signal)}">${m.signal === "BUY" ? "🟢" : m.signal === "SELL" ? "🔴" : "🟠"}</span>`)
          .join("");
        const dangerBadge = it.danger_active
          ? `<span class="mm-pill bad" title="Cảnh báo Cực Xấu">🔴 ${it.danger_flags}/6</span>`
          : (it.danger_flags || 0) >= 2
          ? `<span class="mm-pill warn">🟠 ${it.danger_flags}/6</span>`
          : `<span class="mm-pill good">🟢 ${it.danger_flags || 0}/6</span>`;
        return `
          <tr class="${it.ticker === state.ticker ? "vrs-row-active" : ""}" data-tr-pick="${esc(it.ticker)}" style="cursor:pointer">
            <td><strong>${esc(it.ticker)}</strong></td>
            <td class="mono">${esc(fmtNum(it.close))}</td>
            <td class="mono ${chgCls}">${esc(fmtSigned(it.chg_1d_pct, 2, "%"))}</td>
            <td class="mono">${esc(fmtNum(it.vol_ratio, 2))}x</td>
            <td class="mono">${esc(it.dist_days_15 ?? 0)}p</td>
            <td>${dangerBadge}</td>
            <td class="mono"><strong>${esc(it.bull_count)}/${esc(it.total_methods)}</strong> ${dots}</td>
            <td class="mono"><strong>${esc(it.score)}</strong></td>
            <td><span class="mm-pill ${toneCls}">${esc(it.action)}</span></td>
            <td class="mono">${esc(fmtNum(it.stop_loss))} (${esc(fmtSigned(it.sl_pct, 1, "%"))})</td>
            <td class="mono">${esc(fmtNum(it.tp1))} (+${esc(fmtNum(it.tp1_pct, 1))}%)</td>
          </tr>`;
      })
      .join("");

    let detailHtml = `<div class="vimo-loading-box"><span class="vimo-spinner"></span><span>Đang tải biểu đồ nến EMA 34/89/100/200 &amp; Radar Cực Xấu cho <strong>${esc(state.ticker)}</strong>...</span></div>`;
    if (td && td.available) {
      const cf = td.confluence || {};
      const customCf = computeCustomConfluence(td);
      const expert = buildExpertWaveCommentary(td, customCf);
      const pr = td.price || {};
      const tp = td.trade_plan || {};
      const emas = td.emas || {};
      const ed = td.extreme_danger || {};
      const cTone = customCf.tone === "emerald" ? "good" : customCf.tone === "rose" ? "bad" : "warn";
      const edTone = ed.tone === "rose" ? "bad" : ed.tone === "emerald" ? "good" : "warn";

      const dangerFlagsHtml = (ed.flags || [])
        .map((f) => `<div class="tr-dflag"><strong>🚩 ${esc(f.title)}:</strong> ${esc(f.detail)}</div>`)
        .join("");

      const emaPillsHtml = [
        ["EMA 34", emas.ema34, emas.dist34_pct, "#38bdf8"],
        ["EMA 89", emas.ema89, emas.dist89_pct, "#fbbf24"],
        ["EMA 200", emas.ema200, emas.dist200_pct, "#c084fc"],
      ]
        .map(([lbl, val, dist, col]) => {
          const dCls = dist !== null && dist >= 0 ? "up" : dist !== null ? "down" : "";
          return `
            <div class="tr-ema-chip" style="border-top-color:${col}">
              <span>${lbl}</span>
              <strong class="mono">${fmtNum(val)}</strong>
              <small class="mono ${dCls}">${fmtSigned(dist, 1, "%")}</small>
            </div>`;
        })
        .join("");

      const pickerHtml = (td.methods || [])
        .map((m) => {
          const on = state.selectedMethods.has(m.id);
          return `<button type="button" class="tr-pick-chip ${on ? "active" : ""}" data-tr-toggle-method="${esc(m.id)}">${on ? "☑" : "☐"} ${esc(m.name)}</button>`;
        })
        .join("");

      const methodsHtml = (td.methods || [])
        .map((m) => {
          const sm = sigMeta(m.signal);
          const on = state.selectedMethods.has(m.id);
          return `
            <div class="tr-method-card tone-${sm.cls} ${on ? "" : "muted"}">
              <div class="tr-method-top">
                <span class="tr-method-name">${esc(m.name)}</span>
                <span class="mm-pill ${sm.cls}">${sm.icon} ${sm.label}</span>
              </div>
              <div class="tr-method-reason">${esc(m.reason)}</div>
            </div>`;
        })
        .join("");

      const ig = td.integrity || null;
      const igTone = ig && ig.veto_buy ? "bad" : "warn";
      const igBannerHtml = ig && (ig.veto_buy || ig.verdict_code === "WATCH")
        ? `<div class="tr-danger-banner tone-${igTone}" style="margin-bottom:12px">
            <div class="tr-danger-head">
              <div>
                <span class="eyebrow">🛡️ BỘ NÃO LIÊM CHÍNH &amp; RADAR RÒ RỈ TIN XẤU (HOAINGUYEN)</span>
                <h3 class="panel-title">${esc(ig.verdict_label)} · Điểm Liêm chính ${esc(ig.integrity_score)}/100</h3>
              </div>
              <div class="tr-danger-meta">
                <span class="mm-pill ${igTone}">${ig.blacklisted ? "🚫 SỔ ĐEN CẤM MUA" : `Rò rỉ ${esc((ig.early_leak && ig.early_leak.leak_score) || 0)}/100`}</span>
              </div>
            </div>
            <div style="font-size:13px;color:var(--text);margin-top:6px">${esc(ig.action_note || "")}</div>
            ${
              (ig.early_leak && ig.early_leak.signals && ig.early_leak.signals.length)
                ? `<div class="tr-dflag-list" style="margin-top:8px">${ig.early_leak.signals.map((s) => `<div class="tr-dflag-item"><strong>🚨 ${esc(s.title)}</strong><span>${esc(s.detail)}</span></div>`).join("")}</div>`
                : ""
            }
          </div>`
        : "";

      detailHtml = `
        ${igBannerHtml}
        <div class="tr-danger-banner tone-${edTone}">
          <div class="tr-danger-head">
            <div>
              <span class="eyebrow">RADAR NHẬN BIẾT TÌNH HÌNH CỰC XẤU (6 CỜ GÃY SÓNG · PHÂN PHỐI · VĨ MÔ)</span>
              <h3 class="panel-title">${esc(ed.headline || "")}</h3>
            </div>
            <div class="tr-danger-meta">
              <span class="mm-pill ${edTone}">${esc(ed.flags_count ?? 0)} / ${esc(ed.total_flags ?? 6)} Cờ đỏ</span>
              <span class="mm-pill ${(pr.distribution_days_15 || 0) >= 4 ? "bad" : "warn"}">Phân phối 15p: ${esc(pr.distribution_days_15 ?? 0)} phiên</span>
            </div>
          </div>
          ${dangerFlagsHtml ? `<div class="tr-dflag-list">${dangerFlagsHtml}</div>` : ""}
          ${ed.active ? `<div class="tr-dclear">🔑 <strong>Điều kiện giải trừ báo động:</strong> ${esc(ed.clear_condition || "")}</div>` : ""}
        </div>

        <div class="tr-expert-card tone-${cTone}">
          <div class="tr-expert-head">
            <div>
              <span class="eyebrow">🎯 NHẬN ĐỊNH CHUYÊN GIA ĐÁNH THEO SÓNG × VĨ MÔ</span>
              <h3 class="panel-title">${esc(td.ticker)} · ${esc(customCf.bull)}/${esc(customCf.total)} Phương pháp bạn chọn ĐỒNG THUẬN</h3>
            </div>
            <span class="mm-pill ${cTone}">${esc(customCf.action)}</span>
          </div>
          <div class="tr-expert-grid">
            <div class="tr-exp-item"><strong>1. Nhịp sóng EMA 34–89–200:</strong> ${esc(expert.wavePhase)}</div>
            <div class="tr-exp-item"><strong>2. Đi vốn theo Vĩ mô:</strong> ${esc(expert.macroLine)}</div>
            <div class="tr-exp-item"><strong>3. Kịch bản hành động:</strong> ${esc(expert.planLine)}</div>
          </div>
        </div>

        <div class="tr-top-grid">
          <div class="panel tr-chart-panel">
            <div class="panel-head compact">
              <div>
                <h3 class="panel-title">
                  Biểu đồ Nến Nhật · <span class="mono">${esc(td.ticker)}</span>
                  <span class="mono ${pr.chg_1d_pct >= 0 ? "up" : "down"}" style="margin-left:8px">${esc(fmtNum(pr.close))} (${esc(fmtSigned(pr.chg_1d_pct, 2, "%"))})</span>
                </h3>
                <p class="panel-sub">Nến OHLCV + <strong>EMA 34 · 89 · 200</strong> + Bollinger Bands + Vạch Entry / SL / TP1</p>
              </div>
              <div class="seg-group">
                <button type="button" class="seg-btn ${state.oscMode === "rsi" ? "active" : ""}" data-tr-osc="rsi">RSI (14)</button>
                <button type="button" class="seg-btn ${state.oscMode === "macd" ? "active" : ""}" data-tr-osc="macd">MACD (12,26,9)</button>
              </div>
            </div>
            <div class="tr-ema-strip">${emaPillsHtml}</div>
            <div class="tr-candle-box" id="chart-trading-candle"></div>
          </div>

          <div class="panel tr-plan-panel">
            <div class="panel-head compact">
              <div>
                <span class="eyebrow">HỘI TỤ ĐIỂM CHUNG · KẾ HOẠCH T+</span>
                <h3 class="panel-title">${esc(td.ticker)} · ${esc(customCf.bull)}/${esc(customCf.total)} Phương pháp Mua</h3>
              </div>
              <span class="mm-pill ${cTone}">${esc(customCf.action)}</span>
            </div>

            <div class="tr-score-row">
              <div class="tr-score-box tone-${cTone}">
                <span>Điểm Trading</span>
                <strong class="mono">${esc(customCf.score)}/100</strong>
              </div>
              <div class="tr-score-box">
                <span>Vol / MA20</span>
                <strong class="mono">${esc(fmtNum(pr.vol_ratio, 2))}x</strong>
              </div>
              <div class="tr-score-box">
                <span>RSI(14)</span>
                <strong class="mono">${esc(fmtNum(pr.rsi14, 1))}</strong>
              </div>
              <div class="tr-score-box">
                <span>Mẫu hình Nến</span>
                <strong style="font-size:0.78rem">${esc(pr.candle_pattern ? pr.candle_pattern.label : "Trung tính")}</strong>
              </div>
            </div>

            ${cf.macro_guard ? `<div class="tr-macro-warn">⚠️ ${esc(cf.macro_guard)}</div>` : ""}

            <div class="tr-levels">
              <div class="tr-lv entry"><span>Vùng Mua (Entry)</span><strong class="mono">${esc(fmtNum(tp.entry))}</strong></div>
              <div class="tr-lv sl"><span>Cắt lỗ (Stop-Loss)</span><strong class="mono">${esc(fmtNum(tp.stop_loss))} (${esc(fmtSigned(tp.sl_pct, 1, "%"))})</strong></div>
              <div class="tr-lv tp"><span>Chốt lời 1 (TP1)</span><strong class="mono">${esc(fmtNum(tp.tp1))} (+${esc(fmtNum(tp.tp1_pct, 1))}%)</strong></div>
              <div class="tr-lv tp"><span>Chốt lời 2 (TP2)</span><strong class="mono">${esc(fmtNum(tp.tp2))} (+${esc(fmtNum(tp.tp2_pct, 1))}%)</strong></div>
              <div class="tr-lv"><span>Tỷ lệ Rủi ro/Lợi nhuận</span><strong class="mono">${esc(fmtNum(tp.rr_ratio, 1))} : 1</strong></div>
              <div class="tr-lv"><span>Hỗ trợ / Kháng cự 20p</span><strong class="mono">${esc(fmtNum(tp.support_20))} / ${esc(fmtNum(tp.resist_20))}</strong></div>
            </div>

            <div class="mm-detail-actions mt-sm">
              <button type="button" class="mm-jump-btn" data-open-bctc="${esc(td.ticker)}">📄 Soi BCTC ${esc(td.ticker)} ↗</button>
              <button type="button" class="mm-jump-btn" data-open-wyckoff="${esc(td.ticker)}">📈 Soi Wyckoff ${esc(td.ticker)} ↗</button>
            </div>
          </div>
        </div>

        <div class="panel mt-sm">
          <div class="panel-head compact">
            <div>
              <h3 class="panel-title">Tùy chọn Bộ Phương pháp Kỹ thuật Tìm Điểm Chung cho ${esc(td.ticker)}</h3>
              <p class="panel-sub">Bấm bật/tắt từng trường phái — hệ thống tự tính lại Điểm Chung &amp; Nhận định theo đúng gu của bạn</p>
            </div>
            <span class="source-tag">Cập nhật ${esc(td.updated_at_vn || "")}</span>
          </div>
          <div class="tr-picker-row">${pickerHtml}</div>
          <div class="tr-methods-grid">${methodsHtml}</div>
        </div>`;
    } else if (td && td.error) {
      detailHtml = `<div class="mm-empty">${esc(td.error)}</div>`;
    }

    mount.innerHTML = `
      <section class="section">
        <div class="cockpit-header">
          <div>
            <span class="eyebrow">TRADING NGẮN HẠN PRO · EMA 34/89/200 &amp; RADAR CỰC XẤU</span>
            <h1 class="cockpit-title">Biểu đồ Nến · Chiến lược Đánh Sóng &amp; Bộ lọc 20 CP Thanh khoản</h1>
          </div>
          <form id="tr-search-form" class="tr-search-form">
            <input type="text" id="tr-ticker-input" class="mm-search-input" maxlength="10" placeholder="Nhập mã bất kỳ (VD: TCB, PVS, HAH)..." value="${esc(state.ticker)}" />
            <button type="submit" class="mm-act-btn primary">🔍 Phân tích</button>
            <button type="button" class="mm-act-btn" id="tr-rescan-btn">↻ Quét lại 20 CP</button>
          </form>
        </div>

        ${detailHtml}

        <div class="panel mt-sm">
          <div class="panel-head compact">
            <div>
              <h3 class="panel-title">Bộ lọc 20 Cổ phiếu Trading Ngắn hạn (Xếp theo Điểm Chung &amp; Cờ Cực Xấu)</h3>
              <p class="panel-sub">Bấm vào bất kỳ mã nào để mở ngay Biểu đồ Nến EMA 34/89/200 &amp; Radar Cực Xấu</p>
            </div>
            <span class="source-tag">${sd ? `${sd.count} mã · ${sd.strong_count} mã ≥3/5 · ${sd.danger_count || 0} mã CỰC XẤU` : "Đang quét 20 CP..."}</span>
          </div>

          <div class="vrs-filter-row">
            <button type="button" class="mm-filter-btn ${state.scanFilter === "all" ? "active" : ""}" data-tr-sfilter="all">Tất cả (${scanItems.length})</button>
            <button type="button" class="mm-filter-btn ${state.scanFilter === "wave" ? "active" : ""}" data-tr-sfilter="wave">🟢 Sóng chuẩn (EMA34&gt;89)</button>
            <button type="button" class="mm-filter-btn ${state.scanFilter === "danger" ? "active" : ""}" data-tr-sfilter="danger">🔴 CỰC XẤU (Tránh/Bán)</button>
            <button type="button" class="mm-filter-btn ${state.scanFilter === "pullback" ? "active" : ""}" data-tr-sfilter="pullback">🔄 Pullback EMA34/89</button>
            <button type="button" class="mm-filter-btn ${state.scanFilter === "breakout" ? "active" : ""}" data-tr-sfilter="breakout">⚡ Breakout / Vol nổ</button>
          </div>

          <div class="table-wrap">
            <table class="data-table vrs-table">
              <thead>
                <tr>
                  <th>Mã CP</th>
                  <th>Giá</th>
                  <th>1 Phiên</th>
                  <th>Vol/MA20</th>
                  <th>Phân phối 15p</th>
                  <th>Radar Cực Xấu</th>
                  <th>Điểm chung (5 PP)</th>
                  <th>Điểm</th>
                  <th>Chiến lược</th>
                  <th>Stop-Loss</th>
                  <th>TP1</th>
                </tr>
              </thead>
              <tbody>
                ${
                  state.scanLoading && !scanItems.length
                    ? `<tr><td colspan="11" style="text-align:center;padding:18px">Đang quét 20 cổ phiếu thanh khoản cao qua EMA 34/89/100/200 &amp; Radar Cực Xấu...</td></tr>`
                    : scanRowsHtml || `<tr><td colspan="11" style="text-align:center;padding:18px">Không có mã nào khớp bộ lọc hiện tại.</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>
      </section>
    `;

    if (td && td.available) {
      requestAnimationFrame(() => renderCandlestickChart(td));
    }
  }

  function loadTicker(ticker) {
    const tk = String(ticker || "").trim().toUpperCase();
    if (!tk) return;
    state.ticker = tk;
    state.tickerLoading = true;
    state.tickerData = null;
    renderUI();
    fetch(`/api/trading/analyze/${encodeURIComponent(tk)}`)
      .then((r) => r.json())
      .then((json) => {
        state.tickerData = json;
      })
      .catch(() => {
        state.tickerData = { available: false, error: `Không kết nối được dữ liệu nến cho ${tk}.` };
      })
      .finally(() => {
        state.tickerLoading = false;
        renderUI();
      });
  }

  function loadScanner(force = false) {
    const pref = !force && window.__vimoPrefetch?.trading_scan;
    if (pref && pref.data && pref.data.available) {
      state.scanData = pref.data;
      if (!state.tickerData && !state.tickerLoading && pref.data.items && pref.data.items.length) {
        loadTicker(pref.data.items[0].ticker);
        return;
      }
      renderUI();
      return;
    }
    if (state.scanLoading) return;
    state.scanLoading = true;
    renderUI();
    fetch(`/api/trading/scan?force=${force ? "1" : "0"}`)
      .then((r) => r.json())
      .then((json) => {
        if (json && json.available) {
          state.scanData = json;
          window.__vimoPrefetch = window.__vimoPrefetch || {};
          window.__vimoPrefetch.trading_scan = { ts: Date.now(), data: json };
          if (!state.tickerData && !state.tickerLoading && json.items && json.items.length) {
            loadTicker(json.items[0].ticker);
            return;
          }
        }
      })
      .catch(() => {})
      .finally(() => {
        state.scanLoading = false;
        renderUI();
      });
  }

  document.addEventListener("submit", (e) => {
    if (e.target && e.target.id === "tr-search-form") {
      e.preventDefault();
      const inp = document.getElementById("tr-ticker-input");
      if (inp && inp.value.trim()) loadTicker(inp.value.trim());
    }
  });

  document.addEventListener("click", (e) => {
    const pick = e.target.closest("[data-tr-pick]");
    if (pick && pick.dataset.trPick) {
      loadTicker(pick.dataset.trPick);
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    const osc = e.target.closest("[data-tr-osc]");
    if (osc && osc.dataset.trOsc) {
      state.oscMode = osc.dataset.trOsc;
      renderUI();
      return;
    }
    const sf = e.target.closest("[data-tr-sfilter]");
    if (sf && sf.dataset.trSfilter) {
      state.scanFilter = sf.dataset.trSfilter;
      renderUI();
      return;
    }
    const tm = e.target.closest("[data-tr-toggle-method]");
    if (tm && tm.dataset.trToggleMethod) {
      const id = tm.dataset.trToggleMethod;
      if (state.selectedMethods.has(id)) {
        if (state.selectedMethods.size > 1) state.selectedMethods.delete(id);
      } else {
        state.selectedMethods.add(id);
      }
      renderUI();
      return;
    }
    if (e.target.closest("#tr-rescan-btn")) {
      loadScanner(true);
    }
  });

  window.addEventListener("resize", () => {
    if (state.chart && !state.chart.isDisposed()) state.chart.resize();
  });

  window.TradingModule = {
    onShow() {
      if (!state.initialized) {
        state.initialized = true;
        loadScanner(false);
        loadTicker(state.ticker);
      } else {
        renderUI();
      }
    },
    openTicker(tk) {
      state.initialized = true;
      if (!state.scanData) loadScanner(false);
      loadTicker(tk);
    },
    resize() {
      if (state.chart && !state.chart.isDisposed()) state.chart.resize();
    },
  };
})();
