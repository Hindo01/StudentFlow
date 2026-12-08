/* Initialisation commune du layout (sidebar, utilisateur courant, deconnexion, badge notifs) */
import { api, clearCsrfToken, setCsrfToken } from "./api.js";
import { initRealtimeSocket } from "./socket.js";
import { escapeHtml } from "./utils.js";

export function updateUnreadBadge(count) {
  const badge = document.getElementById("sidebar-notif-badge");
  if (!badge) return;
  if (count > 0) {
    badge.textContent = count > 99 ? "99+" : String(count);
    badge.classList.remove("hidden");
  } else {
    badge.classList.add("hidden");
  }
}

export async function initAppLayout(activePage, options = {}) {
  const sidebar = document.getElementById("sidebar");
  const menuToggle = document.getElementById("menu-toggle");

  if (menuToggle && sidebar) {
    menuToggle.addEventListener("click", () => {
      sidebar.classList.toggle("open");
    });
  }

  // Surligner le lien actif dans la navigation
  document.querySelectorAll(".nav-link[data-page]").forEach((link) => {
    if (link.dataset.page === activePage) {
      link.classList.add("active");
    }
  });

  // Charger l'utilisateur connecte et le CSRF token
  const meRes = await api.get("/api/auth/me");
  const user = meRes.data.user;
  setCsrfToken(meRes.data.csrf_token);

  const userNameEl = document.getElementById("sidebar-user-name");
  const userHandleEl = document.getElementById("sidebar-user-handle");
  const avatarEl = document.getElementById("sidebar-user-avatar");

  if (userNameEl) userNameEl.textContent = user.full_name || user.username;
  if (userHandleEl) userHandleEl.textContent = `@${user.username}`;
  if (avatarEl) {
    const initials = (user.full_name || user.username || "E")
      .split(" ")
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0].toUpperCase())
      .join("");
    avatarEl.textContent = initials || "E";
  }

  // Deconnexion
  const logoutBtn = document.getElementById("logout-btn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", async () => {
      try {
        await api.post("/api/auth/logout");
      } finally {
        clearCsrfToken();
        window.location.href = "/login";
      }
    });
  }

  // Charger le nombre de notifications non lues (si l'endpoint est actif)
  try {
    const notifRes = await api.get("/api/notifications?limit=1");
    updateUnreadBadge(notifRes.data?.unread_count || 0);
  } catch {
    // Module notifications optionnel pendant tests unitaires partiels
  }

  // Connexion WebSocket temps reel
  initRealtimeSocket({
    onUnreadChange: updateUnreadBadge,
    onNotification: options.onRealtimeNotification,
  });

  return user;
}

export function renderMemberChips(members) {
  if (!members || members.length === 0) {
    return '<span class="badge badge-muted">Sans responsable</span>';
  }
  return members
    .map((m) => `<span class="badge badge-primary">${escapeHtml(m.full_name || m.username)}</span>`)
    .join(" ");
}
