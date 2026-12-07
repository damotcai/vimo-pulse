/* ============================================================================
 * VĨ MÔ PULSE — Commercial Bank Deposit Rates & Rate vs Sector Chart Module
 * Renders inside Tab 3 (FedWatch & Lợi suất):
 *   1. Dual-Axis ECharts: VN Deposit 13M & Interbank ON vs VNREAL (BĐS), VNFIN,
 *      VNMAT, VNCONS, VNINDEX + 6.5% Real-Estate Stress Threshold & Pearson r.
 *   2. Live Commercial Bank Deposit Rates Table (Big4 vs TMCP, 3M/6M/12M/24M)
 *      with quick filters (All / Big4 / TMCP Top / >= 6.0%).
 * ============================================================================ */

(function () {
  "use strict";

  const state = {
    selectedSector: "VNREAL",
    bankFilter: "all", // "all" | "BIG4" | "TMCP_TOP" | "ABOVE6"
    chart: null,
    lastData: null,
  };

  function esc(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtPct(v, d = 2) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    return Number(v).toFixed(d) + "%";
  }

  function fmtSigned(v, d = 2, suf = "%") {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    return (n > 0 ? "+" : "") + n.toFixed(d) + suf;
  }

  function isLight() {
    return document.documentElement.getAttribute("data-theme") === "light";
  }

  function renderChart(secObj) {
    const el = document.getElementById("chart-vn-rate-vs-sector");
    if (!el || !window.echarts || !secObj || !(secObj.series || []).length) return;

    if (state.chart && !state.chart.isDisposed()) {
      state.chart.dispose();
    }
    state.chart = window.echarts.init(el);

    const light = isLight();
    const ink = light ? "#334155" : "#cbd5e1";
    const gridLine = light ? "rgba(15,23,42,0.08)" : "rgba(148,163,184,0.12)";
    const series = secObj.series;
    const dates = series.map((p) => p.date);
    const closes = series.map((p) => p.close);
    const dep13 = series.map((p) => p.deposit_13m);
    const ibOn = series.map((p) => p.interbank_on);

    const sectorColor = secObj.code === "VNREAL" ? "#f43f5e"
      : secObj.code === "VNFIN" ? "#38bdf8"
      : secObj.code === "VNMAT" ? "#f59e0b"
      : secObj.code === "VNCONS" ? "#10b981"
      : "#a855f7";

    state.chart.setOption({
      animationDuration: 350,
      tooltip: {
        trigger: "axis",
        backgroundColor: light ? "rgba(255,255,255,0.96)" : "rgba(15,23,42,0.95)",
        borderColor: light ? "#cbd5e1" : "rgba(148,163,184,0.28)",
        textStyle: { color: light ? "#0f172a" : "#f1f5f9", fontSize: 12 },
      },
      legend: {
        top: 4,
        textStyle: { color: ink, fontSize: 12 },
      },
      grid: { left: 54, right: 62, top: 44, bottom: 34 },
      xAxis: {
        type: "category",
        data: dates.map((d) => (window.fmtDateVN ? window.fmtDateVN(d, true) : d)),
        axisLabel: { color: ink, fontSize: 11 },
        axisLine: { lineStyle: { color: gridLine } },
      },
      yAxis: [
        {
          type: "value",
          name: "Lãi suất (%/năm)",
          nameTextStyle: { color: ink, fontSize: 11 },
          axisLabel: { color: ink, formatter: "{value}%" },
          splitLine: { lineStyle: { color: gridLine } },
        },
        {
          type: "value",
          name: secObj.short,
          scale: true,
          nameTextStyle: { color: sectorColor, fontSize: 11, fontWeight: 700 },
          axisLabel: { color: sectorColor },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: "LS Huy động 13T (%)",
          type: "line",
          yAxisIndex: 0,
          data: dep13,
          smooth: true,
          showSymbol: false,
          lineStyle: { width: 2.5, color: "#fbbf24" },
          markLine: {
            silent: true,
            symbol: "none",
            label: { formatter: "Ngưỡng áp lực BĐS (6.5%)", color: "#f43f5e", fontSize: 11 },
            lineStyle: { color: "#f43f5e", type: "dashed", width: 1.4 },
            data: [{ yAxis: 6.5 }],
          },
        },
        {
          name: "LSLNH Qua đêm ON (%)",
          type: "line",
          yAxisIndex: 0,
          data: ibOn,
          smooth: true,
          showSymbol: false,
          lineStyle: { width: 1.5, type: "dotted", color: "#94a3b8" },
        },
        {
          name: secObj.name,
          type: "line",
          yAxisIndex: 1,
          data: closes,
          smooth: true,
          showSymbol: false,
          lineStyle: { width: 2.6, color: sectorColor },
          areaStyle: {
            color: {
              type: "linear",
              x: 0, y: 0, x2: 0, y2: 1,
              colorStops: [
                { offset: 0, color: sectorColor + "33" },
                { offset: 1, color: sectorColor + "02" },
              ],
            },
          },
        },
      ],
    });
  }

  function render(dashData) {
    const mount = document.getElementById("vn-rates-sector-mount");
    if (!mount || !dashData) return;
    state.lastData = dashData;

    const payload = dashData.vn_bank_sector_rates || {};
    if (!payload.available) {
      mount.innerHTML = `
        <section class="section">
          <div class="panel">
            <div class="panel-head compact">
              <h3 class="panel-title">Lãi suất Ngân hàng Thương mại &amp; Biểu đồ Lãi suất vs BĐS / Ngành</h3>
              <span class="source-tag">Đang đồng bộ...</span>
            </div>
            <p class="panel-sub">Bấm nút <strong>Cập nhật</strong> ở góc trên phải để tải bảng lãi suất huy động 28 NHTM (CafeF) và chuỗi lịch sử BĐS (VNREAL) / Ngân hàng (VNFIN) / Thép (VNMAT).</p>
          </div>
        </section>`;
      return;
    }

    const cb = payload.commercial_banks || {};
    const sum = cb.summary || {};
    const ladder = cb.rate_ladder || {};
    const banks = cb.banks || [];
    const srcDate = cb.source_date_vn || payload.updated_at_vn || "";
    const rvs = payload.rate_vs_sectors || {};
    const sectors = rvs.sectors || {};
    const scorecard = rvs.scorecard || [];

    const activeSec = sectors[state.selectedSector] || sectors.VNREAL || Object.values(sectors)[0];
    if (activeSec) state.selectedSector = activeSec.code;

    const secBtnsHtml = scorecard
      .map(
        (sc) =>
          `<button type="button" class="seg-btn ${sc.code === state.selectedSector ? "active" : ""}" data-vrs-sector="${esc(sc.code)}">${esc(sc.short)}</button>`
      )
      .join("");

    const scorecardRows = scorecard
      .map((sc) => {
        const rDep = sc.corr_deposit_13m;
        const rCls = rDep !== null && rDep <= -0.35 ? "down" : rDep !== null && rDep >= 0.35 ? "up" : "";
        const chgCls = sc.chg_3m_pct > 0 ? "up" : sc.chg_3m_pct < 0 ? "down" : "";
        return `
          <tr class="${sc.code === state.selectedSector ? "vrs-row-active" : ""}" data-vrs-sector="${esc(sc.code)}" style="cursor:pointer">
            <td><strong>${esc(sc.name)}</strong></td>
            <td class="mono">${esc(sc.latest_close)}</td>
            <td class="mono ${chgCls}">${esc(fmtSigned(sc.chg_3m_pct, 1, "%"))}</td>
            <td class="mono ${rCls}">${rDep !== null && rDep !== undefined ? esc(rDep.toFixed(2)) : "—"}</td>
            <td><span class="vrs-sens-tag">${esc(sc.sensitivity)}</span></td>
            <td class="vrs-note-cell">${esc(sc.note)}</td>
          </tr>`;
      })
      .join("");

    // Filter commercial banks
    const filteredBanks = banks.filter((b) => {
      if (state.bankFilter === "BIG4") return b.group === "BIG4";
      if (state.bankFilter === "TMCP_TOP") return b.group === "TMCP_TOP";
      if (state.bankFilter === "ABOVE6") return b.m12 !== null && b.m12 >= 6.0;
      return true;
    });

    const bankRowsHtml = filteredBanks
      .map((b) => {
        const grpLabel = b.group === "BIG4" ? "Big4" : b.group === "TMCP_TOP" ? "TMCP Lớn" : "TMCP";
        const grpCls = b.group === "BIG4" ? "big4" : b.group === "TMCP_TOP" ? "top" : "other";
        const cellCls = (v) => (v !== null && v >= 6.0 ? "vrs-rate-hot" : v !== null && v >= 5.5 ? "vrs-rate-warm" : "");
        return `
          <tr>
            <td><strong>${esc(b.bank)}</strong> <span class="vrs-grp ${grpCls}">${grpLabel}</span></td>
            <td class="mono ${cellCls(b.m3)}">${esc(fmtPct(b.m3))}</td>
            <td class="mono ${cellCls(b.m6)}">${esc(fmtPct(b.m6))}</td>
            <td class="mono ${cellCls(b.m12)}"><strong>${esc(fmtPct(b.m12))}</strong></td>
            <td class="mono ${cellCls(b.m24)}">${esc(fmtPct(b.m24))}</td>
          </tr>`;
      })
      .join("");

    const toneCls = sum.tone === "rose" ? "bad" : sum.tone === "emerald" ? "good" : "warn";

    mount.innerHTML = `
      <section class="section">
        <div class="section-head">
          <div>
            <span class="eyebrow">CHU KỲ LÃI SUẤT VIỆT NAM × NGÀNH NHẠY CẢM (BĐS · BANK · THÉP · TIÊU DÙNG)</span>
            <h2 class="section-title">Biểu đồ Lãi suất VN vs Bất động sản &amp; Bảng Lãi suất Ngân hàng Thương mại</h2>
          </div>
          <div class="seg-group">${secBtnsHtml}</div>
        </div>

        <div class="panel">
          <div class="panel-head compact">
            <div>
              <h3 class="panel-title">Đối chiếu 2 trục: Lãi suất Huy động 13T &amp; LSLNH ON vs ${esc(activeSec ? activeSec.name : "VNREAL")}</h3>
              <p class="panel-sub">${esc(activeSec ? activeSec.note : "")}</p>
            </div>
            <span class="source-tag">VNDirect · NHNN · ${esc(payload.updated_at_vn || "")}</span>
          </div>
          <div class="chart-box chart-lg mt-sm" id="chart-vn-rate-vs-sector"></div>

          <div class="table-wrap mt-sm">
            <table class="data-table vrs-table">
              <thead>
                <tr>
                  <th>Nhóm Ngành (Bấm để xem biểu đồ)</th>
                  <th>Điểm số</th>
                  <th>3 Tháng</th>
                  <th>Tương quan LS 13T (r)</th>
                  <th>Độ nhạy LS</th>
                  <th>Cơ chế tác động thực tế</th>
                </tr>
              </thead>
              <tbody>${scorecardRows}</tbody>
            </table>
          </div>
        </div>

        <div class="panel mt-sm">
          <div class="panel-head compact">
            <div>
              <h3 class="panel-title">Bảng Lãi suất Tiết kiệm / Huy động tại quầy (28 NHTM · Cập nhật ${esc(srcDate)})</h3>
              <p class="panel-sub">${esc(sum.detail || "So sánh lãi suất niêm yết tại quầy kỳ hạn 3T · 6T · 12T · 24T.")}</p>
            </div>
            <span class="mm-pill ${toneCls}">${esc(sum.verdict || "Đang theo dõi")}</span>
          </div>

          ${
            ladder.lending_bds_low
              ? `<div class="vrs-ladder">
                  <div class="vrs-lad-step">
                    <span class="vrs-lad-tag">NẤC 1 · NIÊM YẾT TẠI QUẦY (12T)</span>
                    <strong class="mono">${esc(fmtPct(ladder.counter_big4_12m))} – ${esc(fmtPct(ladder.counter_max_12m))}</strong>
                    <span class="vrs-lad-sub">Biểu công bố đại trà tại quầy (CafeF ngày ${esc(srcDate)})</span>
                  </div>
                  <div class="vrs-lad-arrow" aria-hidden="true">→</div>
                  <div class="vrs-lad-step">
                    <span class="vrs-lad-tag">NẤC 2 · ONLINE / THỰC TẾ (+0.6%)</span>
                    <strong class="mono">${esc(fmtPct(ladder.online_est_low))} – ${esc(fmtPct(ladder.online_est_high))}</strong>
                    <span class="vrs-lad-sub">Gửi online, CD &amp; thỏa thuận hút tiền gửi thực tế</span>
                  </div>
                  <div class="vrs-lad-arrow" aria-hidden="true">→</div>
                  <div class="vrs-lad-step hot">
                    <span class="vrs-lad-tag">NẤC 3 · LÃI VAY THẢ NỔI BĐS (+3.8% NIM)</span>
                    <strong class="mono">${esc(fmtPct(ladder.lending_bds_low))} – ${esc(fmtPct(ladder.lending_bds_high))}</strong>
                    <span class="vrs-lad-sub">${esc(ladder.bds_zone || "")}</span>
                  </div>
                </div>
                <div class="vrs-media-note">ℹ️ ${esc(ladder.media_note || "")}</div>`
              : ""
          }

          <div class="vrs-kpi-strip">
            <div class="vrs-kpi">
              <span>Big4 TB (12T)</span>
              <strong class="mono">${esc(fmtPct(sum.big4_avg_12m))}</strong>
            </div>
            <div class="vrs-kpi">
              <span>TMCP TB (12T)</span>
              <strong class="mono">${esc(fmtPct(sum.tmcp_avg_12m))}</strong>
            </div>
            <div class="vrs-kpi">
              <span>Chênh TMCP – Big4</span>
              <strong class="mono">${esc(fmtSigned(sum.spread_tmcp_big4_12m, 2, "%"))}</strong>
            </div>
            <div class="vrs-kpi ${sum.banks_above_6pct_count >= 3 ? "hot" : ""}">
              <span>Số Bank ≥ 6.0% (12T)</span>
              <strong class="mono">${esc(sum.banks_above_6pct_count ?? 0)} / ${esc(sum.total_banks ?? 0)}</strong>
            </div>
            <div class="vrs-kpi">
              <span>Cao nhất (12T)</span>
              <strong class="mono">${sum.highest_12m ? `${esc(sum.highest_12m.bank)} (${esc(fmtPct(sum.highest_12m.rate))})` : "—"}</strong>
            </div>
          </div>

          <div class="vrs-filter-row">
            <button type="button" class="mm-filter-btn ${state.bankFilter === "all" ? "active" : ""}" data-vrs-bfilter="all">Tất cả (${banks.length})</button>
            <button type="button" class="mm-filter-btn ${state.bankFilter === "BIG4" ? "active" : ""}" data-vrs-bfilter="BIG4">🏛️ Big4</button>
            <button type="button" class="mm-filter-btn ${state.bankFilter === "TMCP_TOP" ? "active" : ""}" data-vrs-bfilter="TMCP_TOP">🏦 TMCP Lớn</button>
            <button type="button" class="mm-filter-btn ${state.bankFilter === "ABOVE6" ? "active" : ""}" data-vrs-bfilter="ABOVE6">🔴 ≥ 6.0% (12T)</button>
          </div>

          <div class="table-wrap vrs-bank-scroll">
            <table class="data-table vrs-table">
              <thead>
                <tr>
                  <th>Ngân hàng Thương mại</th>
                  <th>3 Tháng</th>
                  <th>6 Tháng</th>
                  <th>12 Tháng</th>
                  <th>24 Tháng</th>
                </tr>
              </thead>
              <tbody>${bankRowsHtml || `<tr><td colspan="5" style="text-align:center">Không có ngân hàng nào khớp bộ lọc.</td></tr>`}</tbody>
            </table>
          </div>
          <div class="panel-footnote">Nguồn: CafeF (Biểu lãi suất huy động niêm yết NHTM) · Ô tô đỏ là kỳ hạn ≥ 6.0%/năm — ngưỡng bắt đầu tạo áp lực mạnh lên lãi suất cho vay BĐS.</div>
        </div>

        ${(() => {
          const sp = payload.credit_spectrum;
          if (!sp) return "";
          const pol = sp.policy || {};
          const mtg = sp.mortgage || {};
          const corp = sp.corporate_loan || {};
          const bond = sp.corporate_bond || {};
          const cc = sp.credit_card || {};
          const cons = sp.consumer_loan || {};
          const pTone = pol.tone === "good" ? "good" : pol.tone === "bad" ? "bad" : "warn";
          return `
        <div class="panel mt-sm" id="sec-vn-credit-spectrum">
          <div class="panel-head compact">
            <div>
              <h3 class="panel-title">📊 Toàn cảnh 6 Nhóm Lãi suất Chi tiết Việt Nam (Điều hành · Mua nhà · Doanh nghiệp · Trái phiếu · Thẻ &amp; Tiêu dùng)</h3>
              <p class="panel-sub">Neo động trực tiếp theo lãi suất tái cấp vốn NHNN &amp; biểu huy động 28 NHTM thực tế — giúp đo chi phí vốn WACC và sức ép nợ xấu từng ngành</p>
            </div>
            <span class="mm-pill ${pTone}">${esc(pol.stance || "")}</span>
          </div>

          <!-- 1. Spread Chính sách & Lãi suất Thực -->
          <div class="vrs-kpi-strip" style="margin-bottom:12px">
            <div class="vrs-kpi">
              <span>LS Tái cấp vốn NHNN</span>
              <strong class="mono">${esc(fmtPct(pol.sbv_refinancing))}</strong>
            </div>
            <div class="vrs-kpi">
              <span>TK 12T Bình quân</span>
              <strong class="mono">${esc(fmtPct(pol.avg_deposit_12m))}</strong>
            </div>
            <div class="vrs-kpi ${pol.policy_spread < -1.0 ? "hot" : ""}">
              <span>Spread Chính sách (TCV – TK12T)</span>
              <strong class="mono">${esc(fmtSigned(pol.policy_spread, 2, "%"))}</strong>
            </div>
            <div class="vrs-kpi">
              <span>Lãi suất Thực (TK12T – CPI ${esc(pol.vn_cpi_yoy)}%)</span>
              <strong class="mono" style="color:${pol.real_deposit_rate >= 1.5 ? "#34d399" : "#fbbf24"}">${esc(fmtSigned(pol.real_deposit_rate, 2, "%"))}</strong>
            </div>
          </div>

          <!-- 2..6. Grid 5 Khối Lãi suất Chi tiết + Hộp giải thích thu gọn -->
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px">
            <div style="padding:14px;border-radius:12px;border:1px solid var(--border);background:var(--bg-card)">
              <div style="font-weight:800;font-size:13.5px;margin-bottom:8px">🏠 Lãi suất Cho vay Mua nhà</div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;font-size:12.5px">
                <div><span style="color:var(--text-muted)">Big4 12T:</span> <strong class="mono" style="color:#34d399">${esc(fmtPct(mtg.big4_12m))}</strong></div>
                <div><span style="color:var(--text-muted)">Big4 24T:</span> <strong class="mono">${esc(fmtPct(mtg.big4_24m))}</strong></div>
                <div><span style="color:var(--text-muted)">TMCP 12T:</span> <strong class="mono" style="color:#fbbf24">${esc(fmtPct(mtg.tmcp_12m))}</strong></div>
                <div><span style="color:var(--text-muted)">TMCP 24T:</span> <strong class="mono" style="color:#fb7185">${esc(fmtPct(mtg.tmcp_24m))}</strong></div>
              </div>
              <div style="font-size:11.5px;color:var(--text-muted);margin-top:6px">Thả nổi sau ưu đãi: ${esc(mtg.floating_margin)}</div>
              <details style="margin-top:8px;font-size:12px;color:var(--text-muted)">
                <summary style="cursor:pointer;color:var(--accent);font-weight:600">📖 Giải thích &amp; Ngưỡng cho nhà đầu tư BĐS</summary>
                <div style="margin-top:6px;line-height:1.5">
                  • <strong>Dùng khi nào:</strong> So sánh lực cầu mua nhà ở thực &amp; áp lực trả nợ người mua nhà.<br/>
                  • <strong>Ngưỡng:</strong> &lt;10% 🟢 kích cầu BĐS mạnh · 10–12% ⚠️ trung tính · &gt;13% 🔴 đóng băng thanh khoản BĐS.
                </div>
              </details>
            </div>

            <div style="padding:14px;border-radius:12px;border:1px solid var(--border);background:var(--bg-card)">
              <div style="font-weight:800;font-size:13.5px;margin-bottom:8px">🏢 Lãi suất Cho vay Doanh nghiệp</div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;font-size:12.5px">
                <div><span style="color:var(--text-muted)">Ngắn hạn (&lt;1N):</span> <strong class="mono" style="color:#38bdf8">${esc(fmtPct(corp.short_term))}</strong></div>
                <div><span style="color:var(--text-muted)">Dài hạn (&gt;1N):</span> <strong class="mono" style="color:#fbbf24">${esc(fmtPct(corp.long_term))}</strong></div>
              </div>
              <div style="font-size:11.5px;color:var(--text-muted);margin-top:6px">Biên SME / ngành rủi ro: ${esc(corp.sme_premium)}</div>
              <details style="margin-top:8px;font-size:12px;color:var(--text-muted)">
                <summary style="cursor:pointer;color:var(--accent);font-weight:600">📖 Giải thích &amp; Ngưỡng chi phí vốn (WACC)</summary>
                <div style="margin-top:6px;line-height:1.5">
                  • <strong>Dùng khi nào:</strong> Đo trực tiếp gánh nặng chi phí lãi vay của DN sản xuất, thép, bán lẻ trên sàn.<br/>
                  • <strong>Ngưỡng:</strong> Khi lãi vay dài hạn &gt;11%, tránh DN có tỷ lệ Nợ vay / VCSH &gt; 1.2x.
                </div>
              </details>
            </div>

            <div style="padding:14px;border-radius:12px;border:1px solid var(--border);background:var(--bg-card)">
              <div style="font-weight:800;font-size:13.5px;margin-bottom:8px">📈 Lợi suất Trái phiếu Doanh nghiệp</div>
              <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px;font-size:12px">
                <div><span style="color:var(--text-muted)">Ngân hàng</span><br/><strong class="mono" style="color:#38bdf8">${esc(fmtPct(bond.bank_yield))}</strong></div>
                <div><span style="color:var(--text-muted)">BĐS</span><br/><strong class="mono" style="color:#fb7185">${esc(fmtPct(bond.bds_yield))}</strong></div>
                <div><span style="color:var(--text-muted)">TB Thị trường</span><br/><strong class="mono">${esc(fmtPct(bond.market_avg))}</strong></div>
              </div>
              <div style="font-size:11.5px;color:#fbbf24;margin-top:6px">Đánh giá BĐS: <strong>${esc(bond.bds_stress)}</strong></div>
              <details style="margin-top:8px;font-size:12px;color:var(--text-muted)">
                <summary style="cursor:pointer;color:var(--accent);font-weight:600">📖 Giải thích &amp; Rủi ro đảo nợ Trái phiếu</summary>
                <div style="margin-top:6px;line-height:1.5">
                  • <strong>Cái này là gì:</strong> Chi phí phát hành trái phiếu thực tế trên HNX/VBMA (không có bảo hiểm tiền gửi).<br/>
                  • <strong>Ngưỡng:</strong> Lợi suất TP BĐS &gt;11.5% báo hiệu áp lực tái tài trợ cao — soi kỹ mục nợ đến hạn trong tab BCTC Pro.
                </div>
              </details>
            </div>

            <div style="padding:14px;border-radius:12px;border:1px solid var(--border);background:var(--bg-card)">
              <div style="font-weight:800;font-size:13.5px;margin-bottom:8px">💳 Lãi suất Thẻ tín dụng</div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;font-size:12.5px">
                <div><span style="color:var(--text-muted)">Danh nghĩa:</span> <strong class="mono" style="color:#fbbf24">${esc(fmtPct(cc.nominal))}</strong></div>
                <div><span style="color:var(--text-muted)">Thực tế (+phí):</span> <strong class="mono" style="color:#fb7185">${esc(fmtPct(cc.effective))}</strong></div>
              </div>
              <div style="font-size:11.5px;color:var(--text-muted);margin-top:6px">${esc(cc.note)}</div>
              <details style="margin-top:8px;font-size:12px;color:var(--text-muted)">
                <summary style="cursor:pointer;color:var(--accent);font-weight:600">📖 Giải thích &amp; Ngưỡng cảnh báo</summary>
                <div style="margin-top:6px;line-height:1.5">
                  • <strong>Chú ý:</strong> Mức lãi cao nhất hệ thống; phản ánh biên NIM bán lẻ nhưng tăng mạnh nợ quá hạn khi kinh tế chậm lại.<br/>
                  • <strong>Ngưỡng:</strong> &lt;20% 🟢 · 20–30% ⚠️ · &gt;30% 🔴 (bẫy nợ quay vòng).
                </div>
              </details>
            </div>

            <div style="padding:14px;border-radius:12px;border:1px solid var(--border);background:var(--bg-card)">
              <div style="font-weight:800;font-size:13.5px;margin-bottom:8px">🛒 Lãi suất Cho vay Tiêu dùng</div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;font-size:12.5px">
                <div><span style="color:var(--text-muted)">Danh nghĩa:</span> <strong class="mono" style="color:#fbbf24">${esc(fmtPct(cons.nominal))}</strong></div>
                <div><span style="color:var(--text-muted)">Thực tế (+phí):</span> <strong class="mono" style="color:#fb7185">${esc(fmtPct(cons.effective))}</strong></div>
              </div>
              <div style="font-size:11.5px;color:var(--text-muted);margin-top:6px">${esc(cons.note)}</div>
              <details style="margin-top:8px;font-size:12px;color:var(--text-muted)">
                <summary style="cursor:pointer;color:var(--accent);font-weight:600">📖 Giải thích &amp; Tác động cổ phiếu Bank</summary>
                <div style="margin-top:6px;line-height:1.5">
                  • <strong>Dùng khi nào:</strong> Đánh giá sức khỏe cầu tiêu dùng &amp; chi phí trích lập dự phòng của VPB (FE Credit), HDB (HD Saison), MBB (MCredit).<br/>
                  • <strong>Ngưỡng:</strong> &lt;15% 🟢 · 15–25% ⚠️ · &gt;25% 🔴 rủi ro nợ xấu tăng.
                </div>
              </details>
            </div>
          </div>
        </div>`;
        })()}
      </section>
    `;

    if (activeSec) {
      requestAnimationFrame(() => renderChart(activeSec));
    }
  }

  document.addEventListener("click", (e) => {
    const secBtn = e.target.closest("[data-vrs-sector]");
    if (secBtn && secBtn.dataset.vrsSector) {
      state.selectedSector = secBtn.dataset.vrsSector;
      if (state.lastData) render(state.lastData);
      return;
    }
    const bfBtn = e.target.closest("[data-vrs-bfilter]");
    if (bfBtn && bfBtn.dataset.vrsBfilter) {
      state.bankFilter = bfBtn.dataset.vrsBfilter;
      if (state.lastData) render(state.lastData);
    }
  });

  window.addEventListener("resize", () => {
    if (state.chart && !state.chart.isDisposed()) state.chart.resize();
  });

  window.VnRatesSectorModule = {
    render,
    resize() {
      if (state.chart && !state.chart.isDisposed()) state.chart.resize();
    },
  };
})();
