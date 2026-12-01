/* ============================================================================
 * VĨ MÔ PULSE — Short-Term Trading Pro Module (v19)
 * 3-Pane Candlestick Chart (Candles + EMA9/20/50 + BB + Entry/SL/TP lines,
 * Volume + MA20, RSI14 / MACD toggle) + 5-Method Confluence Matrix
 * + Quantitative Trade Plan + Liquid VN Stock Scanner.
 * ============================================================================ */

(function () {
  "use strict";

  const state = {
    ticker: "CTG",
    oscMode: "rsi", // "rsi" | "macd"
    scanFilter: "all", // "all" | "strong" | "breakout" | "oversold"
    selectedMethods: new Set(["ema", "macd", "rsi_bb", "vol_pa", "rr_sr"]),
    scanData: null,
    scanLoading: false,
    tickerData: null,
    tickerLoading: false,
    chart: null,
    initialized: false,
  };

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
    let action = "THEO DÕI (CHỜ ĐIỂM CHUNG)";
    let tone = "amber";
    if (ratio >= 0.75 && score >= 74) {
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
    const pr = td.price || {};
    const tp = td.trade_plan || {};
    const tags = (td.confluence && td.confluence.tags) || [];
    const dash = window.__vimoLatestDash || {};
    const mScore = (dash.strategy && dash.strategy.total_score) ?? null;
    const eg = (dash.strategy && dash.strategy.event_guard) || {};

    let wavePhase = "Pha tích lũy / đi ngang chờ xác nhận dòng tiền";
    if (tags.includes("BREAKOUT_20D")) wavePhase = "Sóng đẩy Breakout vượt đỉnh 20 phiên kèm dòng tiền nổ — nhịp đánh theo đà mạnh nhất";
    else if (tags.includes("PULLBACK_EMA20")) wavePhase = "Sóng hồi kỹ thuật về EMA20 trong xu hướng tăng — điểm mua kéo ngược có tỷ lệ R:R tối ưu";
    else if (tags.includes("OVERSOLD_RSI")) wavePhase = "Sóng hồi bắt đáy quá bán (RSI thấp sát dải dưới BB) — chỉ phù hợp lướt nhanh T+2.5";
    else if (customCf.tone === "rose") wavePhase = "Pha đè giá / suy yếu ngắn hạn — lực cung đang áp đảo, tránh bắt dao rơi";
    else if (customCf.tone === "emerald") wavePhase = "Pha đẩy giá ngắn hạn đang hình thành với sự đồng thuận từ các chỉ báo bạn chọn";

    let macroLine = "Chưa đồng bộ điểm Vĩ mô — ưu tiên quản trị rủi ro chuẩn 1–2% tài khoản mỗi lệnh.";
    if (mScore !== null) {
      if (mScore < 45 || eg.level === "CRITICAL") {
        macroLine = `Vĩ mô hiện đang PHÒNG THỦ (${mScore}/100${eg.has_upcoming_event ? ` · cận FOMC ${eg.event_date_vn}` : ""}): Dù kỹ thuật đẹp cũng chỉ giải ngân thăm dò ≤ 15–20% tỷ trọng, tuyệt đối không dùng margin và không gồng lỗ.`;
      } else if (mScore >= 62) {
        macroLine = `Vĩ mô đang THUẬN LỢI (${mScore}/100): Có thể tự tin đánh theo sóng đẩy, nâng tỷ trọng từng phần khi giá vượt cản kèm Volume > 1.3x MA20.`;
      } else {
        macroLine = `Vĩ mô ở trạng thái PHÂN HÓA (${mScore}/100): Chỉ chọn lọc cổ phiếu có điểm chung ≥ 3 phương pháp, mua ở vùng hỗ trợ thay vì mua đuổi phiên xanh mạnh.`;
      }
    }

    const planLine = customCf.tone === "rose"
      ? `Kịch bản hành động: Đứng ngoài quan sát hoặc hạ tỷ trọng khi hồi về vùng ${fmtNum(tp.resist_20)}. Chỉ xem xét lại khi giá lấy lại EMA20 kèm Volume cải thiện.`
      : `Kịch bản đánh sóng: Canh giải ngân quanh ${fmtNum(tp.entry)} (cắt lỗ dứt khoát nếu đóng cửa thủng ${fmtNum(tp.stop_loss)}, rủi ro ${fmtSigned(tp.sl_pct, 1, "%")}); chốt lời từng phần tại TP1 ${fmtNum(tp.tp1)} (+${fmtNum(tp.tp1_pct, 1)}%) và TP2 ${fmtNum(tp.tp2)} (R:R ${fmtNum(tp.rr_ratio, 1)}:1).`;

    return { wavePhase, macroLine, planLine };
  }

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
    // ECharts candlestick format: [open, close, low, high]
    const ohlc = bars.map((b) => [b.open, b.close, b.low, b.high]);
    const vols = bars.map((b) => ({
      value: b.volume,
      itemStyle: { color: b.close >= b.open ? "rgba(16,185,129,0.65)" : "rgba(244,63,94,0.65)" },
    }));
    const ema9 = bars.map((b) => b.ema9);
    const ema20 = bars.map((b) => b.ema20);
    const ema50 = bars.map((b) => b.ema50);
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
        data: ["Nến giá", "EMA 9", "EMA 20", "EMA 50", "BB Trên", "BB Dưới"],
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
        { type: "inside", xAxisIndex: [0, 1, 2], start: 35, end: 100 },
        { type: "slider", xAxisIndex: [0, 1, 2], top: "95%", height: 14, start: 35, end: 100 },
      ],
      series: [
        {
          name: "Nến giá",
          type: "candlestick",
          data: ohlc,
          itemStyle: { color: "#10b981", color0: "#f43f5e", borderColor: "#10b981", borderColor0: "#f43f5e" },
          markLine: { silent: true, symbol: "none", data: markLines },
        },
        { name: "EMA 9", type: "line", data: ema9, showSymbol: false, lineStyle: { width: 1.4, color: "#38bdf8" } },
        { name: "EMA 20", type: "line", data: ema20, showSymbol: false, lineStyle: { width: 1.8, color: "#fbbf24" } },
        { name: "EMA 50", type: "line", data: ema50, showSymbol: false, lineStyle: { width: 1.8, color: "#a855f7" } },
        { name: "BB Trên", type: "line", data: bbUp, showSymbol: false, lineStyle: { width: 1, type: "dotted", color: "rgba(148,163,184,0.55)" } },
        { name: "BB Dưới", type: "line", data: bbLo, showSymbol: false, lineStyle: { width: 1, type: "dotted", color: "rgba(148,163,184,0.55)" } },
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
      if (state.scanFilter === "strong") return it.bull_count >= 3;
      if (state.scanFilter === "breakout") return (it.tags || []).includes("BREAKOUT_20D") || (it.tags || []).includes("VOL_SURGE") || it.vol_ratio >= 1.4;
      if (state.scanFilter === "oversold") return (it.rsi14 !== null && it.rsi14 < 40) || (it.tags || []).includes("OVERSOLD_RSI");
      return true;
    });

    const scanRowsHtml = filteredScan
      .map((it) => {
        const toneCls = it.tone === "emerald" ? "good" : it.tone === "rose" ? "bad" : "warn";
        const chgCls = it.chg_1d_pct > 0 ? "up" : it.chg_1d_pct < 0 ? "down" : "";
        const dots = (it.methods_summary || [])
          .map((m) => `<span title="${esc(m.name)}: ${esc(m.signal)}">${m.signal === "BUY" ? "🟢" : m.signal === "SELL" ? "🔴" : "🟠"}</span>`)
          .join("");
        return `
          <tr class="${it.ticker === state.ticker ? "vrs-row-active" : ""}" data-tr-pick="${esc(it.ticker)}" style="cursor:pointer">
            <td><strong>${esc(it.ticker)}</strong></td>
            <td class="mono">${esc(fmtNum(it.close))}</td>
            <td class="mono ${chgCls}">${esc(fmtSigned(it.chg_1d_pct, 2, "%"))}</td>
            <td class="mono">${esc(fmtNum(it.vol_ratio, 2))}x</td>
            <td class="mono">${esc(fmtNum(it.rsi14, 1))}</td>
            <td class="mono"><strong>${esc(it.bull_count)}/${esc(it.total_methods)}</strong> ${dots}</td>
            <td class="mono"><strong>${esc(it.score)}</strong></td>
            <td><span class="mm-pill ${toneCls}">${esc(it.action)}</span></td>
            <td class="mono">${esc(fmtNum(it.stop_loss))} (${esc(fmtSigned(it.sl_pct, 1, "%"))})</td>
            <td class="mono">${esc(fmtNum(it.tp1))} (+${esc(fmtNum(it.tp1_pct, 1))}%)</td>
            <td class="mono">${esc(fmtNum(it.rr_ratio, 1))}:1</td>
          </tr>`;
      })
      .join("");

    let detailHtml = `<div class="vimo-loading-box"><span class="vimo-spinner"></span><span>Đang tải biểu đồ nến &amp; 5 phương pháp kỹ thuật cho <strong>${esc(state.ticker)}</strong>...</span></div>`;
    if (td && td.available) {
      const cf = td.confluence || {};
      const customCf = computeCustomConfluence(td);
      const expert = buildExpertWaveCommentary(td, customCf);
      const pr = td.price || {};
      const tp = td.trade_plan || {};
      const cTone = customCf.tone === "emerald" ? "good" : customCf.tone === "rose" ? "bad" : "warn";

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

      detailHtml = `
        <div class="tr-expert-card tone-${cTone}">
          <div class="tr-expert-head">
            <div>
              <span class="eyebrow">🎯 NHẬN ĐỊNH CHUYÊN GIA ĐÁNH THEO SÓNG × VĨ MÔ</span>
              <h3 class="panel-title">${esc(td.ticker)} · ${esc(customCf.bull)}/${esc(customCf.total)} Phương pháp bạn chọn ĐỒNG THUẬN</h3>
            </div>
            <span class="mm-pill ${cTone}">${esc(customCf.action)}</span>
          </div>
          <div class="tr-expert-grid">
            <div class="tr-exp-item"><strong>1. Nhịp sóng kỹ thuật:</strong> ${esc(expert.wavePhase)}</div>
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
                <p class="panel-sub">Nến OHLCV + EMA 9/20/50 + Bollinger Bands (20, 2σ) + Vạch Entry / Stop-Loss / TP1</p>
              </div>
              <div class="seg-group">
                <button type="button" class="seg-btn ${state.oscMode === "rsi" ? "active" : ""}" data-tr-osc="rsi">RSI (14)</button>
                <button type="button" class="seg-btn ${state.oscMode === "macd" ? "active" : ""}" data-tr-osc="macd">MACD (12,26,9)</button>
              </div>
            </div>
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
                <span>ATR(14)</span>
                <strong class="mono">${esc(fmtNum(pr.atr14, 2))}</strong>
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
              <p class="panel-sub">Bấm bật/tắt từng trường phái bên dưới — hệ thống tự động tính lại Điểm Chung &amp; Nhận định theo đúng gu của bạn</p>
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
            <span class="eyebrow">TRADING NGẮN HẠN PRO · ĐA PHƯƠNG PHÁP KỸ THUẬT TÌM ĐIỂM CHUNG</span>
            <h1 class="cockpit-title">Biểu đồ Nến · Chiến lược T+ &amp; Bộ lọc Cổ phiếu Hội tụ</h1>
          </div>
          <form id="tr-search-form" class="tr-search-form">
            <input type="text" id="tr-ticker-input" class="mm-search-input" maxlength="10" placeholder="Nhập mã bất kỳ (VD: TCB, PVS, HAH)..." value="${esc(state.ticker)}" />
            <button type="submit" class="mm-act-btn primary">🔍 Phân tích</button>
            <button type="button" class="mm-act-btn" id="tr-rescan-btn">↻ Quét lại rổ CP</button>
          </form>
        </div>

        ${detailHtml}

        <div class="panel mt-sm">
          <div class="panel-head compact">
            <div>
              <h3 class="panel-title">Bộ lọc Cổ phiếu Trading Ngắn hạn Tốt nhất (Xếp theo Số Phương pháp Đồng thuận)</h3>
              <p class="panel-sub">Bấm vào bất kỳ dòng nào để mở ngay Biểu đồ Nến Nhật, 5 phương pháp &amp; Kế hoạch Entry / SL / TP</p>
            </div>
            <span class="source-tag">${sd ? `${sd.count} mã · ${sd.strong_count} mã ≥ 3/5 đồng thuận` : "Đang quét rổ thanh khoản..."}</span>
          </div>

          <div class="vrs-filter-row">
            <button type="button" class="mm-filter-btn ${state.scanFilter === "all" ? "active" : ""}" data-tr-sfilter="all">Tất cả (${scanItems.length})</button>
            <button type="button" class="mm-filter-btn ${state.scanFilter === "strong" ? "active" : ""}" data-tr-sfilter="strong">🟢 Đồng thuận ≥ 3/5</button>
            <button type="button" class="mm-filter-btn ${state.scanFilter === "breakout" ? "active" : ""}" data-tr-sfilter="breakout">⚡ Breakout / Vol nổ</button>
            <button type="button" class="mm-filter-btn ${state.scanFilter === "oversold" ? "active" : ""}" data-tr-sfilter="oversold">🔄 Quá bán RSI</button>
          </div>

          <div class="table-wrap">
            <table class="data-table vrs-table">
              <thead>
                <tr>
                  <th>Mã CP</th>
                  <th>Giá</th>
                  <th>1 Phiên</th>
                  <th>Vol/MA20</th>
                  <th>RSI(14)</th>
                  <th>Điểm chung (5 PP)</th>
                  <th>Điểm</th>
                  <th>Chiến lược</th>
                  <th>Stop-Loss</th>
                  <th>TP1</th>
                  <th>R:R</th>
                </tr>
              </thead>
              <tbody>
                ${
                  state.scanLoading && !scanItems.length
                    ? `<tr><td colspan="11" style="text-align:center;padding:18px">Đang quét 14 cổ phiếu thanh khoản cao qua 5 phương pháp kỹ thuật...</td></tr>`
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
          // Auto-select top confluence ticker on first load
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
