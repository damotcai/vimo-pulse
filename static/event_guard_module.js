/* ==========================================================================
   VĨ MÔ PULSE v15 — Modular FOMC & Rate-Hike Event Shock Guard UI
   Tách module độc lập (không làm phình app.js) — hiển thị Đồng hồ Đếm ngược FOMC,
   Phạt Phi tuyến Sốc Lãi suất & Ma trận 3 Kịch bản Hành động ngay trên Tab 1.
   ========================================================================== */

(() => {
  "use strict";

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function toneColor(tone) {
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    if (tone === "rose") return isLight ? "#be123c" : "#fb7185";
    if (tone === "amber") return isLight ? "#b45309" : "#fbbf24";
    if (tone === "emerald") return isLight ? "#047857" : "#34d399";
    return isLight ? "#0369a1" : "#38bdf8";
  }

  function renderEventGuard(eg) {
    const host = document.getElementById("fomc-event-guard-banner");
    if (!host) return;
    if (!eg || !eg.event) {
      host.classList.add("hidden");
      host.innerHTML = "";
      return;
    }

    host.classList.remove("hidden");
    const ev = eg.event || {};
    const col = toneColor(eg.tone);
    const days = ev.days_until != null ? ev.days_until : "—";
    const capTxt = eg.equity_cap_pct != null ? `Siết trần CP ≤ ${eg.equity_cap_pct}%` : "Không siết trần thêm";
    const penTxt = eg.score_penalty > 0 ? `-${Number(eg.score_penalty).toFixed(1)}đ Vĩ mô` : "0đ phạt";

    host.innerHTML = `
      <div class="fomc-guard-card tone-${esc(eg.tone || "amber")}">
        <div class="fomc-guard-head">
          <div>
            <div class="cio-diag-eyebrow">LÁ CHẮN ĐẾM NGƯỢC FOMC &amp; SỐC LÃI SUẤT (EVENT RISK GUARD)</div>
            <h3 class="fomc-guard-title" style="color:${col}">${esc(eg.label || "")}</h3>
            <div class="fomc-guard-sub">
              Sự kiện: <strong>${esc(ev.title || "FOMC")}</strong> (${esc(ev.date_vn || "—")} · ${esc(ev.time_vn || "02:00")} GMT+7)
            </div>
          </div>
          <div class="fomc-guard-badges mono">
            <span class="fomc-pill" style="border-color:${col};color:${col}">T-${esc(days)} ngày</span>
            <span class="fomc-pill">Hike ${Number(eg.prob_hike || 0).toFixed(0)}% · Hold ${Number(eg.prob_hold || 0).toFixed(0)}%</span>
            <span class="fomc-pill" style="color:${eg.score_penalty > 0 ? col : "var(--text)"}">${esc(penTxt)}</span>
            <span class="fomc-pill">${esc(capTxt)}</span>
          </div>
        </div>

        <div class="cio-diag-tags" style="margin-top:6px">
          ${(eg.reasons || []).map((r) => `<span class="cio-diag-tag">${esc(r)}</span>`).join("")}
        </div>

        <div class="fomc-priced-note">${esc(eg.priced_in_note || "")}</div>

        <div class="fomc-scenarios-grid">
          ${(eg.scenarios || [])
            .map((sc) => {
              const scCol = toneColor(sc.tone);
              return `
                <div class="fomc-sc-box tone-${esc(sc.tone)}">
                  <div class="fomc-sc-head" style="color:${scCol}">${esc(sc.title)}</div>
                  <div class="fomc-sc-eq mono">Tỷ trọng CP: <strong>${esc(sc.eq_target)}</strong></div>
                  <div class="fomc-sc-act">${esc(sc.action)}</div>
                </div>`;
            })
            .join("")}
        </div>
      </div>`;
  }

  window.EventGuardModule = {
    render(data) {
      const eg = data?.strategy?.event_guard || null;
      renderEventGuard(eg);
    },
  };
})();
