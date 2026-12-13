/* ============================================================================
 * VĨ MÔ PULSE — Modern Mindmap Canvas (v18 Pro — XMind / Miro / Linear Style)
 * 3 Modes:
 *   1. "radial" — Symmetric Bi-Directional Radial Mindmap on Dot-Grid Canvas
 *                 with Animated SVG Bezier Signal Flow, Pan/Zoom, Quick Search
 *                 & Floating Glass Inspector Drawer.
 *   2. "map"    — 3-Column Horizontal SVG Bezier Tree + Focus Mode.
 *   3. "list"   — Compact 3-Level Vertical Tree (Auto on Mobile <= 960px).
 * Zero external libraries, XSS-safe, Obsidian Dark & Warm Paper Light themes.
 * ============================================================================ */

(function () {
  "use strict";

  const state = {
    viewMode: window.innerWidth >= 768 ? "radial" : "list",
    filter: "all", // "all" | "bad" | "good"
    searchQuery: "",
    zoom: 1.0,
    userZoomed: false,
    panX: 0,
    panY: 0,
    selectedBranchId: null,
    selectedNodeId: null,
    drawerOpen: false,
    radialExpanded: new Set(["us_fomc", "geopolitics", "action_picks"]),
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
    if (tone === "rose") return { label: "XẤU", cls: "bad", icon: "🔴", stroke: "#f43f5e" };
    if (tone === "emerald") return { label: "TỐT", cls: "good", icon: "🟢", stroke: "#10b981" };
    return { label: "CẢNH BÁO", cls: "warn", icon: "🟠", stroke: "#f59e0b" };
  }

  function branchToneFromChildren(children) {
    if (!children || !children.length) return "amber";
    let bad = 0;
    let warn = 0;
    let good = 0;
    children.forEach((c) => {
      if (c.tone === "rose") bad += 1;
      else if (c.tone === "emerald") good += 1;
      else warn += 1;
    });
    if (bad >= 2 || (bad >= 1 && good === 0)) return "rose";
    if (bad > good) return "rose";
    if (bad === 0 && warn === 0 && good >= 1) return "emerald";
    if (bad === 0 && good > warn) return "emerald";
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

    // BRANCH 1 (LEFT): Vĩ mô Mỹ & Rủi ro Fed
    const b1Children = [];
    if (eg.has_upcoming_event) {
      const egTone = eg.level === "CRITICAL" ? "rose" : eg.level === "ELEVATED" ? "amber" : "emerald";
      b1Children.push({
        id: "b1_fomc_guard",
        tone: egTone,
        title: `Lịch FOMC ${eg.event_date_vn || "sắp tới"} (còn ${eg.days_until ?? "?"} ngày)`,
        metric: eg.hike_prob_pct !== null && eg.hike_prob_pct !== undefined
          ? `Tăng LS: ${num(eg.hike_prob_pct, 0, "%")}`
          : eg.label || "Theo dõi",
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
        metric: `Giữ ${num(fwNext.prob_hold, 0, "%")} · Tăng ${num(hikeP, 0, "%")}`,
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
        title: "Lạm phát Mỹ (CPI & PCE)",
        metric: `CPI ${num(cpiVal, 2, "%")} · PCE ${pceVal ? num(pceVal, 2, "%") : "—"}`,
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
        title: "Lợi suất TP Mỹ 10Y",
        metric: `US10Y ${num(y10, 2, "%")}${sp !== null ? ` (${signed(sp, 2, "%")})` : ""}`,
        why: ycTone === "rose"
          ? "Lợi suất US10Y ≥ 4.5% là vùng hút vốn mạnh về Mỹ, gây áp lực định giá cổ phiếu tăng trưởng."
          : ycTone === "emerald"
          ? "Lợi suất US10Y hạ nhiệt dưới 4.0%, giảm chi phí vốn toàn cầu."
          : "Lợi suất US10Y ở vùng trung tính 4.0%–4.5%.",
        impact: "US10Y tăng mạnh thường khiến khối ngoại bán ròng nhóm trụ VN30 và nhóm công nghệ/bất động sản.",
        actions: [{ label: "Xem Đường cong Lợi suất ↗", tab: "rates" }],
      });
    }

    // BRANCH 2 (LEFT): Địa chính trị, Chiến tranh & Petrodollar
    const b2Children = [];
    if (geo.available) {
      const m = geo.metrics || {};
      const brentP = m.brent_price ?? m.wti_price;
      const brent20 = m.brent_20d ?? m.wti_20d;
      const goldP = m.gold_price;
      const gold20 = m.gold_20d;
      const dxyP = m.dxy_price;
      const ita20 = m.ita_20d;
      const xle20 = m.xle_20d;

      const isCoolingHigh = brentP >= 85 && brent20 !== null && brent20 !== undefined && brent20 <= -8;
      const isOilShock = (!isCoolingHigh && brentP >= 90) || (brent20 !== null && brent20 !== undefined && brent20 >= 12);
      const oilTone = isOilShock ? "rose" : isCoolingHigh ? "amber" : (brentP && brentP <= 74 ? "emerald" : "amber");
      b2Children.push({
        id: "b2_oil",
        tone: oilTone,
        title: isCoolingHigh ? "Dầu Brent (Cao · ĐANG HẠ NHIỆT)" : "Giá Dầu Brent & Xung đột",
        metric: brentP ? `$${num(brentP, 2)} (${signed(brent20, 1, "%")} 20p)` : "Đang cập nhật",
        why: isCoolingHigh
          ? "Giá dầu vẫn trên $85 nhưng đã giảm sâu trong 20 phiên gần nhất — dấu hiệu rủi ro sốc nguồn cung đang dịu lại, tránh nhầm lẫn với cú sốc tăng mới."
          : oilTone === "rose"
          ? "Giá dầu leo thang mạnh phản ánh rủi ro gián đoạn nguồn cung / căng thẳng Trung Đông, kéo lạm phát quay lại."
          : oilTone === "emerald"
          ? "Giá dầu hạ nhiệt dưới $75/thùng — giảm áp lực lạm phát chi phí đẩy và hỗ trợ biên lợi nhuận doanh nghiệp."
          : "Giá dầu đang dao động vùng trung tính $75–$88/thùng, chưa gây cú sốc lạm phát.",
        impact: isCoolingHigh
          ? "Áp lực chi phí nhiên liệu đang hạ dần: nhóm Hàng không/Vận tải đỡ căng hơn, nhưng nhóm Dầu khí (GAS, PVS, PVD) có thể rung lắc ngắn hạn."
          : oilTone === "rose"
          ? "Hưởng lợi trực tiếp: Dầu khí (GAS, PVS, PVD) & Vận tải biển (HAH, PVT). Chịu thiệt: Hàng không (VJC) và nhóm nhạy cảm lãi suất."
          : "Mặt bằng dầu êm dịu giúp Fed dễ thở hơn và giảm chi phí nhiên liệu cho vận tải, sản xuất tại Việt Nam.",
        actions: [{ label: "Xem Tỷ giá & Hàng hóa ↗", tab: "fx" }],
      });

      const petroActive = !!geo.petrodollar_divergence;
      const petroTone = petroActive ? "rose" : (gold20 !== null && gold20 >= 6 ? "amber" : "emerald");
      const petroSig = (geo.signals || []).find((s) => s.code === "PETRODOLLAR_SHOCK" || s.code === "GOLD_BID" || s.code === "USD_SQUEEZE");
      b2Children.push({
        id: "b2_petro",
        tone: petroTone,
        title: "Petrodollar (Vàng × DXY)",
        metric: `Vàng $${num(goldP, 0)} · DXY ${num(dxyP, 2)}`,
        why: (petroSig && petroSig.detail) || "Theo dõi phân kỳ bất thường giữa Vàng và sức mạnh USD (Petrodollar erosion).",
        impact: petroActive
          ? "Dòng tiền toàn cầu phòng thủ cả Vàng lẫn USD — dấu hiệu dịch chuyển khỏi hệ thống Petrodollar truyền thống. Nên giữ tỷ trọng Vàng/Tiền mặt phòng vệ."
          : "Chưa xuất hiện cú sốc phân kỳ Petrodollar cực đoan; dòng tiền vẫn tuân theo quy luật USD – Vàng truyền thống.",
        actions: [{ label: "Xem Vàng SJC & DXY ↗", tab: "fx" }],
      });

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
        title: "Quốc phòng ITA & Năng lượng",
        metric: `ITA ${signed(ita20, 1, "%")} · XLE ${signed(xle20, 1, "%")}`,
        why: geo.label || "Đo lường dòng tiền tổ chức Mỹ đổ vào cổ phiếu quốc phòng và năng lượng.",
        impact: `Tại Việt Nam — Hưởng lợi: ${winnersTxt || "Dầu khí, Vàng"}. Chịu áp lực: ${losersTxt || "Hàng không, nhóm nhạy cảm lãi suất"}.`,
        actions: [{ label: "Soi BCTC GAS ↗", openBctc: "GAS" }, { label: "Soi Wyckoff VJC ↗", openWyckoff: "VJC" }],
      });

      // v21 Leading Macro: USD/CNY + Hang Seng (Lead indicator for USD/VND) & VIX + HYG Credit Stress
      if (m.cny_price) {
        const cnyBad = m.cny_price >= 7.25 || (m.cny_20d !== null && m.cny_20d >= 1.5);
        const cnyTone = cnyBad ? "rose" : m.cny_price <= 7.05 ? "emerald" : "amber";
        b2Children.push({
          id: "b2_cny_hsi",
          tone: cnyTone,
          title: "Tỷ giá CNY & Chứng khoán Á",
          metric: `USD/CNY ${num(m.cny_price, 3)} (${signed(m.cny_20d, 1, "%")})${m.hsi_20d !== null && m.hsi_20d !== undefined ? ` · HSI ${signed(m.hsi_20d, 1, "%")}` : ""}`,
          why: cnyBad
            ? "Đồng Nhân dân tệ đang suy yếu mạnh — thường đi trước áp lực mất giá tỷ giá USD/VND từ 1–2 tuần."
            : "Tỷ giá USD/CNY ổn định, chưa tạo sóng phá giá tiền tệ lan sang khu vực Đông Nam Á.",
          impact: "Việt Nam nhập nguyên liệu và cạnh tranh xuất khẩu trực tiếp với Trung Quốc nên USD/CNY là chỉ báo sớm cực nhạy cho tỷ giá và khối ngoại VN.",
          actions: [{ label: "Xem Tỷ giá 3 Tầng VN ↗", tab: "fx" }],
        });
      }
      if (m.vix_price || m.hyg_price) {
        const fearBad = (m.vix_price && m.vix_price >= 25) || (m.hyg_20d !== null && m.hyg_20d <= -2.5);
        const fearGood = m.vix_price && m.vix_price < 17 && (m.hyg_20d === null || m.hyg_20d >= 0);
        const fTone = fearBad ? "rose" : fearGood ? "emerald" : "amber";
        b2Children.push({
          id: "b2_vix_hyg",
          tone: fTone,
          title: "Sợ hãi VIX & Tín dụng HYG",
          metric: `VIX ${num(m.vix_price, 1)} · HYG ${signed(m.hyg_20d, 1, "%")} (20p)`,
          why: fearBad
            ? "Chỉ số sợ hãi VIX ≥ 25 hoặc trái phiếu rủi ro Mỹ (HYG) bị bán mạnh — tổ chức toàn cầu đang phòng thủ."
            : fearGood
            ? "VIX thấp (<17) & tín dụng HYG ổn định — khẩu vị rủi ro toàn cầu đang êm dịu."
            : "Tâm lý Phố Wall đang thận trọng mức trung bình (VIX 17–25).",
          impact: "Khi HYG gãy nền kèm VIX vọt trên 25, dòng vốn ETF ngoại thường rút ròng mạnh khỏi các thị trường cận biên/mới nổi như VN-Index.",
          actions: [{ label: "Xem Chiến lược VN-Index ↗", tab: "strategy" }],
        });
      }
    } else {
      b2Children.push({
        id: "b2_loading",
        tone: "amber",
        title: "Radar Địa chính trị",
        metric: "Đang đồng bộ Yahoo...",
        why: "Bấm nút Cập nhật trên thanh công cụ để đồng bộ giá dầu Brent, Vàng, DXY và ETF Quốc phòng.",
        impact: "Dữ liệu sẽ tự động cập nhật sau vài giây.",
        actions: [{ label: "Xem Tab Tỷ giá & Vàng ↗", tab: "fx" }],
      });
    }

    // BRANCH 3 (RIGHT): Nội tại Việt Nam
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
        title: "Tỷ giá USD/VND 3 Tầng",
        metric: `VCB ${Math.round(bankSell).toLocaleString("vi-VN")}₫${freeSell ? ` · TD ${Math.round(freeSell).toLocaleString("vi-VN")}₫` : ""}`,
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
        title: "Lãi suất Liên ngân hàng ON",
        metric: `ON ${num(onRate, 2, "%")}${ib.w1 ? ` · 1W ${num(ib.w1, 2, "%")}` : ""}`,
        why: ibTone === "rose"
          ? "Lãi suất liên ngân hàng ≥ 5% cho thấy thanh khoản hệ thống ngân hàng đang căng cục bộ."
          : ibTone === "emerald"
          ? "Thanh khoản hệ thống ngân hàng dồi dào (ON ≤ 3.5%), chi phí vốn rẻ hỗ trợ thị trường."
          : "Lãi suất liên ngân hàng ở vùng trung bình 3.5%–5.0%.",
        impact: "Thanh khoản hệ thống quyết định trực tiếp sức mua của dòng tiền lớn và margin trên thị trường chứng khoán.",
        actions: [{ label: "Xem LSLNH & Vĩ mô VN ↗", tab: "fx" }],
      });
    }

    const cbObj = (data.vn_bank_sector_rates && data.vn_bank_sector_rates.commercial_banks) || {};
    const bankSum = cbObj.summary || null;
    const ladder = cbObj.rate_ladder || {};
    if (bankSum && bankSum.total_banks) {
      const bTone = bankSum.tone || (bankSum.level === "HIGH" ? "rose" : bankSum.level === "CALM" ? "emerald" : "amber");
      const lendStr = ladder.lending_bds_low ? ` · Vay BĐS ~${num(ladder.lending_bds_low, 1)}–${num(ladder.lending_bds_high, 1)}%` : "";
      b3Children.push({
        id: "b3_bank_bds",
        tone: bTone,
        title: "LS Bank TM & Lãi vay BĐS",
        metric: `Quầy 12T ${num(bankSum.big4_avg_12m, 1)}–${num(bankSum.highest_12m && bankSum.highest_12m.rate, 1, "%")}${lendStr}`,
        why: `${bankSum.detail || ""} (Biểu niêm yết tại quầy CafeF ngày ${cbObj.source_date_vn || "hôm nay"}; ${ladder.media_note || ""})`,
        impact: `Cầu truyền dẫn 3 nấc: Niêm yết tại quầy → Online thực tế (${num(ladder.online_est_low, 1)}–${num(ladder.online_est_high, 1)}%) → Lãi vay BĐS thả nổi (${num(ladder.lending_bds_low, 1)}–${num(ladder.lending_bds_high, 1)}%). ${ladder.bds_zone || ""}`,
        actions: [{ label: "Xem Biểu đồ LS vs BĐS & 28 Bank ↗", tab: "fx" }],
      });
    }

    const vnPmiVal = kpis.vn_pmi && kpis.vn_pmi.value;
    if (vnPmiVal !== null && vnPmiVal !== undefined) {
      const pmiTone = Number(vnPmiVal) >= 50.5 ? "emerald" : Number(vnPmiVal) < 49.0 ? "rose" : "amber";
      b3Children.push({
        id: "b3_pmi",
        tone: pmiTone,
        title: "Sản xuất Việt Nam (PMI)",
        metric: `PMI VN ${num(vnPmiVal, 1)} điểm`,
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
        title: "Vàng SJC & Chênh lệch",
        metric: `SJC ${num(goldVn.sjc_bar.sell_m, 1, "tr")} (${signed(spPct, 1, "%")})`,
        why: gTone === "rose"
          ? "Chênh lệch vàng trong nước cao cho thấy tâm lý trú ẩn mạnh của dòng tiền dân cư."
          : "Chênh lệch vàng SJC đang trong tầm kiểm soát của NHNN.",
        impact: "Khi dân cư đổ tiền vào vàng, dòng tiền nhàn rỗi vào chứng khoán có xu hướng chậm lại.",
        actions: [{ label: "Xem Bảng Vàng SJC ↗", tab: "fx" }],
      });
    }

    // BRANCH 4 (RIGHT): VN-Index & Bẫy Kéo trụ
    const b4Children = [];
    if (vnIdx.available) {
      const above50 = vnIdx.ma50 ? vnIdx.close >= vnIdx.ma50 : null;
      const above200 = vnIdx.ma200 ? vnIdx.close >= vnIdx.ma200 : null;
      const vniTone = above50 && above200 ? "emerald" : (!above50 && !above200 ? "rose" : "amber");
      b4Children.push({
        id: "b4_vni",
        tone: vniTone,
        title: "Xu hướng VN-Index & P/E",
        metric: `${num(vnIdx.close, 1)} (${signed(vnIdx.pct, 2, "%")})${vniPe.pe ? ` · PE ${num(vniPe.pe, 1, "x")}` : ""}`,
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
        title: "Độ rộng HOSE (Xanh vỏ Đỏ lòng)",
        metric: `Tăng ${adv} · Giảm ${dec}`,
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
        title: "Phái sinh VN30F1M Basis",
        metric: `${num(f1m.close, 1)} · Basis ${signed(bas, 2)}đ`,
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
        title: "Khối ngoại (5 phiên)",
        metric: `${signed(f5, 0, " tỷ")} (1p: ${signed(flow.foreign_1d_bn, 0, " tỷ")})`,
        why: flTone === "rose"
          ? "Khối ngoại đang rút ròng mạnh — gây áp lực cung liên tục lên rổ VN30."
          : flTone === "emerald"
          ? "Khối ngoại mua ròng trở lại — lực đỡ quan trọng cho cổ phiếu vốn hóa lớn."
          : "Dòng tiền khối ngoại giao dịch cân bằng, không gây đột biến cung.",
        impact: "Ưu tiên các mã có câu chuyện nội tại tốt hoặc ít chịu áp lực xả ròng từ ETF ngoại.",
        actions: [{ label: "Xem Dòng tiền Khối ngoại ↗", tab: "strategy" }],
      });
    }

    if (!b4Children.length) {
      b4Children.push({
        id: "b4_syncing",
        tone: "amber",
        title: "Dữ liệu VN-Index & Độ rộng HOSE",
        metric: "Đang đồng bộ lại từ HOSE/VNDirect...",
        why: "Nguồn VNDirect/CafeF vừa phản hồi chậm tạm thời trong phiên đồng bộ gần nhất.",
        impact: "Bấm nút Cập nhật trên góc phải để tải lại dữ liệu chỉ số VN-Index, Độ rộng HOSE và Khối ngoại.",
        actions: [{ label: "Xem Chiến lược VN-Index ↗", tab: "strategy" }],
      });
    }

    // BRANCH 5 (RIGHT): Hành động & Cổ phiếu VN30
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
        title: "Phân bổ Danh mục",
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
          title: `Ưu tiên Lõi (${core.map((x) => x.ticker).join(", ")})`,
          metric: `${core.length} mã BCTC + Wyckoff khỏe`,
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
          title: `Canh chỉnh (${watch.slice(0, 4).map((x) => x.ticker).join(", ")})`,
          metric: `${watch.length} mã chờ điểm mua`,
          why: "Doanh nghiệp cơ bản tốt nhưng nên chờ rung lắc về hỗ trợ hoặc qua sự kiện vĩ mô lớn mới mở vị thế.",
          impact: "Đặt sẵn cảnh báo giá/Wyckoff thay vì mua đuổi trong phiên xanh.",
          actions: [{ label: "Mở Ma trận Hội tụ ↗", tab: "fusion" }],
        });
      }
      if (avoid.length) {
        b5Children.push({
          id: "b5_avoid",
          tone: "rose",
          title: `Tránh / Kéo trụ (${avoid.map((x) => x.ticker).join(", ")})`,
          metric: `${avoid.length} mã rủi ro / méo chỉ số`,
          why: avoid.map((x) => `${x.ticker}: ${x.reason || "Rủi ro định giá/kỹ thuật"}`).join(" · "),
          impact: "Không dùng các mã này để đại diện cho sức khỏe chung của thị trường và hạn chế bắt đáy sớm.",
          actions: avoid.slice(0, 2).map((x) => ({ label: `Soi Wyckoff ${x.ticker} ↗`, openWyckoff: x.ticker })),
        });
      }
    } else {
      b5Children.push({
        id: "b5_fusion_wait",
        tone: "amber",
        title: "Bộ lọc VN30 (BCTC × Wyckoff)",
        metric: state.fusionLoading ? "Đang tải ma trận..." : "Mở Hội tụ 3-in-1",
        why: "Hệ thống đang tổng hợp điểm BCTC, Wyckoff và Vĩ mô cho rổ VN30.",
        impact: "Sẽ tự động hiển thị danh sách Mua lõi / Theo dõi / Cần tránh ngay khi tải xong.",
        actions: [{ label: "Mở Hội tụ 3-in-1 ngay ↗", tab: "fusion" }],
      });
    }

    const branches = [
      {
        id: "us_fomc",
        side: "left",
        icon: "🌍",
        title: "Vĩ mô Mỹ & Fed",
        horizon: "DÀI HẠN · 6–12T",
        horizonTone: "long",
        subtitle: eg.has_upcoming_event ? `FOMC ${eg.event_date_vn} (${eg.days_until}d)` : "FedWatch · CPI · US10Y",
        children: b1Children,
      },
      {
        id: "geopolitics",
        side: "left",
        icon: "⚔️",
        title: "Địa chính trị & Petro",
        horizon: "TRUNG HẠN · 1–3T",
        horizonTone: "mid",
        subtitle: geo.available ? `An toàn ${geo.score}/100 · ${geo.severity || "LIVE"}` : "Dầu Brent · Vàng × DXY",
        children: b2Children,
      },
      {
        id: "vn_internal",
        side: "right",
        icon: "🇻🇳",
        title: "Nội tại Việt Nam",
        horizon: "TRUNG HẠN · 1–3T",
        horizonTone: "mid",
        subtitle: "Tỷ giá · LSLNH · PMI",
        children: b3Children,
      },
      {
        id: "vn_market",
        side: "right",
        icon: "📊",
        title: "VN-Index & Kéo trụ",
        horizon: "NGẮN HẠN · 1–4W",
        horizonTone: "short",
        subtitle: "Xu hướng · Độ rộng · Ngoại",
        children: b4Children,
      },
      {
        id: "action_picks",
        side: "right",
        icon: "💎",
        title: "Hành động & VN30",
        horizon: "KẾT LUẬN CIO",
        horizonTone: "cio",
        subtitle: "Tỷ trọng · Mã Lõi · Tránh",
        children: b5Children,
      },
    ].map((br) => {
      const tone = branchToneFromChildren(br.children);
      const badCnt = br.children.filter((c) => c.tone === "rose").length;
      const goodCnt = br.children.filter((c) => c.tone === "emerald").length;
      const warnCnt = br.children.filter((c) => c.tone === "amber").length;
      return { ...br, tone, badCnt, goodCnt, warnCnt };
    });

    const totalScore = st.total_score ?? 50;
    const allBad = branches.reduce((s, b) => s + b.badCnt, 0);
    const allGood = branches.reduce((s, b) => s + b.goodCnt, 0);
    const allWarn = branches.reduce((s, b) => s + b.warnCnt, 0);

    let rootTone = "amber";
    let rootVerdict = "THẬN TRỌNG · PHÂN HÓA";
    let rootAdvice = "Đan xen cơ hội & rủi ro. Bấm nhánh bất kỳ để soi chi tiết.";
    if (eg.level === "CRITICAL" || totalScore < 42 || allBad >= 5) {
      rootTone = "rose";
      rootVerdict = "BÁO XẤU · PHÒNG THỦ CAO";
      rootAdvice = "Nhiều tín hiệu đỏ. Giữ tiền mặt cao, siết margin & chỉ giữ mã lõi.";
    } else if (totalScore >= 62 && allBad <= 2 && eg.level !== "ELEVATED") {
      rootTone = "emerald";
      rootVerdict = "TÍN HIỆU TỐT · THUẬN LỢI";
      rootAdvice = "Vĩ mô & dòng tiền ủng hộ tăng. Chọn cổ phiếu hội tụ điểm cao.";
    }

    const eqAlloc = (alloc.find((a) => /cổ phiếu/i.test(a.name || "")) || {}).weight;
    const cashAlloc = (alloc.find((a) => /tiền mặt/i.test(a.name || "")) || {}).weight;
    const capPct = eg.has_upcoming_event && eg.max_equity_cap_pct !== undefined ? eg.max_equity_cap_pct : eqAlloc;
    const item1 = capPct !== null && capPct !== undefined
      ? (capPct <= 30
        ? `Siết tỷ trọng CP ≤ ${capPct}% (tiền mặt ~${cashAlloc ?? (100 - capPct)}%), không dùng margin & không bình quân giá xuống.`
        : capPct >= 60
        ? `Duy trì CP quanh ${capPct}%, giải ngân từng phần khi thị trường rung lắc về hỗ trợ.`
        : `Giữ cân bằng ${capPct}% CP / ${cashAlloc ?? 40}% tiền mặt & phòng vệ, hạn chế mua đuổi phiên xanh.`)
      : "Giữ kỷ luật quản trị vốn, tránh đòn bẩy cao khi vĩ mô còn nhiều biến số.";

    const item2 = eg.has_upcoming_event
      ? `Kỷ luật trước FOMC ${eg.event_date_vn || ""} (còn ${eg.days_until ?? "?"} ngày): không mở vị thế lớn mới trước giờ công bố lãi suất.`
      : (geo.available && geo.severity === "HIGH"
        ? `Cảnh giác địa chính trị (${geo.score}/100): theo dõi dầu Brent & tỷ giá; giữ Vàng/Tiền mặt phòng vệ.`
        : `Theo dõi sát Độ rộng HOSE (tránh bẫy Xanh vỏ Đỏ lòng) và tỷ giá 3 tầng để xác nhận dòng tiền thật.`);

    const coreList = (diag && diag.conviction_buckets && diag.conviction_buckets.core_buy || []).map((x) => x.ticker);
    const avoidList = (diag && diag.conviction_buckets && diag.conviction_buckets.avoid_distortion || []).map((x) => x.ticker);
    const item3 = coreList.length
      ? `Ưu tiên nhóm Lõi (${coreList.join(", ")}); ${avoidList.length ? `tránh mua đuổi nhóm rủi ro (${avoidList.join(", ")})` : "chỉ chọn mã BCTC tốt + Wyckoff tích lũy"}.`
      : `Ưu tiên nền tảng BCTC vững & cổ tức tiền mặt (SAB, CTG, VNM); tránh kéo trụ méo chỉ số (VIC, VJC).`;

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
        dualHorizon: st.dual_horizon || null,
        equityCap: eg.has_upcoming_event ? eg.max_equity_cap_pct : null,
        fomcDays: eg.has_upcoming_event ? eg.days_until : null,
        geoScore: geo.available ? geo.score : null,
        counts: { bad: allBad, warn: allWarn, good: allGood },
      },
      branches,
    };
  }

  function matchesSearch(item, q) {
    if (!q) return false;
    const hay = `${item.title || ""} ${item.metric || ""} ${item.why || ""} ${item.impact || ""}`.toLowerCase();
    return hay.includes(q);
  }

  function filterBranchChildren(children) {
    return (children || []).filter((c) => {
      if (state.filter === "bad") return c.tone === "rose";
      if (state.filter === "good") return c.tone === "emerald";
      return true;
    });
  }

  function renderActionButtons(actions) {
    return (actions || [])
      .map((a) => {
        if (a.openBctc) return `<button type="button" class="mm-jump-btn" data-open-bctc="${esc(a.openBctc)}">${esc(a.label)}</button>`;
        if (a.openWyckoff) return `<button type="button" class="mm-jump-btn" data-open-wyckoff="${esc(a.openWyckoff)}">${esc(a.label)}</button>`;
        return `<button type="button" class="mm-jump-btn" data-mm-jump-tab="${esc(a.tab)}">${esc(a.label)}</button>`;
      })
      .join("");
  }

  // Draw animated SVG Bezier connectors for Radial Bi-Directional Canvas
  function drawRadialSvg() {
    const world = document.getElementById("mm-radial-world");
    const svg = document.getElementById("mm-radial-svg");
    const hub = document.getElementById("mm-radial-hub");
    if (!world || !svg || !hub) return;

    const scale = state.zoom || 1;
    const wRect = world.getBoundingClientRect();
    if (wRect.width < 10 || wRect.height < 10) return;

    const width = wRect.width / scale;
    const height = wRect.height / scale;
    svg.setAttribute("viewBox", `0 0 ${Math.round(width)} ${Math.round(height)}`);
    svg.setAttribute("width", String(Math.round(width)));
    svg.setAttribute("height", String(Math.round(height)));

    const pt = (rect, xSide) => ({
      x: ((xSide === "left" ? rect.left : rect.right) - wRect.left) / scale,
      y: (rect.top + rect.height / 2 - wRect.top) / scale,
    });

    const hRect = hub.getBoundingClientRect();
    const hLeft = pt(hRect, "left");
    const hRight = pt(hRect, "right");

    const paths = [];
    const branchEls = world.querySelectorAll("[data-mm-radial-branch]");

    branchEls.forEach((bEl) => {
      const brId = bEl.dataset.mmRadialBranch;
      const side = bEl.dataset.mmSide || "right";
      const stroke = bEl.dataset.mmStroke || "#38bdf8";
      const isExpanded = bEl.classList.contains("expanded");
      const bRect = bEl.getBoundingClientRect();

      const start = side === "left" ? hLeft : hRight;
      const end = pt(bRect, side === "left" ? "right" : "left");
      const dx = (end.x - start.x) * 0.54;
      const d = `M ${start.x.toFixed(1)} ${start.y.toFixed(1)} C ${(start.x + dx).toFixed(1)} ${start.y.toFixed(1)}, ${(end.x - dx).toFixed(1)} ${end.y.toFixed(1)}, ${end.x.toFixed(1)} ${end.y.toFixed(1)}`;

      // Base glowing wire
      paths.push(
        `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${isExpanded ? 2.4 : 1.5}" stroke-opacity="${isExpanded ? 0.55 : 0.28}" stroke-linecap="round" />`
      );
      // Animated signal pulse along expanded branches
      if (isExpanded) {
        paths.push(
          `<path d="${d}" class="mm-flow-line" fill="none" stroke="${stroke}" stroke-width="2.4" stroke-opacity="0.95" stroke-linecap="round" />`
        );
      }
      // Port dots
      paths.push(`<circle cx="${start.x.toFixed(1)}" cy="${start.y.toFixed(1)}" r="3.2" fill="${stroke}" opacity="0.85" />`);
      paths.push(`<circle cx="${end.x.toFixed(1)}" cy="${end.y.toFixed(1)}" r="3.4" fill="${stroke}" opacity="${isExpanded ? 1 : 0.55}" />`);

      // Branch -> Leaf connectors
      if (isExpanded) {
        const bOuter = pt(bRect, side === "left" ? "left" : "right");
        const leafEls = world.querySelectorAll(`[data-mm-parent-branch="${brId}"]`);
        leafEls.forEach((lEl) => {
          const lRect = lEl.getBoundingClientRect();
          const lInner = pt(lRect, side === "left" ? "right" : "left");
          const lStroke = lEl.dataset.mmStroke || stroke;
          const isSel = lEl.classList.contains("selected") || lEl.classList.contains("mm-match");
          const ldx = (lInner.x - bOuter.x) * 0.52;
          const ld = `M ${bOuter.x.toFixed(1)} ${bOuter.y.toFixed(1)} C ${(bOuter.x + ldx).toFixed(1)} ${bOuter.y.toFixed(1)}, ${(lInner.x - ldx).toFixed(1)} ${lInner.y.toFixed(1)}, ${lInner.x.toFixed(1)} ${lInner.y.toFixed(1)}`;
          paths.push(
            `<path d="${ld}" fill="none" stroke="${lStroke}" stroke-width="${isSel ? 2.2 : 1.4}" stroke-opacity="${isSel ? 0.92 : 0.45}" stroke-linecap="round" />`
          );
          paths.push(`<circle cx="${lInner.x.toFixed(1)}" cy="${lInner.y.toFixed(1)}" r="2.8" fill="${lStroke}" opacity="0.9" />`);
        });
      }
    });

    svg.innerHTML = paths.join("");
  }

  // Draw SVG Bezier connectors for 3-Column Horizontal Map
  function drawHorizontalSvg() {
    const canvas = document.getElementById("mm-canvas");
    const svg = document.getElementById("mm-svg-layer");
    const rootEl = document.getElementById("mm-canvas-root");
    if (!canvas || !svg || !rootEl) return;

    const cRect = canvas.getBoundingClientRect();
    if (cRect.width < 10 || cRect.height < 10) return;

    svg.setAttribute("viewBox", `0 0 ${Math.round(cRect.width)} ${Math.round(cRect.height)}`);
    svg.setAttribute("width", String(Math.round(cRect.width)));
    svg.setAttribute("height", String(Math.round(cRect.height)));

    const rRect = rootEl.getBoundingClientRect();
    const rx = rRect.right - cRect.left;
    const ry = rRect.top + rRect.height / 2 - cRect.top;

    const paths = [];
    const branchEls = canvas.querySelectorAll("[data-mm-select-branch]");
    let activeBranchEl = null;

    branchEls.forEach((bEl) => {
      const bRect = bEl.getBoundingClientRect();
      const bx = bRect.left - cRect.left;
      const by = bRect.top + bRect.height / 2 - cRect.top;
      const isFocused = bEl.classList.contains("focused");
      const stroke = bEl.dataset.mmStroke || "#64748b";
      const dx = Math.max(24, (bx - rx) * 0.52);
      const d = `M ${rx.toFixed(1)} ${ry.toFixed(1)} C ${(rx + dx).toFixed(1)} ${ry.toFixed(1)}, ${(bx - dx).toFixed(1)} ${by.toFixed(1)}, ${bx.toFixed(1)} ${by.toFixed(1)}`;
      paths.push(
        `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${isFocused ? 2.6 : 1.4}" stroke-opacity="${isFocused ? 0.85 : 0.28}" stroke-linecap="round" />`
      );
      if (isFocused) {
        paths.push(`<path d="${d}" class="mm-flow-line" fill="none" stroke="${stroke}" stroke-width="2.4" stroke-opacity="0.95" stroke-linecap="round" />`);
        activeBranchEl = bEl;
      }
    });

    if (activeBranchEl) {
      const abRect = activeBranchEl.getBoundingClientRect();
      const ax = abRect.right - cRect.left;
      const ay = abRect.top + abRect.height / 2 - cRect.top;
      canvas.querySelectorAll("[data-mm-select-node]").forEach((nEl) => {
        const nRect = nEl.getBoundingClientRect();
        const nx = nRect.left - cRect.left;
        const ny = nRect.top + nRect.height / 2 - cRect.top;
        const isSel = nEl.classList.contains("selected");
        const stroke = nEl.dataset.mmStroke || "#38bdf8";
        const dx = Math.max(22, (nx - ax) * 0.52);
        const d = `M ${ax.toFixed(1)} ${ay.toFixed(1)} C ${(ax + dx).toFixed(1)} ${ay.toFixed(1)}, ${(nx - dx).toFixed(1)} ${ny.toFixed(1)}, ${nx.toFixed(1)} ${ny.toFixed(1)}`;
        paths.push(
          `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${isSel ? 2.4 : 1.5}" stroke-opacity="${isSel ? 0.92 : 0.42}" stroke-linecap="round" />`
        );
      });
    }

    svg.innerHTML = paths.join("");
  }

  function renderRadialCanvas(model) {
    const r = model.root;
    const rMeta = toneMeta(r.tone);
    const q = (state.searchQuery || "").trim().toLowerCase();

    const leftBranches = [];
    const rightBranches = [];
    let selectedObj = null;

    model.branches.forEach((br) => {
      const filtered = filterBranchChildren(br.children);
      if (state.filter !== "all" && !filtered.length) return;
      const hasSearchMatch = q ? filtered.some((c) => matchesSearch(c, q)) : false;
      const isExpanded = state.radialExpanded.has(br.id) || hasSearchMatch || state.filter !== "all";
      const packed = { ...br, filtered, isExpanded };
      if (br.side === "left") leftBranches.push(packed);
      else rightBranches.push(packed);
      filtered.forEach((c) => {
        if (c.id === state.selectedNodeId) selectedObj = { branch: br, node: c };
      });
    });

    const renderWingCluster = (br) => {
      const bMeta = toneMeta(br.tone);
      const isLeft = br.side === "left";
      const branchBtn = `
        <button type="button" class="mm-rad-branch tone-${bMeta.cls} ${br.isExpanded ? "expanded" : ""}"
                data-mm-radial-branch="${esc(br.id)}" data-mm-side="${br.side}" data-mm-stroke="${bMeta.stroke}">
          <div class="mm-rad-br-row">
            <span class="mm-rad-ico">${br.icon}</span>
            <div class="mm-rad-br-txt">
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                <span class="mm-rad-br-title">${esc(br.title)}</span>
                ${br.horizon ? `<span style="font-size:9.5px;font-weight:700;letter-spacing:.04em;padding:1px 6px;border-radius:999px;background:${br.horizonTone === "long" ? "rgba(56,189,248,0.16)" : br.horizonTone === "short" ? "rgba(245,158,11,0.16)" : br.horizonTone === "cio" ? "rgba(192,132,252,0.16)" : "rgba(148,163,184,0.16)"};color:${br.horizonTone === "long" ? "#38bdf8" : br.horizonTone === "short" ? "#fbbf24" : br.horizonTone === "cio" ? "#c084fc" : "#cbd5e1"}">${esc(br.horizon)}</span>` : ""}
              </div>
              <div class="mm-rad-br-sub">${esc(br.subtitle)}</div>
            </div>
            <span class="mm-pill ${bMeta.cls}">${bMeta.label}</span>
          </div>
          <div class="mm-rad-br-foot">
            <div class="mm-mini-counts">
              ${br.badCnt ? `<span class="mm-cnt bad">🔴 ${br.badCnt}</span>` : ""}
              ${br.warnCnt ? `<span class="mm-cnt warn">🟠 ${br.warnCnt}</span>` : ""}
              ${br.goodCnt ? `<span class="mm-cnt good">🟢 ${br.goodCnt}</span>` : ""}
            </div>
            <span class="mm-rad-toggle">${br.isExpanded ? "Thu gọn" : `Mở ${br.filtered.length} nhánh`}</span>
          </div>
        </button>`;

      const leavesHtml = br.isExpanded
        ? `<div class="mm-rad-leaves ${isLeft ? "left" : "right"}">
            ${br.filtered
              .map((ch) => {
                const cMeta = toneMeta(ch.tone);
                const isSel = state.drawerOpen && state.selectedNodeId === ch.id;
                const isMatch = q ? matchesSearch(ch, q) : false;
                const isDim = q && !isMatch;
                return `
                  <button type="button"
                          class="mm-rad-leaf tone-${cMeta.cls} ${isSel ? "selected" : ""} ${isMatch ? "mm-match" : ""} ${isDim ? "mm-dim" : ""}"
                          data-mm-open-drawer="${esc(ch.id)}"
                          data-mm-parent-branch="${esc(br.id)}"
                          data-mm-stroke="${cMeta.stroke}">
                    <span class="mm-leaf-dot">${cMeta.icon}</span>
                    <div class="mm-leaf-body">
                      <div class="mm-leaf-title">${esc(ch.title)}</div>
                      <div class="mm-leaf-metric mono">${esc(ch.metric)}</div>
                    </div>
                  </button>`;
              })
              .join("")}
          </div>`
        : "";

      return `<div class="mm-rad-cluster ${isLeft ? "left" : "right"}">${isLeft ? leavesHtml + branchBtn : branchBtn + leavesHtml}</div>`;
    };

    // SVG circular progress ring for center hub score
    const scorePct = Math.max(0, Math.min(100, Number(r.score) || 0));
    const radius = 34;
    const circ = 2 * Math.PI * radius;
    const dashOffset = circ * (1 - scorePct / 100);

    let drawerHtml = "";
    if (state.drawerOpen && selectedObj) {
      const { branch, node } = selectedObj;
      const nMeta = toneMeta(node.tone);
      drawerHtml = `
        <aside class="mm-drawer tone-${nMeta.cls}" role="dialog" aria-label="Chi tiết tín hiệu">
          <div class="mm-drawer-top">
            <span class="mm-pill ${nMeta.cls}">${nMeta.icon} ${nMeta.label}</span>
            <span class="mm-insp-branch">${branch.icon} ${esc(branch.title)}</span>
            <button type="button" class="mm-drawer-close" data-mm-close-drawer="1" aria-label="Đóng">✕</button>
          </div>
          <h3 class="mm-insp-title">${esc(node.title)}</h3>
          <div class="mm-insp-metric mono">${esc(node.metric)}</div>
          <div class="mm-insp-sec">
            <div class="mm-insp-lbl">Vì sao tín hiệu này như vậy?</div>
            <p>${esc(node.why)}</p>
          </div>
          <div class="mm-insp-sec">
            <div class="mm-insp-lbl">Tác động lên đầu tư Việt Nam</div>
            <p>${esc(node.impact)}</p>
          </div>
          <div class="mm-detail-actions">${renderActionButtons(node.actions)}</div>
        </aside>`;
    }

    const transform = `translate(${state.panX}px, ${state.panY}px) scale(${state.zoom})`;

    return `
      <div class="mm-radial-stage" id="mm-radial-stage">
        <div class="mm-stage-hint">🖱️ Kéo để di chuyển sơ đồ · Bấm nhánh để bung/thu · Bấm tín hiệu để mở giải thích chi tiết</div>

        <div class="mm-radial-world" id="mm-radial-world" style="transform:${transform}">
          <svg class="mm-radial-svg" id="mm-radial-svg" aria-hidden="true"></svg>

          <div class="mm-rad-wing left">
            <div class="mm-wing-label">NGOẠI LỰC TOÀN CẦU</div>
            ${leftBranches.map(renderWingCluster).join("")}
          </div>

          <div class="mm-rad-center">
            <div class="mm-hub-card tone-${rMeta.cls}" id="mm-radial-hub">
              <div class="mm-hub-ring">
                <svg width="84" height="84" viewBox="0 0 84 84">
                  <circle cx="42" cy="42" r="${radius}" fill="none" stroke="rgba(148,163,184,0.18)" stroke-width="6" />
                  <circle cx="42" cy="42" r="${radius}" fill="none" stroke="${rMeta.stroke}" stroke-width="6"
                          stroke-linecap="round" stroke-dasharray="${circ.toFixed(1)}" stroke-dashoffset="${dashOffset.toFixed(1)}"
                          transform="rotate(-90 42 42)" />
                </svg>
                <div class="mm-hub-score mono">
                  <strong>${esc(r.score)}</strong>
                  <span>/100</span>
                </div>
              </div>
              <div class="mm-root-badge ${rMeta.cls}">${rMeta.icon} TỔNG QUAN 2 TẦNG</div>
              <h2 class="mm-hub-verdict">${esc((r.dualHorizon && r.dualHorizon.quadrant_label) || r.verdict)}</h2>
              ${
                r.dualHorizon
                  ? `<div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;width:100%;margin:6px 0 8px">
                      <div style="padding:6px 8px;border-radius:8px;background:rgba(56,189,248,0.10);border:1px solid rgba(56,189,248,0.28);text-align:center">
                        <div style="font-size:9.5px;font-weight:700;letter-spacing:.04em;color:#38bdf8">🏛️ DÀI HẠN (6–12T)</div>
                        <div class="mono" style="font-size:15px;font-weight:800;color:${r.dualHorizon.cycle_score >= 55 ? "#34d399" : r.dualHorizon.cycle_score < 45 ? "#fb7185" : "#fbbf24"}">${esc(r.dualHorizon.cycle_score)}/100</div>
                      </div>
                      <div style="padding:6px 8px;border-radius:8px;background:rgba(245,158,11,0.10);border:1px solid rgba(245,158,11,0.28);text-align:center">
                        <div style="font-size:9.5px;font-weight:700;letter-spacing:.04em;color:#fbbf24">⚡ NGẮN HẠN (1–4W)</div>
                        <div class="mono" style="font-size:15px;font-weight:800;color:${r.dualHorizon.pulse_score >= 55 ? "#34d399" : r.dualHorizon.pulse_score < 45 ? "#fb7185" : "#fbbf24"}">${esc(r.dualHorizon.pulse_score)}/100</div>
                      </div>
                    </div>`
                  : ""
              }
              <p class="mm-hub-advice">${esc((r.dualHorizon && r.dualHorizon.quadrant_action) || r.advice)}</p>
              <div class="mm-hub-pills">
                ${r.geoScore !== null ? `<span class="mm-chip">Địa chính trị <strong class="mono">${esc(r.geoScore)}</strong></span>` : ""}
                ${r.fomcDays !== null ? `<span class="mm-chip bad">FOMC <strong class="mono">${esc(r.fomcDays)}d</strong></span>` : ""}
                ${r.equityCap !== null ? `<span class="mm-chip warn">CP <strong class="mono">≤${esc(r.equityCap)}%</strong></span>` : ""}
              </div>
            </div>
          </div>

          <div class="mm-rad-wing right">
            <div class="mm-wing-label">NỘI LỰC &amp; HÀNH ĐỘNG VIỆT NAM</div>
            ${rightBranches.map(renderWingCluster).join("")}
          </div>
        </div>

        ${drawerHtml}

        <div class="mm-zoom-dock" role="group" aria-label="Điều khiển phóng to thu nhỏ sơ đồ">
          <button type="button" class="mm-zoom-btn" data-mm-zoom="-0.1" title="Thu nhỏ">−</button>
          <span class="mm-zoom-pct mono">${Math.round(state.zoom * 100)}%</span>
          <button type="button" class="mm-zoom-btn" data-mm-zoom="0.1" title="Phóng to">+</button>
          <button type="button" class="mm-zoom-btn reset" data-mm-zoom="reset" title="Căn giữa về 100%">⌖ Căn giữa</button>
        </div>
      </div>`;
  }

  function renderHorizontalMap(model) {
    const r = model.root;
    const rMeta = toneMeta(r.tone);

    const visibleBranches = model.branches
      .map((br) => ({ ...br, filtered: filterBranchChildren(br.children) }))
      .filter((br) => state.filter === "all" || br.filtered.length > 0);

    if (!visibleBranches.length) {
      return `<div class="mm-empty">Không có tín hiệu nào khớp bộ lọc hiện tại. Hãy chọn "🌐 Tất cả".</div>`;
    }

    let activeBr = visibleBranches.find((b) => b.id === state.selectedBranchId) || visibleBranches[0];
    state.selectedBranchId = activeBr.id;

    let activeNode = activeBr.filtered.find((c) => c.id === state.selectedNodeId) || activeBr.filtered[0];
    state.selectedNodeId = activeNode ? activeNode.id : null;

    const branchesColHtml = visibleBranches
      .map((br) => {
        const bMeta = toneMeta(br.tone);
        const focused = br.id === activeBr.id;
        return `
          <button type="button" class="mm-map-branch tone-${bMeta.cls} ${focused ? "focused" : "dimmed"}"
                  data-mm-select-branch="${esc(br.id)}" data-mm-stroke="${bMeta.stroke}">
            <div class="mm-map-br-top">
              <span class="mm-map-br-ico">${br.icon}</span>
              <span class="mm-map-br-title">${esc(br.title)}</span>
              <span class="mm-pill ${bMeta.cls}">${bMeta.label}</span>
            </div>
            <div class="mm-map-br-sub">${esc(br.subtitle)}</div>
            <div class="mm-map-br-counts">
              ${br.badCnt ? `<span class="mm-cnt bad">🔴 ${br.badCnt}</span>` : ""}
              ${br.warnCnt ? `<span class="mm-cnt warn">🟠 ${br.warnCnt}</span>` : ""}
              ${br.goodCnt ? `<span class="mm-cnt good">🟢 ${br.goodCnt}</span>` : ""}
            </div>
          </button>`;
      })
      .join("");

    const nodesColHtml = activeBr.filtered
      .map((ch) => {
        const cMeta = toneMeta(ch.tone);
        const isSel = activeNode && ch.id === activeNode.id;
        return `
          <button type="button" class="mm-map-node tone-${cMeta.cls} ${isSel ? "selected" : ""}"
                  data-mm-select-node="${esc(ch.id)}" data-mm-stroke="${cMeta.stroke}">
            <span class="mm-node-dot">${cMeta.icon}</span>
            <div class="mm-map-node-body">
              <div class="mm-map-node-title">${esc(ch.title)}</div>
              <div class="mm-map-node-metric mono">${esc(ch.metric)}</div>
            </div>
            <span class="mm-pill ${cMeta.cls}">${cMeta.label}</span>
          </button>`;
      })
      .join("");

    let inspectorHtml = "";
    if (activeNode) {
      const nMeta = toneMeta(activeNode.tone);
      inspectorHtml = `
        <div class="mm-inspector tone-${nMeta.cls}">
          <div class="mm-insp-head">
            <span class="mm-pill ${nMeta.cls}">${nMeta.icon} ${nMeta.label}</span>
            <span class="mm-insp-branch">${activeBr.icon} ${esc(activeBr.title)}</span>
          </div>
          <h3 class="mm-insp-title">${esc(activeNode.title)}</h3>
          <div class="mm-insp-metric mono">${esc(activeNode.metric)}</div>
          <div class="mm-insp-sec">
            <div class="mm-insp-lbl">Vì sao tín hiệu này như vậy?</div>
            <p>${esc(activeNode.why)}</p>
          </div>
          <div class="mm-insp-sec">
            <div class="mm-insp-lbl">Tác động lên đầu tư Việt Nam</div>
            <p>${esc(activeNode.impact)}</p>
          </div>
          <div class="mm-detail-actions">${renderActionButtons(activeNode.actions)}</div>
        </div>`;
    }

    return `
      <div class="mm-canvas" id="mm-canvas">
        <svg class="mm-svg-layer" id="mm-svg-layer" aria-hidden="true"></svg>
        <div class="mm-col mm-col-root">
          <div class="mm-map-root tone-${rMeta.cls}" id="mm-canvas-root">
            <div class="mm-root-badge ${rMeta.cls}">${rMeta.icon} TỔNG QUAN HÔM NAY</div>
            <h2 class="mm-map-verdict">${esc(r.verdict)}</h2>
            <p class="mm-map-advice">${esc(r.advice)}</p>
            <div class="mm-map-kpis">
              <div class="mm-map-kpi"><span>La bàn Vĩ mô</span><strong class="mono">${esc(r.score)}/100</strong></div>
              ${r.geoScore !== null ? `<div class="mm-map-kpi"><span>Địa chính trị</span><strong class="mono">${esc(r.geoScore)}/100</strong></div>` : ""}
              ${r.fomcDays !== null ? `<div class="mm-map-kpi bad"><span>FOMC</span><strong class="mono">còn ${esc(r.fomcDays)}d</strong></div>` : ""}
              ${r.equityCap !== null ? `<div class="mm-map-kpi warn"><span>Trần CP</span><strong class="mono">≤ ${esc(r.equityCap)}%</strong></div>` : ""}
            </div>
          </div>
        </div>
        <div class="mm-col mm-col-branches">
          <div class="mm-col-cap">5 NHÁNH PHÂN TÍCH (Bấm để tập trung)</div>
          ${branchesColHtml}
        </div>
        <div class="mm-col mm-col-nodes">
          <div class="mm-col-cap">TÍN HIỆU CHI TIẾT · ${esc(activeBr.title.toUpperCase())}</div>
          <div class="mm-map-nodes-list">${nodesColHtml}</div>
          ${inspectorHtml}
        </div>
      </div>`;
  }

  function renderVerticalList(model) {
    const branchesHtml = model.branches
      .map((br) => {
        const filteredChildren = filterBranchChildren(br.children);
        if (state.filter !== "all" && !filteredChildren.length) return "";
        const bMeta = toneMeta(br.tone);
        const isOpen = state.filter !== "all" || state.expandedBranches.has(br.id);

        const childrenHtml = filteredChildren
          .map((ch) => {
            const cMeta = toneMeta(ch.tone);
            const nodeOpen = state.expandedNodes.has(ch.id);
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
                        <div class="mm-detail-actions">${renderActionButtons(ch.actions)}</div>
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

    return `<div class="mm-branches-grid">${branchesHtml || `<div class="mm-empty">Không có tín hiệu nào khớp bộ lọc hiện tại.</div>`}</div>`;
  }

  // Auto-fit Radial Canvas to container width so iPad & narrow windows NEVER overlap!
  function autoFitRadial() {
    const stage = document.getElementById("mm-radial-stage");
    const world = document.getElementById("mm-radial-world");
    if (!stage || !world) return;

    const availW = Math.max(320, stage.clientWidth - 24);
    const naturalW = Math.max(world.offsetWidth || 1140, 1120);
    const naturalH = world.offsetHeight || 520;

    if (!state.userZoomed) {
      const fit = Math.min(1.0, Math.max(0.54, Math.floor((availW / naturalW) * 100) / 100));
      state.zoom = fit;
      state.panX = 0;
      state.panY = 0;
    }

    world.style.transform = `translate(${state.panX}px, ${state.panY}px) scale(${state.zoom})`;
    const scaledH = Math.ceil(naturalH * state.zoom) + 104;
    stage.style.minHeight = `${Math.max(420, scaledH)}px`;

    const pctEl = stage.querySelector(".mm-zoom-pct");
    if (pctEl) pctEl.textContent = `${Math.round(state.zoom * 100)}%`;
  }

  function redrawActiveSvg() {
    if (state.viewMode === "radial") {
      autoFitRadial();
      drawRadialSvg();
    } else if (state.viewMode === "map") {
      drawHorizontalSvg();
    }
  }

  function render(data, fusionOverride) {
    const mount = document.getElementById("mindmap-root-mount");
    if (!mount || !data) return;
    state.lastDashData = data;
    if (fusionOverride) state.fusionData = fusionOverride;
    ensureFusionData();

    const model = buildMindmapModel(data, state.fusionData);

    if (!state.initializedDefault) {
      state.initializedDefault = true;
      const firstBad = model.branches.find((b) => b.tone === "rose") || model.branches[0];
      state.selectedBranchId = firstBad ? firstBad.id : "us_fomc";
      state.expandedBranches.clear();
      state.expandedBranches.add(state.selectedBranchId);
      state.expandedBranches.add("geopolitics");
    }

    const r = model.root;

    const filterBtns = [
      { id: "all", label: `🌐 Tất cả (${r.counts.bad + r.counts.warn + r.counts.good})` },
      { id: "bad", label: `🔴 Xấu (${r.counts.bad})` },
      { id: "good", label: `🟢 Tốt (${r.counts.good})` },
    ]
      .map(
        (b) =>
          `<button type="button" class="mm-filter-btn ${state.filter === b.id ? "active" : ""}" data-mm-filter="${b.id}">${esc(b.label)}</button>`
      )
      .join("");

    const modeSwitch = `
      <div class="mm-mode-switch" role="group" aria-label="Chế độ xem Bản đồ Tư duy">
        <button type="button" class="mm-mode-btn ${state.viewMode === "radial" ? "active" : ""}" data-mm-mode="radial">✨ Tỏa tròn</button>
        <button type="button" class="mm-mode-btn ${state.viewMode === "map" ? "active" : ""}" data-mm-mode="map">🗺️ Cây ngang</button>
        <button type="button" class="mm-mode-btn ${state.viewMode === "list" ? "active" : ""}" data-mm-mode="list">📋 Danh sách</button>
      </div>`;

    const searchBox = state.viewMode === "radial"
      ? `<div class="mm-search-wrap">
           <span class="mm-search-ico" aria-hidden="true">🔍</span>
           <input type="search" id="mm-search-input" class="mm-search-input" value="${esc(state.searchQuery)}" placeholder="Tìm nhanh: dầu, FOMC, tỷ giá, SAB..." />
         </div>`
      : "";

    const checklistHtml = `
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
      </div>`;

    const bodyHtml =
      state.viewMode === "radial"
        ? renderRadialCanvas(model)
        : state.viewMode === "map"
        ? renderHorizontalMap(model)
        : renderVerticalList(model);

    // Preserve search input focus if user is actively typing
    const activeWasSearch = document.activeElement && document.activeElement.id === "mm-search-input";
    const selStart = activeWasSearch ? document.activeElement.selectionStart : null;

    mount.innerHTML = `
      <div class="mm-toolbar">
        <div class="mm-filter-group">${filterBtns}${searchBox}</div>
        <div class="mm-tool-actions">
          ${modeSwitch}
          <button type="button" class="mm-act-btn primary" data-mm-jump-tab="strategy">📊 Bàn Điều Khiển ↗</button>
        </div>
      </div>
      ${checklistHtml}
      ${bodyHtml}
    `;

    if (activeWasSearch) {
      const inp = document.getElementById("mm-search-input");
      if (inp) {
        inp.focus();
        if (selStart !== null) inp.setSelectionRange(selStart, selStart);
      }
    }

    requestAnimationFrame(redrawActiveSvg);
  }

  // Pan drag interaction on Radial Stage
  let dragState = null;
  document.addEventListener("mousedown", (e) => {
    const stage = e.target.closest("#mm-radial-stage");
    if (!stage) return;
    if (e.target.closest("button, input, .mm-drawer, .mm-zoom-dock")) return;
    dragState = { startX: e.clientX - state.panX, startY: e.clientY - state.panY };
    stage.classList.add("dragging");
  });

  window.addEventListener("mousemove", (e) => {
    if (!dragState) return;
    state.panX = Math.round(e.clientX - dragState.startX);
    state.panY = Math.round(e.clientY - dragState.startY);
    const world = document.getElementById("mm-radial-world");
    if (world) world.style.transform = `translate(${state.panX}px, ${state.panY}px) scale(${state.zoom})`;
  });

  window.addEventListener("mouseup", () => {
    if (!dragState) return;
    dragState = null;
    const stage = document.getElementById("mm-radial-stage");
    if (stage) stage.classList.remove("dragging");
  });

  // Quick search input handler
  document.addEventListener("input", (e) => {
    if (e.target && e.target.id === "mm-search-input") {
      state.searchQuery = e.target.value || "";
      if (state.lastDashData) render(state.lastDashData);
    }
  });

  document.addEventListener("click", (e) => {
    const modeBtn = e.target.closest("[data-mm-mode]");
    if (modeBtn) {
      state.viewMode = modeBtn.dataset.mmMode || "radial";
      if (state.lastDashData) render(state.lastDashData);
      return;
    }

    const fBtn = e.target.closest("[data-mm-filter]");
    if (fBtn) {
      state.filter = fBtn.dataset.mmFilter || "all";
      if (state.lastDashData) render(state.lastDashData);
      return;
    }

    const zBtn = e.target.closest("[data-mm-zoom]");
    if (zBtn) {
      const val = zBtn.dataset.mmZoom;
      if (val === "reset") {
        state.userZoomed = false;
        state.zoom = 1.0;
        state.panX = 0;
        state.panY = 0;
      } else {
        state.userZoomed = true;
        state.zoom = Math.max(0.5, Math.min(1.3, Math.round((state.zoom + Number(val)) * 10) / 10));
      }
      if (state.lastDashData) render(state.lastDashData);
      return;
    }

    const radBr = e.target.closest("[data-mm-radial-branch]");
    if (radBr) {
      const id = radBr.dataset.mmRadialBranch;
      if (state.radialExpanded.has(id)) state.radialExpanded.delete(id);
      else state.radialExpanded.add(id);
      if (state.lastDashData) render(state.lastDashData);
      return;
    }

    const drBtn = e.target.closest("[data-mm-open-drawer]");
    if (drBtn) {
      state.selectedNodeId = drBtn.dataset.mmOpenDrawer;
      state.drawerOpen = true;
      if (state.lastDashData) render(state.lastDashData);
      return;
    }

    if (e.target.closest("[data-mm-close-drawer]")) {
      state.drawerOpen = false;
      if (state.lastDashData) render(state.lastDashData);
      return;
    }

    const selBr = e.target.closest("[data-mm-select-branch]");
    if (selBr) {
      state.selectedBranchId = selBr.dataset.mmSelectBranch;
      state.selectedNodeId = null;
      if (state.lastDashData) render(state.lastDashData);
      return;
    }

    const selNd = e.target.closest("[data-mm-select-node]");
    if (selNd) {
      state.selectedNodeId = selNd.dataset.mmSelectNode;
      if (state.lastDashData) render(state.lastDashData);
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

  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (state.viewMode === "radial" && window.innerWidth < 720) {
        state.viewMode = "list";
        if (state.lastDashData) render(state.lastDashData);
        return;
      }
      redrawActiveSvg();
    }, 80);
  });

  window.MindmapModule = {
    render,
    redraw: redrawActiveSvg,
    setFusionData(fusion) {
      if (fusion && fusion.available) {
        state.fusionData = fusion;
        if (state.lastDashData) render(state.lastDashData, fusion);
      }
    },
  };
})();
