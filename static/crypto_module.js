/* ============================================================================
   VĨ MÔ PULSE — TAB RIÊNG: TIỀN ẢO & SÀN CRYPTO (24/7)
   - 4 Chỉ báo Tâm lý & Dòng tiền: Fear & Greed (0–100) · Total MCap · BTC.D · USDT/VND
   - 4 Trụ cột: BTC · ETH · SOL · XRP
   - 7 Coin Sàn Giao dịch: BNB · OKB · BGB · CRO · KCS · GT · MX
   - Tự động gắn BTC & ETH lên thanh Ticker chạy ngang trên cùng
   ============================================================================ */
(() => {
  "use strict";

  const state = {
    inited: false,
    loading: false,
    data: null,
    prevPrices: {},
    tickDir: {},
    liveTimer: null,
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

  function fmtUsd(v) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    if (n >= 1000) return "$" + n.toLocaleString("en-US", { maximumFractionDigits: 0 });
    if (n >= 10) return "$" + n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return "$" + n.toLocaleString("en-US", { minimumFractionDigits: 3, maximumFractionDigits: 4 });
  }

  function fmtVnd(v) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    return Math.round(Number(v)).toLocaleString("vi-VN") + "₫";
  }

  function fmtPct(v) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    return `${n >= 0 ? "+" : ""}${n.toFixed(2)}%`;
  }

  function pctColor(v) {
    if (v == null) return "var(--text-muted)";
    return Number(v) >= 0 ? "#34d399" : "#fb7185";
  }

  function injectCryptoIntoTicker(data) {
    const strip = document.getElementById("ticker-strip");
    if (!strip || !data || !Array.isArray(data.majors)) return;
    // Remove previous injected BTC/ETH pills to avoid duplicates
    strip.querySelectorAll(".tk-crypto-live").forEach((el) => el.remove());

    const btc = data.majors.find((c) => c.symbol === "BTC");
    const eth = data.majors.find((c) => c.symbol === "ETH");
    [btc, eth].filter((c) => c && c.price_usd != null).forEach((c) => {
      const chg = c.chg_24h_pct;
      const cls = chg != null && chg < 0 ? "down" : "up";
      const node = document.createElement("div");
      node.className = "ticker-item tk-crypto-live";
      node.style.cursor = "pointer";
      node.title = `Bấm mở tab Tiền ảo & Sàn Crypto (${c.name})`;
      node.innerHTML = `
        <span class="ticker-name">${esc(c.symbol)}</span>
        <span class="ticker-val mono">${esc(fmtUsd(c.price_usd))}</span>
        <span class="ticker-chg mono ${cls}">${esc(fmtPct(chg))}</span>`;
      node.addEventListener("click", () => {
        document.querySelector('#workspace-tabs .ws-tab[data-tab="crypto"]')?.click();
      });
      strip.appendChild(node);
    });
  }

  async function loadOverview(force = false, silent = false) {
    if (!silent) {
      state.loading = true;
      render();
    }
    try {
      const resp = await fetch(`/api/crypto/overview?force=${force ? 1 : 0}`, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const d = await resp.json();
      const nextTickDir = {};
      const allCoins = [...(d.majors || []), ...(d.exchanges || [])];
      allCoins.forEach((c) => {
        const prev = state.prevPrices[c.symbol];
        if (prev != null && c.price_usd != null && c.price_usd !== prev) {
          nextTickDir[c.symbol] = c.price_usd > prev ? "up" : "down";
        }
        if (c.price_usd != null) state.prevPrices[c.symbol] = c.price_usd;
      });
      state.tickDir = nextTickDir;
      state.data = d;
      state.error = "";
      injectCryptoIntoTicker(d);
    } catch (e) {
      if (!silent) state.error = `Không tải được dữ liệu Crypto: ${e.message}`;
    } finally {
      state.loading = false;
      render();
    }
  }

  function startLivePolling() {
    if (state.liveTimer) return;
    state.liveTimer = setInterval(() => {
      if (document.hidden) return;
      const pane = document.getElementById("pane-crypto");
      const isCryptoVisible = Boolean(pane && pane.classList.contains("active"));
      if (isCryptoVisible) {
        loadOverview(false, true);
      }
    }, 10000);
  }

  function render() {
    const mount = document.getElementById("crypto-market-mount");
    if (!mount) return;

    const d = state.data;
    if (!d && state.loading) {
      mount.innerHTML = `<section class="section"><div class="vimo-loading-box"><span class="vimo-spinner"></span><span>Đang tải giá BTC, ETH, 7 Coin Sàn &amp; chỉ số Fear &amp; Greed 24/7...</span></div></section>`;
      return;
    }

    const glb = (d && d.global) || {};
    const fng = (d && d.fear_greed) || {};
    const usdt = (d && d.usdt_vnd) || {};
    const majors = (d && d.majors) || [];
    const exchanges = (d && d.exchanges) || [];

    const fngVal = fng.value != null ? fng.value : "—";
    const fngCol = fng.tone === "good" ? "#34d399" : fng.tone === "bad" ? "#fb7185" : fng.tone === "warn" ? "#fbbf24" : "#38bdf8";

    const majorsHtml = majors
      .map(
        (c) => `
        <div style="padding:14px 16px;border-radius:12px;border:1px solid var(--border);background:var(--bg-card)">
          <div style="display:flex;justify-content:space-between;align-items:center">
            <div>
              <strong class="mono" style="font-size:15px">${esc(c.symbol)}</strong>
              <span style="font-size:12px;color:var(--text-muted);margin-left:6px">${esc(c.name)}</span>
            </div>
            <span class="mono" style="font-size:12px;font-weight:700;padding:2px 8px;border-radius:999px;background:${(c.chg_24h_pct ?? 0) >= 0 ? "rgba(16,185,129,0.16)" : "rgba(244,63,94,0.16)"};color:${pctColor(c.chg_24h_pct)}">${esc(fmtPct(c.chg_24h_pct))}</span>
          </div>
          <div class="mono" style="font-size:22px;font-weight:800;margin-top:8px;color:${state.tickDir[c.symbol] === "up" ? "#34d399" : state.tickDir[c.symbol] === "down" ? "#fb7185" : "var(--text)"};transition:color 0.35s ease">${esc(fmtUsd(c.price_usd))}</div>
          <div class="mono" style="font-size:12px;color:var(--text-muted);margin-top:2px">≈ ${esc(fmtVnd(c.price_vnd))}</div>
          <div style="display:flex;justify-content:space-between;font-size:11.5px;color:var(--text-muted);margin-top:10px;padding-top:8px;border-top:1px solid var(--border)">
            <span>7 ngày: <strong class="mono" style="color:${pctColor(c.chg_7d_pct)}">${esc(fmtPct(c.chg_7d_pct))}</strong></span>
            <span>MCap: <strong class="mono">${c.market_cap_b != null ? `$${c.market_cap_b}B` : "—"}</strong></span>
            <span>KL 24h: <strong class="mono">${c.volume_24h_m != null ? `$${Math.round(c.volume_24h_m).toLocaleString("en-US")}M` : "—"}</strong></span>
          </div>
        </div>`
      )
      .join("");

    const exRows = exchanges
      .map(
        (c) => `
        <tr>
          <td><strong class="mono" style="color:var(--accent)">${esc(c.symbol)}</strong> <span style="font-size:12px;color:var(--text-muted)">${esc(c.name)}</span></td>
          <td><strong>${esc(c.exchange)}</strong></td>
          <td class="mono" style="font-weight:700">${esc(fmtUsd(c.price_usd))}</td>
          <td class="mono" style="color:var(--text-muted)">${esc(fmtVnd(c.price_vnd))}</td>
          <td class="mono" style="font-weight:700;color:${pctColor(c.chg_24h_pct)}">${esc(fmtPct(c.chg_24h_pct))}</td>
          <td class="mono" style="font-weight:700;color:${pctColor(c.chg_7d_pct)}">${esc(fmtPct(c.chg_7d_pct))}</td>
          <td class="mono">${c.market_cap_b != null ? `$${c.market_cap_b}B` : "—"}</td>
          <td class="mono">${c.volume_24h_m != null ? `$${Math.round(c.volume_24h_m).toLocaleString("en-US")}M` : "—"}</td>
        </tr>`
      )
      .join("");

    mount.innerHTML = `
      <section class="section" id="sec-crypto-overview">
        <div class="section-head">
          <div>
            <span class="eyebrow">PHONG VŨ BIỂU THANH KHOẢN TOÀN CẦU 24/7 · COIN SÀN GIAO DỊCH</span>
            <h2 class="section-title">₿ Tiền ảo &amp; Các Đồng tiền Sàn Crypto</h2>
            <p class="section-desc">Theo dõi BTC · ETH · SOL · XRP, 7 đồng tiền sàn lớn nhất thế giới, tỷ giá USDT/VND P2P và chỉ số tâm lý Fear &amp; Greed 24/7</p>
          </div>
          <div style="display:flex;gap:8px;align-items:center">
            <span class="source-tag" style="border-color:rgba(16,185,129,0.45);color:#34d399"><span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:#34d399;margin-right:5px"></span>LIVE 10s · ${esc((d && d.updated_at_vn) || "Đang đồng bộ...")}</span>
            <button type="button" class="btn-icon" id="btn-crypto-refresh">↻ Cập nhật giá</button>
          </div>
        </div>

        ${state.error ? `<div style="color:#fb7185;font-size:12.5px;margin-bottom:10px">⚠️ ${esc(state.error)}</div>` : ""}

        <!-- 4 Macro-Crypto Sentiment & Liquidity KPIs -->
        <div class="vrs-kpi-strip" style="margin-bottom:14px">
          <div class="vrs-kpi">
            <span>🌡️ Crypto Fear &amp; Greed (0–100)</span>
            <strong class="mono" style="color:${fngCol};font-size:18px">${esc(fngVal)}/100</strong>
            <div style="font-size:11.5px;color:${fngCol};margin-top:2px">${esc(fng.label_vi || "Đang cập nhật")}</div>
          </div>
          <div class="vrs-kpi">
            <span>🌍 Tổng Vốn hóa Crypto</span>
            <strong class="mono" style="font-size:18px">${glb.total_mcap_t != null ? `$${glb.total_mcap_t}T` : "—"}</strong>
            <div style="font-size:11.5px;color:${pctColor(glb.mcap_chg_24h_pct)};margin-top:2px">24h: ${esc(fmtPct(glb.mcap_chg_24h_pct))} · KL: ${glb.total_vol_24h_b != null ? `$${glb.total_vol_24h_b}B` : "—"}</div>
          </div>
          <div class="vrs-kpi">
            <span>👑 Thị phần BTC.D &amp; ETH.D</span>
            <strong class="mono" style="font-size:18px">${glb.btc_dominance_pct != null ? `${glb.btc_dominance_pct}%` : "—"}</strong>
            <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px">ETH Dominance: <strong class="mono">${glb.eth_dominance_pct != null ? `${glb.eth_dominance_pct}%` : "—"}</strong></div>
          </div>
          <div class="vrs-kpi">
            <span>💵 Tỷ giá USDT/VND (P2P)</span>
            <strong class="mono" style="font-size:18px;color:#fbbf24">${esc(fmtVnd(usdt.price_vnd))}</strong>
            <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px">${usdt.spread_vnd != null ? `Chênh VCB: ${usdt.spread_vnd >= 0 ? "+" : ""}${usdt.spread_vnd.toLocaleString("vi-VN")}₫ (${fmtPct(usdt.spread_pct)})` : "Đối chiếu tỷ giá ngân hàng"}</div>
          </div>
        </div>

        <!-- 4 Major Coins Grid -->
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px;margin-bottom:14px">
          ${majorsHtml}
        </div>

        <!-- 7 Exchange Tokens Table -->
        <div class="panel">
          <div class="panel-head compact">
            <div>
              <h3 class="panel-title">🏛️ Bảng 7 Đồng tiền của các Sàn Giao dịch Crypto lớn nhất (Exchange Tokens)</h3>
              <p class="panel-sub">Đo trực tiếp sức khỏe dòng tiền, khối lượng giao dịch và niềm tin vào các sàn tập trung hàng đầu (Binance · OKX · Bitget · Crypto.com · KuCoin · Gate · MEXC)</p>
            </div>
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Đồng tiền</th>
                  <th>Sàn giao dịch</th>
                  <th>Giá (USD)</th>
                  <th>Quy đổi (VNĐ)</th>
                  <th>24 Giờ</th>
                  <th>7 Ngày</th>
                  <th>Vốn hóa</th>
                  <th>KL 24h</th>
                </tr>
              </thead>
              <tbody>${exRows || `<tr><td colspan="8" style="text-align:center;color:var(--text-muted);padding:14px">Đang tải dữ liệu coin sàn...</td></tr>`}</tbody>
            </table>
          </div>
          <details style="margin-top:10px;font-size:12px;color:var(--text-muted)">
            <summary style="cursor:pointer;color:var(--accent);font-weight:600">📖 Vì sao CIO theo dõi BTC, Fear &amp; Greed và Coin Sàn khi đánh chứng khoán?</summary>
            <div style="margin-top:6px;line-height:1.55">
              • <strong>Chỉ báo sớm cuối tuần:</strong> Crypto giao dịch 24/7 — nếu BTC giảm sốc &gt;5% dịp T7/CN, xác suất cao Nasdaq và VN-Index sáng thứ Hai mở cửa chịu áp lực bán.<br/>
              • <strong>Coin Sàn (BNB, OKB, BGB...):</strong> Hoạt động giống "cổ phiếu công ty chứng khoán" (SSI, VND, HCM) — khi thanh khoản toàn cầu bùng nổ, nhóm Coin Sàn thường dẫn sóng tăng trước.<br/>
              • <strong>USDT/VND P2P:</strong> Khi chênh lệch USDT/VND cao hơn USD Vietcombank trên +2%, đó là dấu hiệu dòng tiền nóng đang rút khỏi VND và gây áp lực lên tỷ giá.
            </div>
          </details>
        </div>
      </section>`;

    mount.querySelector("#btn-crypto-refresh")?.addEventListener("click", () => loadOverview(true));
  }

  // Silently fetch once on boot & refresh ticker every 30s!
  function bootTicker() {
    loadOverview(false, true);
    setInterval(() => {
      if (document.hidden) return;
      const pane = document.getElementById("pane-crypto");
      if (!pane || !pane.classList.contains("active")) {
        loadOverview(false, true);
      }
    }, 30000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => setTimeout(bootTicker, 900));
  } else {
    setTimeout(bootTicker, 900);
  }

  window.CryptoModule = {
    init() {
      startLivePolling();
      if (!state.inited) {
        state.inited = true;
        render();
        loadOverview(!state.data, Boolean(state.data));
      } else {
        render();
      }
    },
    refresh: () => loadOverview(true),
    reinjectTicker: () => state.data && injectCryptoIntoTicker(state.data),
  };
})();
