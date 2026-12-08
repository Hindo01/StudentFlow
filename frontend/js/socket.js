/* Client Socket.IO pour les notifications en temps reel */
import { showToast } from "./utils.js";

let socketInstance = null;

export function initRealtimeSocket({ onNotification, onUnreadChange } = {}) {
  if (typeof window.io !== "function") {
    return null;
  }
  if (socketInstance) {
    return socketInstance;
  }

  socketInstance = window.io({
    withCredentials: true,
    transports: ["websocket", "polling"],
  });

  socketInstance.on("notification:new", (payload) => {
    if (payload?.notification) {
      showToast(payload.notification.title, payload.notification.message);
      if (typeof onNotification === "function") {
        onNotification(payload.notification);
      }
    }
    if (typeof payload?.unread_count === "number" && typeof onUnreadChange === "function") {
      onUnreadChange(payload.unread_count);
    }
  });

  return socketInstance;
}
