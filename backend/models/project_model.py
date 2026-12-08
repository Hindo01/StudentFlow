"""Couche modele Redis pour les projets, membres et journal d'activite."""

import json
from typing import Any, Optional
from backend.database.redis_client import get_redis
from backend.models.keys import RedisKeys
from backend.utils.validators import now_utc_iso


def create_project(
    title: str,
    description: str,
    start_date: str,
    due_date: str,
    created_by: str,
) -> dict[str, Any]:
    """Cree un projet dans Redis et y associe son createur comme membre initial."""
    r = get_redis()
    project_id = str(r.incr(RedisKeys.SEQ_PROJECT))
    now = now_utc_iso()

    project_data = {
        "id": project_id,
        "title": title,
        "description": description,
        "start_date": start_date,
        "due_date": due_date,
        "created_by": str(created_by),
        "created_at": now,
        "updated_at": now,
    }

    pipe = r.pipeline(transaction=True)
    pipe.hset(RedisKeys.project(project_id), mapping=project_data)
    pipe.sadd(RedisKeys.project_members(project_id), str(created_by))
    pipe.sadd(RedisKeys.user_projects(created_by), project_id)
    pipe.execute()

    return project_data


def get_project_by_id(project_id: str) -> Optional[dict[str, str]]:
    """Recupere un projet par son identifiant."""
    raw = get_redis().hgetall(RedisKeys.project(str(project_id)))
    return raw if raw else None


def update_project(project_id: str, updates: dict[str, str]) -> Optional[dict[str, str]]:
    """Met a jour les champs d'un projet existant."""
    r = get_redis()
    key = RedisKeys.project(project_id)
    if not r.exists(key):
        return None
    updates["updated_at"] = now_utc_iso()
    r.hset(key, mapping=updates)
    return get_project_by_id(project_id)


def get_project_member_ids(project_id: str) -> list[str]:
    """Retourne les identifiants de tous les membres acceptes d'un projet."""
    return sorted(get_redis().smembers(RedisKeys.project_members(project_id)), key=lambda x: int(x) if x.isdigit() else x)


def get_user_project_ids(user_id: str) -> list[str]:
    """Retourne les identifiants des projets auxquels participe l'etudiant."""
    return sorted(get_redis().smembers(RedisKeys.user_projects(user_id)), key=lambda x: int(x) if x.isdigit() else x)


def add_activity(project_id: str, actor_id: str, actor_name: str, action: str, details: str) -> None:
    """Enregistre un evenement dans la List Redis d'activite du projet."""
    r = get_redis()
    entry = json.dumps(
        {
            "actor_id": str(actor_id),
            "actor_name": actor_name,
            "action": action,
            "details": details,
            "timestamp": now_utc_iso(),
        }
    )
    key = RedisKeys.project_activity(project_id)
    pipe = r.pipeline(transaction=True)
    pipe.lpush(key, entry)
    pipe.ltrim(key, 0, 99)
    pipe.execute()


def get_activity(project_id: str, limit: int = 30) -> list[dict[str, Any]]:
    """Retourne les derniers evenements du projet."""
    raw_items = get_redis().lrange(RedisKeys.project_activity(project_id), 0, limit - 1)
    events = []
    for item in raw_items:
        try:
            events.append(json.loads(item))
        except json.JSONDecodeError:
            continue
    return events


def delete_project_cascade(project_id: str) -> None:
    """Supprime un projet et toutes ses relations (taches, commentaires, invitations, membres)."""
    r = get_redis()
    task_ids = list(r.smembers(RedisKeys.project_tasks(project_id)))
    member_ids = list(r.smembers(RedisKeys.project_members(project_id)))
    inv_ids = r.zrange(RedisKeys.project_invitations(project_id), 0, -1)

    pipe = r.pipeline(transaction=True)

    # Nettoyage des taches et commentaires associes
    for tid in task_ids:
        comment_ids = r.zrange(RedisKeys.task_comments(tid), 0, -1)
        for cid in comment_ids:
            pipe.delete(RedisKeys.comment(cid))
        pipe.delete(RedisKeys.task_comments(tid))

        assignees = r.smembers(RedisKeys.task_assignees(tid))
        for uid in assignees:
            pipe.srem(RedisKeys.user_tasks(uid), tid)
            pipe.zrem(RedisKeys.user_deadlines(uid), tid)
        pipe.delete(RedisKeys.task_assignees(tid))
        pipe.delete(RedisKeys.task(tid))

    pipe.delete(RedisKeys.project_tasks(project_id))
    pipe.delete(RedisKeys.project_deadlines(project_id))

    # Nettoyage des invitations associees
    for iid in inv_ids:
        inv = r.hgetall(RedisKeys.invitation(iid))
        if inv:
            if inv.get("recipient_id"):
                pipe.zrem(RedisKeys.user_invitations_received(inv["recipient_id"]), iid)
            if inv.get("sender_id"):
                pipe.zrem(RedisKeys.user_invitations_sent(inv["sender_id"]), iid)
        pipe.delete(RedisKeys.invitation(iid))

    pipe.delete(RedisKeys.project_invitations(project_id))
    pipe.delete(RedisKeys.project_pending_emails(project_id))

    # Retrait du projet chez chaque membre
    for uid in member_ids:
        pipe.srem(RedisKeys.user_projects(uid), project_id)

    pipe.delete(RedisKeys.project_members(project_id))
    pipe.delete(RedisKeys.project_activity(project_id))
    pipe.delete(RedisKeys.project(project_id))
    pipe.execute()
