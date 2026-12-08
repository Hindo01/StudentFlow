"""Couche modele Redis pour les commentaires sur les taches."""

from typing import Any, Optional
from backend.database.redis_client import get_redis
from backend.models.keys import RedisKeys
from backend.utils.validators import now_utc_iso, now_utc_ts


def create_comment(task_id: str, project_id: str, author_id: str, content: str) -> dict[str, Any]:
    """Enregistre un commentaire dans un Hash et l'indexe dans le Sorted Set de la tache."""
    r = get_redis()
    comment_id = str(r.incr(RedisKeys.SEQ_COMMENT))
    ts = now_utc_ts()
    created_at = now_utc_iso()

    payload = {
        "id": comment_id,
        "task_id": str(task_id),
        "project_id": str(project_id),
        "author_id": str(author_id),
        "content": content,
        "created_at": created_at,
        "updated_at": created_at,
    }

    pipe = r.pipeline(transaction=True)
    pipe.hset(RedisKeys.comment(comment_id), mapping=payload)
    pipe.zadd(RedisKeys.task_comments(task_id), {comment_id: ts})
    pipe.execute()

    return payload


def get_comment_by_id(comment_id: str) -> Optional[dict[str, str]]:
    """Recupere un commentaire par son identifiant."""
    raw = get_redis().hgetall(RedisKeys.comment(str(comment_id)))
    return raw if raw else None


def list_task_comments(task_id: str) -> list[dict[str, str]]:
    """Liste les commentaires d'une tache dans l'ordre chronologique."""
    r = get_redis()
    comment_ids = r.zrange(RedisKeys.task_comments(str(task_id)), 0, -1)
    if not comment_ids:
        return []
    pipe = r.pipeline(transaction=False)
    for cid in comment_ids:
        pipe.hgetall(RedisKeys.comment(cid))
    return [row for row in pipe.execute() if row]


def update_comment(comment_id: str, content: str) -> Optional[dict[str, str]]:
    """Met a jour le contenu d'un commentaire."""
    r = get_redis()
    key = RedisKeys.comment(str(comment_id))
    if not r.exists(key):
        return None
    r.hset(key, mapping={"content": content, "updated_at": now_utc_iso()})
    return get_comment_by_id(comment_id)


def delete_comment(comment_id: str, task_id: str) -> None:
    """Supprime un commentaire et sa reference dans le Sorted Set de la tache."""
    r = get_redis()
    pipe = r.pipeline(transaction=True)
    pipe.delete(RedisKeys.comment(str(comment_id)))
    pipe.zrem(RedisKeys.task_comments(str(task_id)), str(comment_id))
    pipe.execute()
