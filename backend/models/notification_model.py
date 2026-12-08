"""Couche modele Redis pour les notifications (Hash + Sorted Set + Set non-lues)."""

from typing import Any, Optional
from backend.database.redis_client import get_redis
from backend.models.keys import RedisKeys
from backend.utils.validators import now_utc_iso, now_utc_ts


def create_notification(
    user_id: str,
    notif_type: str,
    title: str,
    message: str,
    link: str = "",
) -> dict[str, Any]:
    """Persiste une notification dans Redis pour un utilisateur donne."""
    r = get_redis()
    notif_id = str(r.incr(RedisKeys.SEQ_NOTIFICATION))
    ts = now_utc_ts()
    created_at = now_utc_iso()

    payload = {
        "id": notif_id,
        "user_id": str(user_id),
        "type": notif_type,
        "title": title,
        "message": message,
        "link": link,
        "is_read": "0",
        "created_at": created_at,
    }

    pipe = r.pipeline(transaction=True)
    pipe.hset(RedisKeys.notification(notif_id), mapping=payload)
    pipe.zadd(RedisKeys.user_notifications(user_id), {notif_id: ts})
    pipe.sadd(RedisKeys.user_notifications_unread(user_id), notif_id)
    pipe.execute()

    return {**payload, "is_read": False}


def _format_notification(raw: dict[str, str]) -> dict[str, Any]:
    return {
        "id": raw.get("id", ""),
        "user_id": raw.get("user_id", ""),
        "type": raw.get("type", ""),
        "title": raw.get("title", ""),
        "message": raw.get("message", ""),
        "link": raw.get("link", ""),
        "is_read": raw.get("is_read") == "1",
        "created_at": raw.get("created_at", ""),
    }


def get_unread_count(user_id: str) -> int:
    """Retourne le nombre de notifications non lues en O(1) via SCARD."""
    return int(get_redis().scard(RedisKeys.user_notifications_unread(user_id)))


def list_notifications(
    user_id: str,
    page: int = 1,
    limit: int = 20,
    unread_only: bool = False,
) -> dict[str, Any]:
    """Recupere la liste paginee des notifications d'un utilisateur."""
    r = get_redis()
    start = (page - 1) * limit
    end = start + limit - 1

    if unread_only:
        unread_ids = list(r.smembers(RedisKeys.user_notifications_unread(user_id)))
        if not unread_ids:
            return {"items": [], "unread_count": 0, "total": 0}
        pipe = r.pipeline(transaction=False)
        for nid in unread_ids:
            pipe.hgetall(RedisKeys.notification(nid))
        rows = [_format_notification(row) for row in pipe.execute() if row]
        rows.sort(key=lambda item: item["created_at"], reverse=True)
        total = len(rows)
        return {
            "items": rows[start : end + 1],
            "unread_count": total,
            "total": total,
        }

    zkey = RedisKeys.user_notifications(user_id)
    total = int(r.zcard(zkey))
    notif_ids = r.zrevrange(zkey, start, end)
    if not notif_ids:
        return {"items": [], "unread_count": get_unread_count(user_id), "total": total}

    pipe = r.pipeline(transaction=False)
    for nid in notif_ids:
        pipe.hgetall(RedisKeys.notification(nid))
    items = [_format_notification(row) for row in pipe.execute() if row]
    return {
        "items": items,
        "unread_count": get_unread_count(user_id),
        "total": total,
    }


def mark_as_read(user_id: str, notif_id: str) -> Optional[dict[str, Any]]:
    """Marque une notification comme lue apres verification du proprietaire."""
    r = get_redis()
    key = RedisKeys.notification(notif_id)
    raw = r.hgetall(key)
    if not raw:
        return None
    if raw.get("user_id") != str(user_id):
        raise PermissionError("Acces refuse a cette notification.")

    pipe = r.pipeline(transaction=True)
    pipe.hset(key, "is_read", "1")
    pipe.srem(RedisKeys.user_notifications_unread(user_id), notif_id)
    pipe.execute()

    raw["is_read"] = "1"
    return _format_notification(raw)


def mark_all_as_read(user_id: str) -> int:
    """Marque toutes les notifications non lues d'un utilisateur comme lues."""
    r = get_redis()
    unread_key = RedisKeys.user_notifications_unread(user_id)
    unread_ids = list(r.smembers(unread_key))
    if not unread_ids:
        return 0

    pipe = r.pipeline(transaction=True)
    for nid in unread_ids:
        pipe.hset(RedisKeys.notification(nid), "is_read", "1")
    pipe.delete(unread_key)
    pipe.execute()
    return len(unread_ids)
