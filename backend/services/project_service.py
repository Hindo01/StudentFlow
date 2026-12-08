"""Logique metier des Modules 3 & 5 : Projets, membres, progression et depart libre."""

from typing import Any
from backend.database.redis_client import get_redis
from backend.models import project_model, user_model
from backend.models.keys import RedisKeys
from backend.services import notification_service
from backend.utils.validators import (
    ValidationError,
    parse_date_to_iso_and_ts,
    validate_optional_str,
    validate_required_str,
)


def _compute_project_stats(project_id: str) -> dict[str, Any]:
    """Calcule le nombre de taches et la progression automatique du projet."""
    r = get_redis()
    task_ids = list(r.smembers(RedisKeys.project_tasks(project_id)))
    total = len(task_ids)
    completed = 0
    if total > 0:
        pipe = r.pipeline(transaction=False)
        for tid in task_ids:
            pipe.hget(RedisKeys.task(tid), "status")
        statuses = pipe.execute()
        completed = sum(1 for st in statuses if st == "terminee")

    progress = round((completed / total) * 100, 1) if total > 0 else 0.0
    return {
        "total_tasks": total,
        "completed_tasks": completed,
        "progress": progress,
    }


def _enrich_project(project: dict[str, str], include_details: bool = False) -> dict[str, Any]:
    """Enrichit un projet avec ses membres, sa progression et eventuellement son activite."""
    pid = project["id"]
    member_ids = project_model.get_project_member_ids(pid)
    members = []
    for uid in member_ids:
        u = user_model.get_user_by_id(uid)
        if u:
            members.append(u)

    stats = _compute_project_stats(pid)
    enriched = {
        **project,
        "members": members,
        "member_count": len(members),
        **stats,
    }
    if include_details:
        enriched["activity"] = project_model.get_activity(pid, limit=30)
    return enriched


def list_user_projects(user_id: str) -> list[dict[str, Any]]:
    """Retourne tous les projets dont l'etudiant est membre."""
    project_ids = project_model.get_user_project_ids(user_id)
    projects = []
    for pid in project_ids:
        proj = project_model.get_project_by_id(pid)
        if proj:
            projects.append(_enrich_project(proj, include_details=False))
    projects.sort(key=lambda p: p.get("created_at", ""), reverse=True)
    return projects


