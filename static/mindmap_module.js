/* ============================================================================
 * VĨ MÔ PULSE — Interactive 3-Level Investment Mindmap Module (v16)
 * Translates complex US/VN Macro, FOMC Shock Guard, Geopolitics/Petrodollar,
 * VN-Index Breadth & VN30 Conviction into a clean clickable Bad/Good decision tree.
 * Zero framework overhead, XSS-safe, mobile & iPad friendly.
 * ============================================================================ */

(function () {
  "use strict";

  const state = {
    filter: "all", // "all" | "bad" | "good"
    expandedBranches: new Set(["us_fomc", "geopolitics"]),
    expandedNodes: new Set(),
    initializedDefault: false,
    fusionData: null,
    fusionLoading: false,
    lastDashData: null,
  };

  function esc(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function num(v, digits = 2, suffix = "") {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    return Number(v).toFixed(digits) + suffix;
  }

  function signed(v, digits = 2, suffix = "") {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    return (n > 0 ? "+" : "") + n.toFixed(digits) + suffix;
  }

  function toneMeta(tone) {
    if (tone === "rose") return { label: "XẤU", cls: "bad", icon: "🔴" };
    if (tone === "emerald") return { label: "TỐT", cls: "good", icon: "🟢" };
    return { label: "CẢNH BÁO", cls: "warn", icon: "🟠" };
  }

  function branchToneFromChildren(children) {
    if (!children || !children.length) return "amber";
    let bad = 0;
    let good = 0;
    children.forEach((c) => {
      if (c.tone === "rose") bad += 1;
      else if (c.tone === "emerald") good += 1;
    });
    if (bad >= 2 || (bad >= 1 && good === 0)) return "rose";
    if (good >= 2 && bad === 0) return "emerald";
    if (bad > good) return "rose";
    if (good > bad) return "emerald";
    return "amber";
  }

  function ensureFusionData() {
    if (state.fusionData || state.fusionLoading) return;
    if (window.__vimoPrefetch && window.__vimoPrefetch.fusion_live) {
      state.fusionData = window.__vimoPrefetch.fusion_live;
      return;
    }
    state.fusionLoading = true;
    fetch("/api/fusion/matrix?scenario=live&force=0")
      .then((r) => (r.ok ? r.json() : null))
      .then((json) => {
        if (json && json.available) {
          state.fusionData = json;
          if (state.lastDashData) render(state.lastDashData, state.fusionData);
        }
      })
      .catch(() => {})
      .finally(() => {
        state.fusionLoading = false;
      });
  }

  function buildMindmapModel(data, fusion) {
    const st = data.strategy || {};
    const eg = st.event_guard || {};
    const geo = data.geopolitics || {};
    const kpis = data.kpis || {};
    const vnIdx = (data.vn_market && data.vn_market.indices && data.vn_market.indices.VNINDEX) || {};
    const flow = (data.vn_market && data.vn_market.flow) || {};
    const vniPe = (data.vn_valuation && data.vn_valuation.vnindex_pe) || {};
    const mfx = data.vn_money_fx || {};
    const ib = (mfx.interbank && mfx.interbank.latest) || {};
    const fxT = (mfx.fx_tiers && mfx.fx_tiers.latest) || {};
    const goldVn = data.gold_vn || {};
    const deriv = data.vn_deriv_breadth || {};
    const f1m = deriv.vn30f1m || {};
    const breadth = deriv.hose_breadth || {};
    const fwNext = (data.fedwatch && data.fedwatch.contracts && data.fedwatch.contracts[0]) || null;
    const ycLatest = (data.rates && data.rates.yield_curve && data.rates.yield_curve.latest) || {};

    // =========================================================================
    // BRANCH 1: Vĩ mô Mỹ & Rủi ro Fed (FOMC)
    // =========================================================================
    const b1Children = [];
    if (eg.has_upcoming_event) {
      const egTone = eg.level === "CRITICAL" ? "rose" : eg.level === "ELEVATED" ? "amber" : "emerald";
      b1Children.push({
        id: "b1_fomc_guard",
        tone: egTone,
        title: `Lịch FOMC ${eg.event_date_vn || "sắp tới"} (còn ${eg.days_until ?? "?"} ngày)`,
        metric: eg.hike_prob_pct !== null && eg.hike_prob_pct !== undefined
          ? `Xác suất tăng LS: ${num(eg.hike_prob_pct, 0, "%")}`
          : eg.label || "Đang theo dõi",
        why: eg.headline || "Biến cố lãi suất Fed có thể gây rung lắc mạnh cho tỷ giá và khối ngoại tại Việt Nam.",
        impact: `Hệ thống tự động trừ ${num(eg.score_penalty || 0, 1)} điểm Vĩ mô và siết trần tỷ trọng cổ phiếu tối đa ≤ ${eg.max_equity_cap_pct ?? 50}%. ${eg.vn_impact || ""}`,
        actions: [{ label: "Xem FedWatch & Lãi suất ↗", tab: "rates" }, { label: "Xem Lịch Mỹ 3★ ↗", tab: "news" }],
      });
    } else if (fwNext) {
      const hikeP = Number(fwNext.prob_hike || 0);
      const cutP = Number(fwNext.prob_cut || 0);
      const tone = hikeP >= 35 ? "rose" : cutP >= 50 ? "emerald" : "amber";
      b1Children.push({
        id: "b1_fedwatch",
        tone,
        title: `Kỳ vọng Fed (${fwNext.meeting_label || "Kỳ họp tới"})`,
        metric: `Giữ: ${num(fwNext.prob_hold, 0, "%")} · Cắt: ${num(cutP, 0, "%")} · Tăng: ${num(hikeP, 0, "%")}`,
        why: hikeP >= 35
          ? "Thị trường định giá rủi ro Fed giữ lãi suất cao lâu hơn hoặc tăng trở lại."
          : cutP >= 50
          ? "Kỳ vọng Fed hạ lãi suất đang chiếm ưu thế — hỗ trợ dòng tiền toàn cầu."
          : "Fed đang ở trạng thái chờ đợi số liệu lạm phát/việc làm mới.",
        impact: "Lãi suất Fed cao giữ USD mạnh, gây áp lực trực tiếp lên tỷ giá USD/VND và dòng vốn ngoại trên HOSE.",
        actions: [{ label: "Mở Tab FedWatch ↗", tab: "rates" }],
      });
    }

    const cpiVal = kpis.us_cpi && kpis.us_cpi.value;
    const pceVal = kpis.us_core_pce && kpis.us_core_pce.value;
    if (cpiVal !== null && cpiVal !== undefined) {
      const infTone = cpiVal >= 3.0 || (pceVal && pceVal >= 2.9) ? "rose" : cpiVal <= 2.4 ? "emerald" : "amber";
      b1Children.push({
        id: "b1_inflation",
        tone: infTone,
        title: "Lạm phát Mỹ (CPI & Core PCE)",
        metric: `CPI ${num(cpiVal, 2, "%")} · Core PCE ${pceVal ? num(pceVal, 2, "%") : "—"}`,
        why: infTone === "rose"
          ? "Lạm phát Mỹ vẫn cao hơn mục tiêu 2% của Fed, khiến dư địa hạ lãi suất bị thu hẹp."
          : infTone === "emerald"
          ? "Lạm phát Mỹ hạ nhiệt rõ rệt về gần 2%, mở đường cho chính sách tiền tệ nới lỏng."
          : "Lạm phát đang đi ngang trên vùng 2.5%–2.9%, cần theo dõi sát giá dầu và dịch vụ.",
        impact: "Nếu CPI/PCE nóng hơn dự báo, lợi suất TPCP Mỹ 10Y sẽ bật tăng và tạo áp lực bán ròng tại thị trường mới nổi.",
        actions: [{ label: "Xem Biểu đồ Lạm phát ↗", tab: "macro" }],
      });
    }

    const y10 = ycLatest["10Y"];
    const y2 = ycLatest["2Y"];
    if (y10 !== null && y10 !== undefined) {
      const sp = y2 !== null && y2 !== undefined ? Number(y10) - Number(y2) : null;
      const ycTone = Number(y10) >= 4.5 ? "rose" : Number(y10) <= 3.9 ? "emerald" : "amber";
      b1Children.push({
        id: "b1_yield",
        tone: ycTone,
        title: "Lợi suất Trái phiếu Mỹ 10Y",
        metric: `US10Y: ${num(y10, 2, "%")}${sp !== null ? ` · 10Y-2Y: ${signed(sp, 2, "%")}` : ""}`,
        why: ycTone === "rose"
          ? "Lợi suất US10Y ≥ 4.5% là vùng hút vốn mạnh về Mỹ, gây áp lực định giá cổ phiếu tăng trưởng."
          : ycTone === "emerald"
          ? "Lợi suất US10Y hạ nhiệt dưới 4.0%, giảm chi phí vốn toàn cầu."
          : "Lợi suất US10Y ở vùng trung tính 4.0%–4.5%.",
        impact: "US10Y tăng mạnh thường khiến khối ngoại bán ròng nhóm trụ VN30 và nhóm công nghệ/bất động sản.",
        actions: [{ label: "Xem Đường cong Lợi suất ↗", tab: "rates" }],
      });
    }

    // =========================================================================
    // BRANCH 2: Địa chính trị, Chiến tranh & Petrodollar (MỚI v16)
    // =========================================================================
    const b2Children = [];
    if (geo.available) {
      const m = geo.metrics || {};
      const brentP = m.brent_price ?? m.wti_price;
      const brent20 = m.brent_20d ?? m.wti_20d;
      const goldP = m.gold_price;
      const gold20 = m.gold_20d;
      const dxyP = m.dxy_price;
      const dxy20 = m.dxy_20d;
      const ita20 = m.ita_20d;
      const xle20 = m.xle_20d;

      // Oil / War shock — 2-Layer Logic: Absolute Level x 20-Session Momentum (v17)
      const isCoolingHigh = brentP >= 85 && brent20 !== null && brent20 !== undefined && brent20 <= -8;
      const isOilShock = (!isCoolingHigh && brentP >= 90) || (brent20 !== null && brent20 !== undefined && brent20 >= 12);
      const oilTone = isOilShock ? "rose" : isCoolingHigh ? "amber" : (brentP && brentP <= 74 ? "emerald" : "amber");
      b2Children.push({
        id: "b2_oil",
        tone: oilTone,
        title: isCoolingHigh
          ? "Giá Dầu Brent (Mức cao nhưng ĐANG HẠ NHIỆT)"
          : "Giá Dầu Brent & Rủi ro Xung đột Năng lượng",
        metric: brentP ? `$${num(brentP, 2)}/thùng (${signed(brent20, 1, "%")} / 20 phiên)` : "Đang cập nhật",
        why: isCoolingHigh
          ? "Giá dầu vẫn trên $85 nhưng đã giảm sâu trong 20 phiên gần nhất — dấu hiệu rủi ro sốc nguồn cung đang dịu lại, tránh nhầm lẫn với cú sốc tăng mới."
          : oilTone === "rose"
          ? "Giá dầu leo thang mạnh phản ánh rủi ro gián đoạn nguồn cung / căng thẳng Trung Đông, kéo lạm phát quay lại."
          : oilTone === "emerald"
          ? "Giá dầu hạ nhiệt dưới $75/thùng — giảm áp lực lạm phát chi phí đẩy và hỗ trợ biên lợi nhuận doanh nghiệp."
          : "Giá dầu đang dao động vùng trung tính $75–$88/thùng, chưa gây cú sốc lạm phát.",
        impact: isCoolingHigh
          ? "Áp lực chi phí nhiên liệu đang hạ dần: nhóm Hàng không/Vận tải đỡ căng hơn, nhưng nhóm Dầu khí (GAS, PVS, PVD) có thể rung lắc ngắn hạn theo đà điều chỉnh của dầu."
          : oilTone === "rose"
          ? "Hưởng lợi trực tiếp: Dầu khí (GAS, PVS, PVD) & Vận tải biển (HAH, PVT). Chịu thiệt: Hàng không (VJC) và nhóm nhạy cảm lãi suất."
          : "Mặt bằng dầu êm dịu giúp Fed dễ thở hơn và giảm chi phí nhiên liệu cho vận tải, sản xuất tại Việt Nam.",
        actions: [{ label: "Xem Tỷ giá & Hàng hóa ↗", tab: "fx" }],
      });

      // Petrodollar Stress (Gold x DXY)
      const petroActive = !!geo.petrodollar_divergence;
      const petroTone = petroActive ? "rose" : (gold20 !== null && gold20 >= 6 ? "amber" : "emerald");
      const petroSig = (geo.signals || []).find((s) => s.code === "PETRODOLLAR_STRESS" || s.code === "GOLD_HAVEN" || s.code === "USD_SQUEEZE");
      b2Children.push({
        id: "b2_petro",
        tone: petroTone,
        title: "Áp lực Petrodollar (Vàng × DXY)",
        metric: `Vàng $${num(goldP, 0)} (${signed(gold20, 1, "%")} 20p) · DXY ${num(dxyP, 2)} (${signed(dxy20, 1, "%")})`,
        why: (petroSig && petroSig.detail) || "Theo dõi phân kỳ bất thường giữa Vàng và sức mạnh USD (Petrodollar erosion).",
        impact: petroActive
          ? "Dòng tiền toàn cầu phòng thủ cả Vàng lẫn USD — dấu hiệu dịch chuyển khỏi hệ thống Petrodollar truyền thống. Nên giữ tỷ trọng Vàng/Tiền mặt phòng vệ."
          : "Chưa xuất hiện cú sốc phân kỳ Petrodollar cực đoan; dòng tiền vẫn tuân theo quy luật USD – Vàng truyền thống.",
        actions: [{ label: "Xem Vàng SJC & DXY ↗", tab: "fx" }],
      });

      // Defense / Energy smart money + VN Sector Winners/Losers
      const defTone = geo.tone || (geo.score < 45 ? "rose" : geo.score < 68 ? "amber" : "emerald");
      const winnersTxt = ((geo.vn_sector_impact && geo.vn_sector_impact.winners) || [])
        .map((w) => `${w.group} (${(w.tickers || []).join(", ")})`)
        .join(" · ");
      const losersTxt = ((geo.vn_sector_impact && geo.vn_sector_impact.losers) || [])
        .map((l) => `${l.group} (${(l.tickers || []).join(", ")})`)
        .join(" · ");
      b2Children.push({
        id: "b2_sectors",
        tone: defTone,
        title: "Dòng tiền Chiến tranh (Quốc phòng ITA · Năng lượng XLE)",
        metric: `ITA ${signed(ita20, 1, "%")} · XLE ${signed(xle20, 1, "%")} (20p) · Điểm an toàn ${num(geo.score, 0)}/100`,
        why: geo.label || "Đo lường dòng tiền tổ chức Mỹ đổ vào cổ phiếu quốc phòng và năng lượng.",
        impact: `Tại Việt Nam — Hưởng lợi: ${winnersTxt || "Dầu khí, Vàng"}. Chịu áp lực: ${losersTxt || "Hàng không, nhóm nhạy cảm lãi suất"}.`,
        actions: [{ label: "Soi BCTC GAS ↗", openBctc: "GAS" }, { label: "Soi Wyckoff VJC ↗", openWyckoff: "VJC" }],
      });
    } else {
      b2Children.push({
        id: "b2_loading",
        tone: "amber",
        title: "Radar Địa chính trị & Petrodollar",
        metric: "Đang đồng bộ Yahoo Markets...",
        why: "Bấm nút Cập nhật trên thanh công cụ để đồng bộ giá dầu Brent, Vàng, DXY và ETF Quốc phòng.",
        impact: "Dữ liệu sẽ tự động cập nhật sau vài giây.",
        actions: [{ label: "Xem Tab Tỷ giá & Vàng ↗", tab: "fx" }],
      });
    }

    // =========================================================================
    // BRANCH 3: Nội tại Việt Nam (Tỷ giá · Thanh khoản · Vàng · PMI)
    // =========================================================================
    const b3Children = [];
    const freeSell = fxT.free_sell;
    const bankSell = fxT.commercial_sell || (kpis.usdvnd && kpis.usdvnd.vcb_sell);
    const spreadFxPct = fxT.spread_free_bank_pct;
    const gapCeilPct = fxT.gap_to_ceiling_pct;
    if (bankSell) {
      const fxTone = (spreadFxPct !== null && spreadFxPct >= 2.0) || (gapCeilPct !== null && gapCeilPct <= 0.35)
        ? "rose"
        : (spreadFxPct !== null && spreadFxPct <= 1.0 && (gapCeilPct === null || gapCeilPct >= 1.0))
        ? "emerald"
        : "amber";
      b3Children.push({
        id: "b3_fx",
        tone: fxTone,
        title: "Tỷ giá USD/VND 3 Tầng (VCB vs Tự do vs Trần SBV)",
        metric: `VCB ${Math.round(bankSell).toLocaleString("vi-VN")}₫${freeSell ? ` · Tự do ${Math.round(freeSell).toLocaleString("vi-VN")}₫` : ""}`,
        why: fxTone === "rose"
          ? `Tỷ giá sát trần NHNN hoặc chênh lệch tự do - ngân hàng giãn rộng (${num(spreadFxPct, 2, "%")}), tạo áp lực SBV phải hút tiền qua tín phiếu.`
          : fxTone === "emerald"
          ? "Tỷ giá ổn định, khoảng cách đến trần SBV còn rộng — NHNN chưa chịu áp lực thắt chặt."
          : "Tỷ giá đang ở vùng cần theo dõi sát; cần chú ý biến động DXY và chênh lệch chợ đen.",
        impact: "Tỷ giá căng là nguyên nhân số 1 khiến khối ngoại bán ròng và dòng tiền nội thu hẹp tại Việt Nam.",
        actions: [{ label: "Xem Biểu đồ Tỷ giá 3 Tầng ↗", tab: "fx" }],
      });
    }

    const onRate = ib.on;
    if (onRate !== null && onRate !== undefined) {
      const ibTone = Number(onRate) >= 5.0 ? "rose" : Number(onRate) <= 3.5 ? "emerald" : "amber";
      b3Children.push({
        id: "b3_interbank",
        tone: ibTone,
        title: "Lãi suất Liên ngân hàng VN (Qua đêm ON)",
        metric: `ON: ${num(onRate, 2, "%")}${ib.w1 ? ` · 1W: ${num(ib.w1, 2, "%")}` : ""}`,
        why: ibTone === "rose"
          ? "Lãi suất liên ngân hàng ≥ 5% cho thấy thanh khoản hệ thống ngân hàng đang căng cục bộ."
          : ibTone === "emerald"
          ? "Thanh khoản hệ thống ngân hàng dồi dào (ON ≤ 3.5%), chi phí vốn rẻ hỗ trợ thị trường."
          : "Lãi suất liên ngân hàng ở vùng trung bình 3.5%–5.0%.",
        impact: "Thanh khoản hệ thống quyết định trực tiếp sức mua của dòng tiền lớn và margin trên thị trường chứng khoán.",
        actions: [{ label: "Xem LSLNH & OMO ↗", tab: "rates" }],
      });
    }

    const vnPmiVal = kpis.vn_pmi && kpis.vn_pmi.value;
    if (vnPmiVal !== null && vnPmiVal !== undefined) {
      const pmiTone = Number(vnPmiVal) >= 50.5 ? "emerald" : Number(vnPmiVal) < 49.0 ? "rose" : "amber";
      b3Children.push({
        id: "b3_pmi",
        tone: pmiTone,
        title: "Sản xuất Việt Nam (S&P Global PMI)",
        metric: `PMI VN: ${num(vnPmiVal, 1)} điểm`,
        why: pmiTone === "emerald"
          ? "PMI trên 50 cho thấy đơn hàng xuất khẩu và sản xuất công nghiệp Việt Nam đang mở rộng."
          : pmiTone === "rose"
          ? "PMI dưới 49 cảnh báo đơn hàng sản xuất suy giảm."
          : "PMI quanh ngưỡng 50 — sản xuất đang giữ nhịp ổn định.",
        impact: "PMI mở rộng là nền tảng lợi nhuận cho nhóm Xuất khẩu, Cảng biển, Khu công nghiệp và Ngân hàng.",
        actions: [{ label: "Xem Biểu đồ PMI ↗", tab: "macro" }],
      });
    }

    if (goldVn.available && goldVn.sjc_bar) {
      const spPct = goldVn.bar_spread_pct;
      const gTone = spPct >= 10 ? "rose" : spPct <= 5 ? "emerald" : "amber";
      b3Children.push({
        id: "b3_gold",
        tone: gTone,
        title: "Vàng SJC & Chênh lệch Thế giới",
        metric: `SJC ${num(goldVn.sjc_bar.sell_m, 1, " tr")} (Chênh ${signed(spPct, 1, "%")})`,
        why: gTone === "rose"
          ? "Chênh lệch vàng trong nước cao cho thấy tâm lý trú ẩn mạnh của dòng tiền dân cư."
          : "Chênh lệch vàng SJC đang trong tầm kiểm soát của NHNN.",
        impact: "Khi dân cư đổ tiền vào vàng, dòng tiền nhàn rỗi vào chứng khoán có xu hướng chậm lại.",
        actions: [{ label: "Xem Bảng Vàng SJC ↗", tab: "fx" }],
      });
    }

    // =========================================================================
    // BRANCH 4: Sức khỏe VN-Index & Bẫy "Xanh vỏ Đỏ lòng"
    // =========================================================================
    const b4Children = [];
    if (vnIdx.available) {
      const above50 = vnIdx.ma50 ? vnIdx.close >= vnIdx.ma50 : null;
      const above200 = vnIdx.ma200 ? vnIdx.close >= vnIdx.ma200 : null;
      const vniTone = above50 && above200 ? "emerald" : (!above50 && !above200 ? "rose" : "amber");
      b4Children.push({
        id: "b4_vni",
        tone: vniTone,
        title: "Xu hướng VN-Index & Định giá P/E",
        metric: `${num(vnIdx.close, 1)} (${signed(vnIdx.pct, 2, "%")})${vniPe.pe ? ` · P/E ${num(vniPe.pe, 1, "x")}` : ""}`,
        why: vniTone === "emerald"
          ? "VN-Index nằm trên cả MA50 và MA200 — cấu trúc xu hướng trung/dài hạn tích cực."
          : vniTone === "rose"
          ? "VN-Index gãy dưới cả MA50 và MA200 — xu hướng suy yếu, cần ưu tiên quản trị rủi ro."
          : "VN-Index đang giằng co giữa MA50 và MA200 — thị trường phân hóa mạnh.",
        impact: "Không mua đuổi khi chỉ số suy yếu dưới MA50; chỉ giải ngân từng phần vào cổ phiếu khỏe hơn thị trường.",
        actions: [{ label: "Xem Chiến lược VN-Index ↗", tab: "strategy" }, { label: "Soi Wyckoff VNINDEX ↗", openWyckoff: "VNINDEX" }],
      });
    }

    if (breadth.available) {
      const adv = Number(breadth.advancers || 0);
      const dec = Number(breadth.decliners || 0);
      const bTone = adv > dec * 1.15 ? "emerald" : dec > adv * 1.25 ? "rose" : "amber";
      b4Children.push({
        id: "b4_breadth",
        tone: bTone,
        title: "Độ rộng HOSE (Phát hiện Xanh vỏ Đỏ lòng)",
        metric: `Tăng ${adv} mã · Giảm ${dec} mã`,
        why: bTone === "rose"
          ? "Số mã giảm áp đảo hoàn toàn số mã tăng — kể cả VN-Index giữ điểm thì tài khoản đại đa số vẫn dễ thua lỗ nếu mua lan man."
          : bTone === "emerald"
          ? "Dòng tiền lan tỏa đều trên toàn sàn HOSE, độ rộng xác nhận xu hướng tăng bền."
          : "Thị trường giằng co, dòng tiền chỉ tập trung cục bộ ở một vài nhóm ngành.",
        impact: "Luôn nhìn Độ rộng HOSE trước khi nhìn điểm số VN-Index để tránh bị đánh lừa bởi vài mã trụ kéo điểm.",
        actions: [{ label: "Xem Chi tiết Thị trường ↗", tab: "strategy" }],
      });
    }

    if (f1m.available && f1m.basis !== undefined) {
      const bas = Number(f1m.basis);
      const fTone = bas >= 3 ? "emerald" : bas <= -5 ? "rose" : "amber";
      b4Children.push({
        id: "b4_deriv",
        tone: fTone,
        title: "Phái sinh VN30F1M (Tâm lý Dòng tiền Lớn)",
        metric: `${num(f1m.close, 1)} · Basis ${signed(bas, 2)} đ`,
        why: f1m.basis_label || "Chênh lệch giữa hợp đồng tương lai VN30F1M và VN30 cơ sở.",
        impact: bas <= -5
          ? "Basis âm sâu cho thấy tổ chức đang phòng vệ Short — không nên dùng margin cao."
          : "Tâm lý phái sinh ổn định, chưa xuất hiện áp lực bán tháo phòng vệ.",
        actions: [{ label: "Xem Phái sinh & Khối ngoại ↗", tab: "strategy" }],
      });
    }

    if (flow.foreign_5d_bn !== null && flow.foreign_5d_bn !== undefined) {
      const f5 = Number(flow.foreign_5d_bn);
      const flTone = f5 >= 500 ? "emerald" : f5 <= -1500 ? "rose" : "amber";
      b4Children.push({
        id: "b4_foreign",
        tone: flTone,
        title: "Dòng tiền Khối ngoại (5 phiên gần nhất)",
        metric: `${signed(f5, 0, " tỷ")} (1 phiên: ${signed(flow.foreign_1d_bn, 0, " tỷ")})`,
        why: flTone === "rose"
          ? "Khối ngoại đang rút ròng mạnh — gây áp lực cung liên tục lên rổ VN30."
          : flTone === "emerald"
          ? "Khối ngoại mua ròng trở lại — lực đỡ quan trọng cho cổ phiếu vốn hóa lớn."
          : "Dòng tiền khối ngoại giao dịch cân bằng, không gây đột biến cung.",
        impact: "Ưu tiên các mã có câu chuyện nội tại tốt hoặc ít chịu áp lực xả ròng từ ETF ngoại.",
        actions: [{ label: "Xem Dòng tiền Khối ngoại ↗", tab: "strategy" }],
      });
    }

    // =========================================================================
    // BRANCH 5: Hành động & Cổ phiếu Chọn lọc VN30
    // =========================================================================
    const b5Children = [];
    const alloc = st.allocation || [];
    if (alloc.length) {
      const eq = alloc.find((a) => /cổ phiếu/i.test(a.name || "")) || {};
      const cash = alloc.find((a) => /tiền mặt/i.test(a.name || "")) || {};
      const goldA = alloc.find((a) => /vàng/i.test(a.name || "")) || {};
      const aTone = (eq.weight || 0) >= 55 ? "emerald" : (eq.weight || 0) <= 30 ? "rose" : "amber";
      b5Children.push({
        id: "b5_alloc",
        tone: aTone,
        title: "Phân bổ Danh mục Khuyến nghị Hôm nay",
        metric: `CP ${eq.weight ?? "—"}% · Tiền ${cash.weight ?? "—"}% · Vàng ${goldA.weight ?? "—"}%`,
        why: (st.stance && st.stance.summary) || "Tỷ trọng được tự động điều chỉnh theo Điểm Vĩ mô và Lá chắn sự kiện FOMC.",
        impact: "Tuân thủ trần tỷ trọng cổ phiếu giúp bảo toàn vốn khi vĩ mô đảo chiều bất ngờ.",
        actions: [{ label: "Mở Máy tính Tái cân bằng ↗", tab: "strategy" }],
      });
    }

    const diag = (fusion && fusion.cio_diagnosis) || null;
    if (diag && diag.conviction_buckets) {
      const core = diag.conviction_buckets.core_buy || [];
      const watch = diag.conviction_buckets.accumulate_watch || [];
      const avoid = diag.conviction_buckets.avoid_distortion || [];

      if (core.length) {
        b5Children.push({
          id: "b5_core_buy",
          tone: "emerald",
          title: `Nhóm Ưu tiên Lõi (${core.map((x) => x.ticker).join(", ")})`,
          metric: `${core.length} mã hội tụ BCTC + Wyckoff tốt nhất`,
          why: core.map((x) => `${x.ticker} (${x.fusion_score ?? "—"}đ): ${x.reason || "Nền tảng vững"}`).join(" · "),
          impact: "Đây là nhóm cổ phiếu có biên an toàn cao nhất để giải ngân từng phần trong hạn mức cổ phiếu cho phép.",
          actions: core.slice(0, 2).map((x) => ({ label: `Soi BCTC ${x.ticker} ↗`, openBctc: x.ticker }))
            .concat([{ label: "Mở Hội tụ 3-in-1 ↗", tab: "fusion" }]),
        });
      }
      if (watch.length) {
        b5Children.push({
          id: "b5_watch",
          tone: "amber",
          title: `Nhóm Theo dõi Canh chỉnh (${watch.slice(0, 5).map((x) => x.ticker).join(", ")})`,
          metric: `${watch.length} mã tiềm năng chờ điểm mua đẹp`,
          why: "Doanh nghiệp cơ bản tốt nhưng nên chờ rung lắc về hỗ trợ hoặc qua sự kiện vĩ mô lớn mới mở vị thế.",
          impact: "Đặt sẵn cảnh báo giá/Wyckoff thay vì mua đuổi trong phiên xanh.",
          actions: [{ label: "Mở Ma trận Hội tụ ↗", tab: "fusion" }],
        });
      }
      if (avoid.length) {
        b5Children.push({
          id: "b5_avoid",
          tone: "rose",
          title: `Nhóm Tránh / Cảnh giác Kéo trụ (${avoid.map((x) => x.ticker).join(", ")})`,
          metric: `${avoid.length} mã rủi ro cao hoặc bóp méo chỉ số`,
          why: avoid.map((x) => `${x.ticker}: ${x.reason || "Rủi ro định giá/kỹ thuật"}`).join(" · "),
          impact: "Không dùng các mã này để đại diện cho sức khỏe chung của thị trường và hạn chế bắt đáy sớm.",
          actions: avoid.slice(0, 2).map((x) => ({ label: `Soi Wyckoff ${x.ticker} ↗`, openWyckoff: x.ticker })),
        });
      }
    } else {
      b5Children.push({
        id: "b5_fusion_wait",
        tone: "amber",
        title: "Bộ lọc Cổ phiếu VN30 (BCTC × Wyckoff)",
        metric: state.fusionLoading ? "Đang tải ma trận VN30..." : "Nhấn để mở Bảng Hội tụ 3-in-1",
        why: "Hệ thống đang tổng hợp điểm BCTC, Wyckoff và Vĩ mô cho rổ VN30.",
        impact: "Sẽ tự động hiển thị danh sách Mua lõi / Theo dõi / Cần tránh ngay khi tải xong.",
        actions: [{ label: "Mở Hội tụ 3-in-1 ngay ↗", tab: "fusion" }],
      });
    }

    const branches = [
      {
        id: "us_fomc",
        icon: "🌍",
        title: "Vĩ mô Mỹ & Rủi ro Fed",
        subtitle: eg.has_upcoming_event ? `FOMC ${eg.event_date_vn} (còn ${eg.days_until} ngày)` : "FedWatch · Lạm phát · US10Y",
        children: b1Children,
      },
      {
        id: "geopolitics",
        icon: "⚔️",
        title: "Địa chính trị & Petrodollar",
        subtitle: geo.available ? `An toàn ${geo.score}/100 · ${geo.severity || "LIVE"}` : "Dầu Brent · Vàng × DXY · Quốc phòng",
        children: b2Children,
      },
      {
        id: "vn_internal",
        icon: "🇻🇳",
        title: "Nội tại Việt Nam",
        subtitle: "Tỷ giá 3 tầng · LSLNH · PMI · Vàng SJC",
        children: b3Children,
      },
      {
        id: "vn_market",
        icon: "📊",
        title: "VN-Index & Bẫy Kéo trụ",
        subtitle: "Xu hướng · Độ rộng HOSE · Phái sinh · Ngoại",
        children: b4Children,
      },
      {
        id: "action_picks",
        icon: "💎",
        title: "Hành động & Cổ phiếu VN30",
        subtitle: "Tỷ trọng danh mục · Mã Lõi · Mã Tránh",
        children: b5Children,
      },
    ].map((br) => {
      const tone = branchToneFromChildren(br.children);
      const badCnt = br.children.filter((c) => c.tone === "rose").length;
      const goodCnt = br.children.filter((c) => c.tone === "emerald").length;
      const warnCnt = br.children.filter((c) => c.tone === "amber").length;
      return { ...br, tone, badCnt, goodCnt, warnCnt };
    });

    // Overall root verdict
    const totalScore = st.total_score ?? 50;
    const allBad = branches.reduce((s, b) => s + b.badCnt, 0);
    const allGood = branches.reduce((s, b) => s + b.goodCnt, 0);
    const allWarn = branches.reduce((s, b) => s + b.warnCnt, 0);

    let rootTone = "amber";
    let rootVerdict = "THẬN TRỌNG · PHÂN HÓA";
    let rootAdvice = "Thị trường đang có cả yếu tố tốt lẫn rủi ro đan xen. Hãy bấm vào từng nhánh bên dưới để xem rõ nguyên nhân trước khi xuống tiền.";
    if (eg.level === "CRITICAL" || totalScore < 42 || allBad >= 5) {
      rootTone = "rose";
      rootVerdict = "BÁO XẤU · PHÒNG THỦ CAO";
      rootAdvice = "Nhiều tín hiệu vĩ mô/sự kiện đang phát cảnh báo đỏ. Ưu tiên giữ tiền mặt cao, siết margin và chỉ giữ nhóm cổ phiếu lõi cực khỏe.";
    } else if (totalScore >= 62 && allBad <= 2 && eg.level !== "ELEVATED") {
      rootTone = "emerald";
      rootVerdict = "TÍN HIỆU TỐT · THUẬN LỢI";
      rootAdvice = "Vĩ mô và dòng tiền đang ủng hộ xu hướng tăng. Bấm vào nhánh Hành động để chọn cổ phiếu hội tụ điểm cao.";
    }

    // Build 3-item Daily Action Checklist ("3 Việc Cần Làm Hôm Nay" — v17)
    const eqAlloc = (alloc.find((a) => /cổ phiếu/i.test(a.name || "")) || {}).weight;
    const cashAlloc = (alloc.find((a) => /tiền mặt/i.test(a.name || "")) || {}).weight;
    const capPct = eg.has_upcoming_event && eg.max_equity_cap_pct !== undefined ? eg.max_equity_cap_pct : eqAlloc;
    const item1 = capPct !== null && capPct !== undefined
      ? (capPct <= 30
        ? `Siết tỷ trọng cổ phiếu tối đa ≤ ${capPct}% (tiền mặt ~${cashAlloc ?? (100 - capPct)}%), tuyệt đối không dùng margin và không bình quân giá xuống.`
        : capPct >= 60
        ? `Duy trì tỷ trọng cổ phiếu quanh ${capPct}%, giải ngân từng phần khi thị trường rung lắc về hỗ trợ.`
        : `Giữ danh mục cân bằng quanh ${capPct}% cổ phiếu / ${cashAlloc ?? 40}% tiền mặt & phòng vệ, hạn chế mua đuổi phiên xanh.`)
      : "Giữ kỷ luật quản trị vốn, tránh dùng đòn bẩy cao khi vĩ mô còn nhiều biến số.";

    const item2 = eg.has_upcoming_event
      ? `Kỷ luật trước FOMC ${eg.event_date_vn || ""} (còn ${eg.days_until ?? "?"} ngày): không mở vị thế lớn mới trước giờ công bố lãi suất Fed; theo dõi sát tỷ giá USD/VND & khối ngoại.`
      : (geo.available && geo.severity === "HIGH"
        ? `Cảnh giác địa chính trị (${geo.score}/100): theo dõi giá dầu Brent & tỷ giá; giữ tỷ trọng Vàng/Tiền mặt làm lớp đệm.`
        : `Theo dõi sát Độ rộng HOSE (tránh bẫy Xanh vỏ Đỏ lòng) và diễn biến tỷ giá 3 tầng để xác nhận dòng tiền thật.`);

    const coreList = (diag && diag.conviction_buckets && diag.conviction_buckets.core_buy || []).map((x) => x.ticker);
    const avoidList = (diag && diag.conviction_buckets && diag.conviction_buckets.avoid_distortion || []).map((x) => x.ticker);
    const item3 = coreList.length
      ? `Ưu tiên nắm giữ/canh mua nhóm Lõi (${coreList.join(", ")}); ${avoidList.length ? `tránh mua đuổi hoặc hạ tỷ trọng nhóm rủi ro (${avoidList.join(", ")})` : "chỉ chọn mã có BCTC tốt + Wyckoff tích lũy"}.`
      : `Ưu tiên cổ phiếu nền tảng BCTC vững & cổ tức tiền mặt (SAB, CTG, VNM); tránh chạy theo nhóm kéo trụ gây méo chỉ số (VIC, VJC).`;

    return {
      root: {
        tone: rootTone,
        verdict: rootVerdict,
        advice: rootAdvice,
        checklist: [
          { tag: "1. TỶ TRỌNG", text: item1 },
          { tag: "2. SỰ KIỆN", text: item2 },
          { tag: "3. CHỌN MÃ", text: item3 },
        ],
        score: totalScore,
        stanceShort: (st.stance && st.stance.label) || "Đang phân tích",
        equityCap: eg.has_upcoming_event ? eg.max_equity_cap_pct : null,
        fomcDays: eg.has_upcoming_event ? eg.days_until : null,
        geoScore: geo.available ? geo.score : null,
        geoLevel: geo.available ? geo.level : null,
        counts: { bad: allBad, warn: allWarn, good: allGood },
      },
      branches,
    };
  }

  function render(data, fusionOverride) {
    const mount = document.getElementById("mindmap-root-mount");
    if (!mount || !data) return;
    state.lastDashData = data;
    if (fusionOverride) state.fusionData = fusionOverride;
    ensureFusionData();

    const model = buildMindmapModel(data, state.fusionData);

    // On first render, auto-expand the most urgent branch (reddest) + geopolitics so user sees live tree immediately
    if (!state.initializedDefault) {
      state.initializedDefault = true;
      state.expandedBranches.clear();
      const firstBad = model.branches.find((b) => b.tone === "rose");
      if (firstBad) state.expandedBranches.add(firstBad.id);
      else state.expandedBranches.add("us_fomc");
      state.expandedBranches.add("geopolitics");
    }

    const r = model.root;
    const rMeta = toneMeta(r.tone);

    const filterBtns = [
      { id: "all", label: `🌐 Tất cả (${r.counts.bad + r.counts.warn + r.counts.good})` },
      { id: "bad", label: `🔴 Chỉ điểm Xấu (${r.counts.bad})` },
      { id: "good", label: `🟢 Chỉ điểm Tốt (${r.counts.good})` },
    ]
      .map(
        (b) =>
          `<button type="button" class="mm-filter-btn ${state.filter === b.id ? "active" : ""}" data-mm-filter="${b.id}">${esc(b.label)}</button>`
      )
      .join("");

    const branchesHtml = model.branches
      .map((br) => {
        const filteredChildren = br.children.filter((c) => {
          if (state.filter === "bad") return c.tone === "rose";
          if (state.filter === "good") return c.tone === "emerald";
          return true;
        });
        if (state.filter !== "all" && !filteredChildren.length) return "";

        const bMeta = toneMeta(br.tone);
        const isOpen = state.filter !== "all" || state.expandedBranches.has(br.id);

        const childrenHtml = filteredChildren
          .map((ch) => {
            const cMeta = toneMeta(ch.tone);
            const nodeOpen = state.expandedNodes.has(ch.id);
            const actsHtml = (ch.actions || [])
              .map((a) => {
                if (a.openBctc) {
                  return `<button type="button" class="mm-jump-btn" data-open-bctc="${esc(a.openBctc)}">${esc(a.label)}</button>`;
                }
                if (a.openWyckoff) {
                  return `<button type="button" class="mm-jump-btn" data-open-wyckoff="${esc(a.openWyckoff)}">${esc(a.label)}</button>`;
                }
                return `<button type="button" class="mm-jump-btn" data-mm-jump-tab="${esc(a.tab)}">${esc(a.label)}</button>`;
              })
              .join("");

            return `
              <div class="mm-node tone-${cMeta.cls} ${nodeOpen ? "open" : ""}">
                <button type="button" class="mm-node-head" data-mm-toggle-node="${esc(ch.id)}" aria-expanded="${nodeOpen ? "true" : "false"}">
                  <span class="mm-node-dot">${cMeta.icon}</span>
                  <div class="mm-node-main">
                    <div class="mm-node-title">${esc(ch.title)}</div>
                    <div class="mm-node-metric mono">${esc(ch.metric)}</div>
                  </div>
                  <span class="mm-pill ${cMeta.cls}">${cMeta.label}</span>
                  <span class="mm-chevron" aria-hidden="true">${nodeOpen ? "▾" : "▸"}</span>
                </button>
                ${
                  nodeOpen
                    ? `<div class="mm-node-detail">
                        <div class="mm-detail-row"><strong>Vì sao:</strong> ${esc(ch.why)}</div>
                        <div class="mm-detail-row"><strong>Tác động lên đầu tư VN:</strong> ${esc(ch.impact)}</div>
                        ${actsHtml ? `<div class="mm-detail-actions">${actsHtml}</div>` : ""}
                      </div>`
                    : ""
                }
              </div>`;
          })
          .join("");

        return `
          <div class="mm-branch tone-${bMeta.cls} ${isOpen ? "open" : ""}">
            <button type="button" class="mm-branch-head" data-mm-toggle-branch="${esc(br.id)}" aria-expanded="${isOpen ? "true" : "false"}">
              <div class="mm-branch-left">
                <span class="mm-branch-ico">${br.icon}</span>
                <div>
                  <div class="mm-branch-title">${esc(br.title)}</div>
                  <div class="mm-branch-sub">${esc(br.subtitle)}</div>
                </div>
              </div>
              <div class="mm-branch-right">
                <div class="mm-mini-counts">
                  ${br.badCnt ? `<span class="mm-cnt bad">🔴 ${br.badCnt}</span>` : ""}
                  ${br.warnCnt ? `<span class="mm-cnt warn">🟠 ${br.warnCnt}</span>` : ""}
                  ${br.goodCnt ? `<span class="mm-cnt good">🟢 ${br.goodCnt}</span>` : ""}
                </div>
                <span class="mm-pill ${bMeta.cls}">${bMeta.icon} ${bMeta.label}</span>
                <span class="mm-chevron" aria-hidden="true">${isOpen ? "▾" : "▸"}</span>
              </div>
            </button>
            ${isOpen ? `<div class="mm-children">${childrenHtml}</div>` : ""}
          </div>`;
      })
      .filter(Boolean)
      .join("");

    mount.innerHTML = `
      <div class="mm-toolbar">
        <div class="mm-filter-group">${filterBtns}</div>
        <div class="mm-tool-actions">
          <button type="button" class="mm-act-btn" data-mm-action="expand-all">⊞ Mở rộng hết</button>
          <button type="button" class="mm-act-btn" data-mm-action="collapse-all">⊟ Thu gọn</button>
          <button type="button" class="mm-act-btn primary" data-mm-jump-tab="strategy">📊 Sang Bàn Điều Khiển Đầy Đủ ↗</button>
        </div>
      </div>

      <div class="mm-root-card tone-${rMeta.cls}">
        <div class="mm-root-top">
          <div class="mm-root-badge ${rMeta.cls}">${rMeta.icon} TÍN HIỆU TỔNG QUAN HÔM NAY</div>
          <div class="mm-root-chips">
            <span class="mm-chip">La bàn Vĩ mô: <strong class="mono">${esc(r.score)}/100</strong></span>
            ${r.fomcDays !== null ? `<span class="mm-chip bad">FOMC: <strong class="mono">còn ${esc(r.fomcDays)} ngày</strong></span>` : ""}
            ${r.equityCap !== null ? `<span class="mm-chip warn">Trần CP: <strong class="mono">≤ ${esc(r.equityCap)}%</strong></span>` : ""}
            ${r.geoScore !== null ? `<span class="mm-chip ${r.geoScore < 45 ? "bad" : r.geoScore < 68 ? "warn" : "good"}">Địa chính trị: <strong class="mono">${esc(r.geoScore)}/100</strong></span>` : ""}
          </div>
        </div>
        <h2 class="mm-root-verdict">${esc(r.verdict)}</h2>
        <p class="mm-root-advice">${esc(r.advice)}</p>
        <div class="mm-checklist">
          <div class="mm-checklist-head">✅ 3 VIỆC CẦN LÀM HÔM NAY</div>
          <div class="mm-checklist-grid">
            ${(r.checklist || [])
              .map(
                (it) =>
                  `<div class="mm-check-item"><span class="mm-check-tag">${esc(it.tag)}</span><span>${esc(it.text)}</span></div>`
              )
              .join("")}
          </div>
        </div>
        <div class="mm-root-hint">👇 <strong>Cách đọc nhanh trong 5 giây:</strong> Nhấn vào bất kỳ nhánh nào bên dưới để sổ ra nguyên nhân → Nhấn tiếp vào từng tín hiệu để xem giải thích đời thường &amp; mở thẳng biểu đồ gốc.</div>
      </div>

      <div class="mm-tree-connector" aria-hidden="true"></div>

      <div class="mm-branches-grid">
        ${branchesHtml || `<div class="mm-empty">Không có tín hiệu nào khớp bộ lọc hiện tại. Hãy chọn "🌐 Tất cả".</div>`}
      </div>
    `;
  }

  // Delegated click handler on the mindmap mount
  document.addEventListener("click", (e) => {
    const fBtn = e.target.closest("[data-mm-filter]");
    if (fBtn) {
      state.filter = fBtn.dataset.mmFilter || "all";
      if (state.lastDashData) render(state.lastDashData);
      return;
    }

    const actBtn = e.target.closest("[data-mm-action]");
    if (actBtn) {
      const act = actBtn.dataset.mmAction;
      if (act === "expand-all") {
        ["us_fomc", "geopolitics", "vn_internal", "vn_market", "action_picks"].forEach((id) =>
          state.expandedBranches.add(id)
        );
        if (state.lastDashData) {
          const m = buildMindmapModel(state.lastDashData, state.fusionData);
          m.branches.forEach((b) => b.children.forEach((c) => state.expandedNodes.add(c.id)));
          render(state.lastDashData);
        }
      } else if (act === "collapse-all") {
        state.filter = "all";
        state.expandedBranches.clear();
        state.expandedNodes.clear();
        if (state.lastDashData) render(state.lastDashData);
      }
      return;
    }

    const brBtn = e.target.closest("[data-mm-toggle-branch]");
    if (brBtn) {
      const id = brBtn.dataset.mmToggleBranch;
      if (state.expandedBranches.has(id)) state.expandedBranches.delete(id);
      else state.expandedBranches.add(id);
      if (state.lastDashData) render(state.lastDashData);
      return;
    }

    const ndBtn = e.target.closest("[data-mm-toggle-node]");
    if (ndBtn) {
      const id = ndBtn.dataset.mmToggleNode;
      if (state.expandedNodes.has(id)) state.expandedNodes.delete(id);
      else state.expandedNodes.add(id);
      if (state.lastDashData) render(state.lastDashData);
      return;
    }

    const jmpBtn = e.target.closest("[data-mm-jump-tab]");
    if (jmpBtn && jmpBtn.dataset.mmJumpTab) {
      if (typeof window.VimoSwitchTab === "function") {
        window.VimoSwitchTab(jmpBtn.dataset.mmJumpTab);
      }
    }
  });

  window.MindmapModule = {
    render,
    setFusionData(fusion) {
      if (fusion && fusion.available) {
        state.fusionData = fusion;
        if (state.lastDashData) render(state.lastDashData, fusion);
      }
    },
  };
})();
