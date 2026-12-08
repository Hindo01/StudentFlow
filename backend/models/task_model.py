"""Couche modele Redis pour les taches (Hash + Sets + Sorted Sets d'echeances)."""

from typing import Any, Optional
from backend.database.redis_client import get_redis
from backend.models.keys import RedisKeys
from backend.utils.validators import now_utc_iso


def create_task(
    project_id: Optional[str],
    title: str,
    description: str,
    priority: str,
    status: str,
    task_type: str,
    due_date: str,
    due_ts: float,
    created_by: str,
    assignee_ids: list[str],
) -> dict[str, Any]:
    """Cree une tache dans Redis et met a jour tous les index projet et utilisateur."""
    r = get_redis()
    task_id = str(r.incr(RedisKeys.SEQ_TASK))
    now = now_utc_iso()

    task_data = {
        "id": task_id,
        "project_id": str(project_id or ""),
        "title": title,
        "description": description,
        "priority": priority,
        "status": status,
        "task_type": task_type,
        "created_by": str(created_by),
        "created_at": now,
        "due_date": due_date,
        "due_ts": str(due_ts),
        "completed_by": str(created_by) if status == "terminee" else "",
        "completed_at": now if status == "terminee" else "",
        "updated_at": now,
    }

    pipe = r.pipeline(transaction=True)
    pipe.hset(RedisKeys.task(task_id), mapping=task_data)
    if project_id:
        pipe.sadd(RedisKeys.project_tasks(project_id), task_id)
        pipe.zadd(RedisKeys.project_deadlines(project_id), {task_id: due_ts})

    for uid in assignee_ids:
        uid_str = str(uid)
        pipe.sadd(RedisKeys.task_assignees(task_id), uid_str)
        pipe.sadd(RedisKeys.user_tasks(uid_str), task_id)
        pipe.zadd(RedisKeys.user_deadlines(uid_str), {task_id: due_ts})

    pipe.execute()
    return task_data


def get_task_by_id(task_id: str) -> Optional[dict[str, str]]:
    """Recupere le Hash brut d'une tache."""
    raw = get_redis().hgetall(RedisKeys.task(str(task_id)))
    return raw if raw else None


def get_task_assignee_ids(task_id: str) -> list[str]:
    """Retourne les identifiants des responsables d'une tache."""
    ids = get_redis().smembers(RedisKeys.task_assignees(str(task_id)))
    return sorted(ids, key=lambda x: int(x) if x.isdigit() else x)


def update_task_fields(
    task_id: str,
    updates: dict[str, str],
    new_assignee_ids: Optional[list[str]] = None,
    new_due_ts: Optional[float] = None,
) -> Optional[dict[str, str]]:
    """Met a jour une tache et synchronise ses index d'echeances et d'assignation."""
    r = get_redis()
    current = get_task_by_id(task_id)
    if not current:
        return None

    updates["updated_at"] = now_utc_iso()
    effective_due_ts = new_due_ts if new_due_ts is not None else float(current.get("due_ts") or 0)
    current_assignees = set(get_task_assignee_ids(task_id))

    pipe = r.pipeline(transaction=True)
    pipe.hset(RedisKeys.task(task_id), mapping=updates)

    if new_due_ts is not None:
        if current.get("project_id"):
            pipe.zadd(RedisKeys.project_deadlines(current["project_id"]), {task_id: effective_due_ts})
        if new_assignee_ids is None:
            for uid in current_assignees:
                pipe.zadd(RedisKeys.user_deadlines(uid), {task_id: effective_due_ts})

    if new_assignee_ids is not None:
        target_assignees = {str(uid) for uid in new_assignee_ids}
        removed = current_assignees - target_assignees
        added = target_assignees - current_assignees

        for uid in removed:
            pipe.srem(RedisKeys.task_assignees(task_id), uid)
            pipe.srem(RedisKeys.user_tasks(uid), task_id)
            pipe.zrem(RedisKeys.user_deadlines(uid), task_id)

        for uid in added:
            pipe.sadd(RedisKeys.task_assignees(task_id), uid)
            pipe.sadd(RedisKeys.user_tasks(uid), task_id)

        for uid in target_assignees:
            pipe.zadd(RedisKeys.user_deadlines(uid), {task_id: effective_due_ts})

    pipe.execute()
    return get_task_by_id(task_id)


def add_assignee(task_id: str, user_id: str) -> None:
    """Assigne un membre a une tache (utilise notamment pour la reprise de tache)."""
    task = get_task_by_id(task_id)
    if not task:
        return
    r = get_redis()
    due_ts = float(task.get("due_ts") or 0)
    pipe = r.pipeline(transaction=True)
    pipe.sadd(RedisKeys.task_assignees(task_id), str(user_id))
    pipe.sadd(RedisKeys.user_tasks(user_id), task_id)
    pipe.zadd(RedisKeys.user_deadlines(user_id), {task_id: due_ts})
    pipe.execute()


def delete_task_cascade(task_id: str) -> None:
    """Supprime une tache, ses commentaires et toutes ses references dans les index."""
    r = get_redis()
    task = get_task_by_id(task_id)
    if not task:
        return

    assignees = get_task_assignee_ids(task_id)
    comment_ids = r.zrange(RedisKeys.task_comments(task_id), 0, -1)

    pipe = r.pipeline(transaction=True)
    for cid in comment_ids:
        pipe.delete(RedisKeys.comment(cid))
    pipe.delete(RedisKeys.task_comments(task_id))

    for uid in assignees:
        pipe.srem(RedisKeys.user_tasks(uid), task_id)
        pipe.zrem(RedisKeys.user_deadlines(uid), task_id)
    pipe.delete(RedisKeys.task_assignees(task_id))

    if task.get("project_id"):
        pipe.srem(RedisKeys.project_tasks(task["project_id"]), task_id)
        pipe.zrem(RedisKeys.project_deadlines(task["project_id"]), task_id)
    pipe.delete(RedisKeys.task(task_id))
    pipe.execute()
