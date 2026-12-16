/* ============================================================================
   VĨ MÔ PULSE — TAB GÓP Ý & BÌNH LUẬN CỘNG ĐỒNG (QUYỀN ADMIN: XÓA)
   ============================================================================ */
(() => {
  "use strict";

  const state = {
    inited: false,
    loading: false,
    items: [],
    categories: ["Góp ý tính năng", "Báo lỗi dữ liệu", "Thảo luận vĩ mô", "Khác"],
    msg: "",
    msgTone: "good",
  };

  function esc(v) {
    return String(v ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  async function loadFeedback() {
    state.loading = true;
    render();
    try {
      const resp = await fetch("/api/feedback", { cache: "no-store" });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      state.items = data.items || [];
      if (Array.isArray(data.categories) && data.categories.length) {
        state.categories = data.categories;
      }
    } catch (e) {
      state.msg = `⚠️ Không tải được góp ý: ${e.message}`;
      state.msgTone = "bad";
    } finally {
      state.loading = false;
      render();
    }
  }

  async function submitFeedback(author, category, content) {
    state.msg = "Đang gửi góp ý...";
    state.msgTone = "warn";
    render();
    try {
      const resp = await fetch("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ author, category, content }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      state.items = data.items || state.items;
      state.msg = "✅ Đã gửi góp ý / bình luận thành công! Cảm ơn bạn đã đóng góp.";
      state.msgTone = "good";
    } catch (e) {
      state.msg = `⚠️ ${e.message || "Lỗi gửi góp ý"}`;
      state.msgTone = "bad";
    }
    render();
  }

  async function deleteFeedback(id) {
    try {
      const resp = await fetch("/api/feedback/delete", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(window.VimoAdmin ? window.VimoAdmin.authHeaders() : {}) },
        body: JSON.stringify({ id }),
      });
      const data = await resp.json();
      if (resp.status === 401 && window.VimoAdmin) {
        window.VimoAdmin.openModal("🔒 Cần nhập Mã PIN Admin (hoainguyen) để xóa bình luận.");
        return;
      }
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      state.items = data.items || [];
      state.msg = "✅ Đã xóa bình luận.";
      state.msgTone = "good";
    } catch (e) {
      state.msg = `⚠️ ${e.message || "Lỗi xóa bình luận"}`;
      state.msgTone = "bad";
    }
    render();
  }

  function render() {
    const root = document.getElementById("feedback-root-mount");
    if (!root) return;

    const isAdmin = Boolean(window.VimoAdmin && window.VimoAdmin.isUnlocked && window.VimoAdmin.isUnlocked());
    const msgCol = state.msgTone === "good" ? "#34d399" : state.msgTone === "bad" ? "#fb7185" : "#fbbf24";

    root.innerHTML = `
      <div class="panel" style="padding:18px 20px;margin-bottom:16px">
        <span class="eyebrow" style="color:#38bdf8">CỘNG ĐỒNG NHÀ ĐẦU TƯ · GÓP Ý NÂNG CẤP WEBSITE</span>
        <h2 class="panel-title" style="margin-top:4px;font-size:19px">💬 Góp Ý &amp; Bình Luận</h2>
        <p class="panel-sub">Chia sẻ ý tưởng nâng cấp tính năng, báo lỗi số liệu hoặc thảo luận góc nhìn vĩ mô. Admin (hoainguyen) có quyền duyệt &amp; xóa bình luận.</p>

        <form id="fb-submit-form" style="display:grid;gap:10px;margin-top:12px">
          <div style="display:grid;grid-template-columns:1fr 220px;gap:8px">
            <input id="fb-author" type="text" maxlength="50" placeholder="Tên hoặc biệt danh của bạn (để trống = Ẩn danh)"
              style="padding:9px 12px;border-radius:9px;border:1px solid var(--border);background:var(--bg-elevated,rgba(15,23,42,.5));color:var(--text-1);font-size:13px" />
            <select id="fb-category" style="padding:9px 10px;border-radius:9px;border:1px solid var(--border);background:var(--bg-elevated,rgba(15,23,42,.5));color:var(--text-1);font-size:13px">
              ${state.categories.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("")}
            </select>
          </div>
          <textarea id="fb-content" rows="3" maxlength="800" required placeholder="Nhập góp ý, câu hỏi hoặc bình luận của bạn..."
            style="padding:10px 12px;border-radius:9px;border:1px solid var(--border);background:var(--bg-elevated,rgba(15,23,42,.5));color:var(--text-1);font-size:13px;resize:vertical"></textarea>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
            <span style="font-size:12px;color:${msgCol};font-weight:600">${esc(state.msg)}</span>
            <button type="submit" class="btn-primary" style="padding:9px 18px;border-radius:9px;font-weight:800;cursor:pointer">📨 Gửi Góp Ý</button>
          </div>
        </form>
      </div>

      <div class="panel" style="padding:18px 20px">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:12px;flex-wrap:wrap">
          <h3 class="panel-title" style="margin:0;font-size:15.5px">📋 Danh sách Bình luận (${state.items.length})</h3>
          <button type="button" id="btn-fb-refresh" class="btn-ghost-sm" style="padding:5px 12px;font-size:12px">🔄 Tải lại</button>
        </div>
        ${state.loading && !state.items.length
          ? `<div class="vimo-loading-box">Đang tải danh sách góp ý...</div>`
          : state.items.length
          ? `<div style="display:flex;flex-direction:column;gap:10px">
              ${state.items.map((it) => `
                <div style="padding:12px 14px;border-radius:10px;border:1px solid var(--border);background:rgba(15,23,42,.22)">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:5px">
                    <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                      <strong style="color:var(--text-1);font-size:13px">👤 ${esc(it.author)}</strong>
                      <span style="padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;background:rgba(56,189,248,.14);color:#38bdf8">${esc(it.category)}</span>
                    </div>
                    <div style="display:flex;align-items:center;gap:10px">
                      <span class="mono" style="font-size:11px;color:var(--text-3)">${esc(it.created_at_vn)}</span>
                      <button type="button" data-fb-del="${esc(it.id)}" title="${isAdmin ? "Xóa bình luận" : "Cần quyền Admin để xóa"}"
                        style="background:rgba(244,63,94,.12);border:1px solid rgba(244,63,94,.3);color:#fb7185;padding:2px 8px;border-radius:6px;font-size:11px;font-weight:700;cursor:pointer">
                        🗑️ Xóa
                      </button>
                    </div>
                  </div>
                  <div style="font-size:13px;line-height:1.55;color:var(--text-2);white-space:pre-wrap">${esc(it.content)}</div>
                </div>
              `).join("")}
            </div>`
          : `<div style="padding:20px;text-align:center;color:var(--text-3);font-size:13px">Chưa có bình luận nào. Hãy là người đầu tiên gửi góp ý!</div>`}
      </div>
    `;

    const form = document.getElementById("fb-submit-form");
    if (form) {
      form.onsubmit = async (e) => {
        e.preventDefault();
        const author = document.getElementById("fb-author")?.value || "";
        const category = document.getElementById("fb-category")?.value || "Góp ý tính năng";
        const content = document.getElementById("fb-content")?.value || "";
        await submitFeedback(author, category, content);
      };
    }
    document.getElementById("btn-fb-refresh")?.addEventListener("click", loadFeedback);
    root.querySelectorAll("[data-fb-del]").forEach((btn) => {
      btn.addEventListener("click", () => deleteFeedback(btn.getAttribute("data-fb-del")));
    });
  }

  function init() {
    if (!state.inited) {
      state.inited = true;
      render();
      loadFeedback();
    }
  }

  window.FeedbackModule = { init, render, loadFeedback };
})();
