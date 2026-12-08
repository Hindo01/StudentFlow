"""Service de notifications : persistance Redis + diffusion temps reel Socket.IO."""

from typing import Any, Iterable, Optional
from backend.models import notification_model
from backend.realtime.socket_events import emit_to_user


def notify_user(
    user_id: str,
    notif_type: str,
    title: str,
    message: str,
    link: str = "",
) -> dict[str, Any]:
    """Cree la notification dans Redis puis l'emet en temps reel via WebSocket."""
    notif = notification_model.create_notification(
        user_id=str(user_id),
        notif_type=notif_type,
        title=title,
        message=message,
        link=link,
    )
    unread_count = notification_model.get_unread_count(str(user_id))
    emit_to_user(
        str(user_id),
        "notification:new",
        {"notification": notif, "unread_count": unread_count},
    )
    return notif


def notify_users(
    user_ids: Iterable[str],
    notif_type: str,
    title: str,
    message: str,
    link: str = "",
    exclude_user_id: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Notifie plusieurs utilisateurs (en excluant eventuellement l'auteur de l'action)."""
    created = []
    seen = set()
    for uid in user_ids:
        uid_str = str(uid)
        if uid_str in seen:
            continue
        if exclude_user_id is not None and uid_str == str(exclude_user_id):
            continue
        seen.add(uid_str)
        created.append(notify_user(uid_str, notif_type, title, message, link))
    return created


def list_user_notifications(
    user_id: str, page: int = 1, limit: int = 20, unread_only: bool = False
) -> dict[str, Any]:
    return notification_model.list_notifications(user_id, page=page, limit=limit, unread_only=unread_only)


def mark_read(user_id: str, notif_id: str) -> dict[str, Any]:
    notif = notification_model.mark_as_read(user_id, notif_id)
    if not notif:
        raise ValueError("Notification introuvable.")
    return notif


def mark_all_read(user_id: str) -> int:
    return notification_model.mark_all_as_read(user_id)
