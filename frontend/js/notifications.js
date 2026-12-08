/* Centre de notifications persistantes et temps reel (Module 10) */
import { api } from "./api.js";
import { initAppLayout, updateUnreadBadge } from "./layout.js";
import { escapeHtml, formatDateTime, hideAlert, showAlert } from "./utils.js";

const feedbackBox = document.getElementById("notifications-feedback");
const listEl = document.getElementById("notifications-list");
const toggleUnreadBtn = document.getElementById("toggle-unread-btn");
const markAllBtn = document.getElementById("mark-all-read-btn");

let unreadOnly = false;

async function loadNotifications() {
  const res = await api.get(`/api/notifications?limit=50&unread_only=${unreadOnly}`);
  const { items, unread_count } = res.data;
  updateUnreadBadge(unread_count);

  if (!items.length) {
    listEl.innerHTML = '<div class="empty-state">Aucune notification a afficher.</div>';
    return;
  }

  listEl.innerHTML = items
    .map(
      (n) => `
      <div class="list-item" style="${n.is_read ? "" : "border-left: 4px solid var(--primary);"}">
        <div class="list-item-main">
          <strong>${escapeHtml(n.title)}</strong>
          <div>${escapeHtml(n.message)}</div>
          <small>${formatDateTime(n.created_at)}</small>
        </div>
        <div style="display:flex; gap:8px; align-items:center;">
          ${n.link ? `<a class="btn btn-secondary btn-sm" href="${escapeHtml(n.link)}">Ouvrir</a>` : ""}
          ${
            n.is_read
              ? '<span class="badge badge-muted">Lue</span>'
              : `<button class="btn btn-primary btn-sm" data-read-id="${escapeHtml(n.id)}" type="button">Marquer lue</button>`
          }
        </div>
      </div>`
    )
    .join("");
}

toggleUnreadBtn.addEventListener("click", () => {
  unreadOnly = !unreadOnly;
  toggleUnreadBtn.textContent = unreadOnly ? "Toutes les notifications" : "Non lues uniquement";
  loadNotifications().catch((err) => showAlert(feedbackBox, err.message, "error"));
});

markAllBtn.addEventListener("click", async () => {
  hideAlert(feedbackBox);
  try {
    const res = await api.patch("/api/notifications/read-all");
    showAlert(feedbackBox, res.message, "success");
    await loadNotifications();
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

listEl.addEventListener("click", async (event) => {
  const btn = event.target.closest("button[data-read-id]");
  if (!btn) return;
  try {
    await api.patch(`/api/notifications/${btn.dataset.readId}/read`);
    await loadNotifications();
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

async function init() {
  await initAppLayout("notifications", {
    onRealtimeNotification: () => {
      loadNotifications().catch(() => {});
    },
  });
  await loadNotifications();
}

init().catch((err) => showAlert(feedbackBox, err.message, "error"));