def create_project(user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Cree un nouveau projet et ajoute l'etudiant createur comme premier membre."""
    title = validate_required_str(data.get("title"), "titre du projet", min_len=2, max_len=120)
    description = validate_optional_str(data.get("description", ""), "description", max_len=2000)
    start_date, start_ts = parse_date_to_iso_and_ts(data.get("start_date"), "date de debut", required=True)
    due_date, due_ts = parse_date_to_iso_and_ts(data.get("due_date"), "date limite", required=True)

    if due_ts < start_ts:
        raise ValidationError("La date limite du projet ne peut pas etre anterieure a la date de debut.")

    project = project_model.create_project(
        title=title,
        description=description,
        start_date=start_date,
        due_date=due_date,
        created_by=user_id,
    )
    actor = user_model.get_user_by_id(user_id)
    actor_name = actor["full_name"] if actor else "Etudiant"
    project_model.add_activity(project["id"], user_id, actor_name, "project_created", f"Projet '{title}' cree.")
    return _enrich_project(project, include_details=True)


def get_project_detail(project_id: str) -> dict[str, Any]:
    """Retourne les details complets d'un projet."""
    project = project_model.get_project_by_id(project_id)
    if not project:
        raise ValueError("Projet introuvable.")
    return _enrich_project(project, include_details=True)


def update_project(project_id: str, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Met a jour les informations d'un projet (accessible a tout membre accepte)."""
    current = project_model.get_project_by_id(project_id)
    if not current:
        raise ValueError("Projet introuvable.")

    title = validate_required_str(data.get("title", current["title"]), "titre du projet", min_len=2, max_len=120)
    description = validate_optional_str(data.get("description", current.get("description", "")), "description", max_len=2000)
    start_date, start_ts = parse_date_to_iso_and_ts(data.get("start_date", current["start_date"]), "date de debut")
    due_date, due_ts = parse_date_to_iso_and_ts(data.get("due_date", current["due_date"]), "date limite")

    if due_ts < start_ts:
        raise ValidationError("La date limite du projet ne peut pas etre anterieure a la date de debut.")

    updated = project_model.update_project(
        project_id,
        {
            "title": title,
            "description": description,
            "start_date": start_date,
            "due_date": due_date,
        },
    )
    actor = user_model.get_user_by_id(user_id)
    actor_name = actor["full_name"] if actor else "Etudiant"
    project_model.add_activity(project_id, user_id, actor_name, "project_updated", f"Projet '{title}' mis a jour.")
    return _enrich_project(updated, include_details=True)  # type: ignore[arg-type]


def delete_project(project_id: str, user_id: str) -> None:
    """Supprime un projet, nettoie Redis et notifie les autres membres."""
    project = project_model.get_project_by_id(project_id)
    if not project:
        raise ValueError("Projet introuvable.")

    member_ids = project_model.get_project_member_ids(project_id)
    actor = user_model.get_user_by_id(user_id)
    actor_name = actor["full_name"] if actor else "Un membre"

    project_model.delete_project_cascade(project_id)

    notification_service.notify_users(
        member_ids,
        notif_type="project_deleted",
        title="Projet supprime",
        message=f"{actor_name} a supprime le projet '{project['title']}'.",
        link="/projects",
        exclude_user_id=user_id,
    )


def leave_project(project_id: str, user_id: str) -> dict[str, Any]:
    """Permet a un membre de quitter librement un projet en conservant l'historique et les taches."""
    r = get_redis()
    project = project_model.get_project_by_id(project_id)
    if not project:
        raise ValueError("Projet introuvable.")

    if not r.sismember(RedisKeys.project_members(project_id), str(user_id)):
        raise PermissionError("Vous n'etes pas membre de ce projet.")

    actor = user_model.get_user_by_id(user_id)
    actor_name = actor["full_name"] if actor else "Un membre"

    task_ids = list(r.smembers(RedisKeys.project_tasks(project_id)))
    unassigned_count = 0

    pipe = r.pipeline(transaction=True)
    for tid in task_ids:
        task = r.hgetall(RedisKeys.task(tid))
        if not task:
            continue
        if r.sismember(RedisKeys.task_assignees(tid), str(user_id)):
            # Retire la tache des vues personnelles du membre qui part
            pipe.srem(RedisKeys.user_tasks(user_id), tid)
            pipe.zrem(RedisKeys.user_deadlines(user_id), tid)

            # Si la tache n'est pas terminee, retire le responsable (elle devient reprenable si individuelle)
            # Si la tache est terminee, on conserve l'historique des responsables !
            if task.get("status") != "terminee":
                pipe.srem(RedisKeys.task_assignees(tid), str(user_id))
                if task.get("task_type") == "individuelle":
                    unassigned_count += 1

    pipe.srem(RedisKeys.project_members(project_id), str(user_id))
    pipe.srem(RedisKeys.user_projects(user_id), project_id)
    pipe.execute()

    remaining_members = project_model.get_project_member_ids(project_id)
    if not remaining_members:
        project_model.delete_project_cascade(project_id)
        return {"project_deleted": True, "unassigned_tasks": unassigned_count}

    project_model.add_activity(
        project_id,
        user_id,
        actor_name,
        "member_left",
        f"{actor_name} a quitte le projet ({unassigned_count} tache(s) liberee(s)).",
    )

    notification_service.notify_users(
        remaining_members,
        notif_type="member_left",
        title="Depart d'un membre",
        message=f"{actor_name} a quitte le projet '{project['title']}'.",
        link=f"/project?id={project_id}",
        exclude_user_id=user_id,
    )
    return {"project_deleted": False, "unassigned_tasks": unassigned_count}
