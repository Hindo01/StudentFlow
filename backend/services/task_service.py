"""Logique metier du Module 6 : Taches individuelles/collectives, statuts et reprise."""

from typing import Any, Optional
from backend.database.redis_client import get_redis
from backend.models import project_model, task_model, user_model
from backend.models.keys import RedisKeys
from backend.services import notification_service
from backend.utils.validators import (
    TASK_PRIORITIES,
    TASK_STATUSES,
    TASK_TYPES,
    ValidationError,
    now_utc_iso,
    now_utc_ts,
    parse_date_to_iso_and_ts,
    validate_choice,
    validate_optional_str,
    validate_required_str,
)


def _validate_assignees(project_id: str, task_type: str, raw_assignees: object, default_user_id: str) -> list[str]:
    """Valide les responsables selon le type de tache et l'appartenance au projet."""
    r = get_redis()
    if raw_assignees is None:
        assignee_ids = [str(default_user_id)]
    elif isinstance(raw_assignees, list):
        assignee_ids = [str(uid) for uid in raw_assignees if str(uid).strip()]
    else:
        raise ValidationError("La liste des responsables doit etre un tableau d'identifiants.")

    # Dedoublonnage tout en conservant l'ordre
    unique_ids = list(dict.fromkeys(assignee_ids))

    if task_type == "individuelle" and len(unique_ids) > 1:
        raise ValidationError("Une tache individuelle ne peut avoir qu'un seul responsable.")

    if task_type == "collective" and len(unique_ids) == 0:
        raise ValidationError("Une tache collective doit avoir au moins un responsable.")

    for uid in unique_ids:
        if not r.sismember(RedisKeys.project_members(project_id), uid):
            raise ValidationError(f"L'utilisateur #{uid} n'est pas membre du projet.")

    return unique_ids


def enrich_task(raw_task: dict[str, str]) -> dict[str, Any]:
    """Enrichit une tache avec ses responsables, son projet et son etat de retard."""
    tid = raw_task["id"]
    pid = raw_task["project_id"]
    assignee_ids = task_model.get_task_assignee_ids(tid)

    assignees = []
    for uid in assignee_ids:
        user = user_model.get_user_by_id(uid)
        if user:
            assignees.append(
                {"id": user["id"], "username": user["username"], "full_name": user["full_name"]}
            )

    project = project_model.get_project_by_id(pid) if pid else None
    due_ts = float(raw_task.get("due_ts") or 0)
    is_overdue = raw_task.get("status") != "terminee" and due_ts > 0 and due_ts < now_utc_ts()

    completed_by_name = ""
    if raw_task.get("completed_by"):
        comp_user = user_model.get_user_by_id(raw_task["completed_by"])
        if comp_user:
            completed_by_name = comp_user["full_name"]

    comment_count = int(get_redis().zcard(RedisKeys.task_comments(tid)))

    return {
        **raw_task,
        "due_ts": due_ts,
        "assignees": assignees,
        "assignee_ids": assignee_ids,
        "is_unassigned": len(assignee_ids) == 0,
        "is_overdue": is_overdue,
        "project_title": project["title"] if project else "",
        "completed_by_name": completed_by_name,
        "comment_count": comment_count,
    }


def _assert_task_member_access(task_id: str, user_id: str) -> dict[str, str]:
    """Verifie que la tache existe et que l'etudiant est membre du projet associe."""
    task = task_model.get_task_by_id(task_id)
    if not task:
        raise ValueError("Tache introuvable.")
    project_id = task.get("project_id", "")
    if project_id:
        allowed = get_redis().sismember(RedisKeys.project_members(project_id), str(user_id))
    else:
        allowed = task.get("created_by") == str(user_id) or str(user_id) in task_model.get_task_assignee_ids(task_id)
    if not allowed:
        raise PermissionError("Acces refuse : vous n'etes pas autorise a consulter cette tache.")
    return task


def create_task(project_id: str, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Cree une tache individuelle ou collective dans un projet et notifie les membres."""
    project = project_model.get_project_by_id(project_id)
    if not project:
        raise ValueError("Projet introuvable.")

    title = validate_required_str(data.get("title"), "titre", min_len=2, max_len=140)
    description = validate_optional_str(data.get("description", ""), "description", max_len=2000)
    priority = validate_choice(data.get("priority", "moyenne"), TASK_PRIORITIES, "priorite")
    status = validate_choice(data.get("status", "a_faire"), TASK_STATUSES, "statut")
    task_type = validate_choice(data.get("task_type", "individuelle"), TASK_TYPES, "type de tache")
    due_date, due_ts = parse_date_to_iso_and_ts(data.get("due_date"), "date limite", required=True)
    assignee_ids = _validate_assignees(project_id, task_type, data.get("assignee_ids"), user_id)

    raw_task = task_model.create_task(
        project_id=project_id,
        title=title,
        description=description,
        priority=priority,
        status=status,
        task_type=task_type,
        due_date=due_date,
        due_ts=due_ts,
        created_by=user_id,
        assignee_ids=assignee_ids,
    )

    actor = user_model.get_user_by_id(user_id)
    actor_name = actor["full_name"] if actor else "Un membre"
    project_model.add_activity(project_id, user_id, actor_name, "task_created", f"Tache '{title}' creee.")

    # Notification aux responsables attribues + autres membres du projet
    member_ids = project_model.get_project_member_ids(project_id)
    notification_service.notify_users(
        assignee_ids,
        notif_type="task_assigned",
        title="Nouvelle tache attribuee",
        message=f"{actor_name} vous a attribue la tache '{title}' ({project['title']}).",
        link=f"/project?id={project_id}",
        exclude_user_id=user_id,
    )
    non_assignees = [uid for uid in member_ids if uid not in assignee_ids]
    notification_service.notify_users(
        non_assignees,
        notif_type="task_created",
        title="Nouvelle tache creee",
        message=f"{actor_name} a cree la tache '{title}' dans '{project['title']}'.",
        link=f"/project?id={project_id}",
        exclude_user_id=user_id,
    )

    return enrich_task(raw_task)


def create_personal_task(user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Cree une tache privee sans projet, visible uniquement par son createur."""
    title = validate_required_str(data.get("title"), "titre", min_len=2, max_len=140)
    description = validate_optional_str(data.get("description", ""), "description", max_len=2000)
    priority = validate_choice(data.get("priority", "moyenne"), TASK_PRIORITIES, "priorite")
    due_date, due_ts = parse_date_to_iso_and_ts(data.get("due_date"), "date limite", required=True)
    raw_task = task_model.create_task(
        project_id=None, title=title, description=description, priority=priority,
        status="a_faire", task_type="individuelle", due_date=due_date, due_ts=due_ts,
        created_by=user_id, assignee_ids=[str(user_id)],
    )
    return enrich_task(raw_task)


def get_task_detail(task_id: str, user_id: str) -> dict[str, Any]:
    """Retourne les details enrichis d'une tache."""
    raw = _assert_task_member_access(task_id, user_id)
    return enrich_task(raw)


def list_project_tasks(project_id: str, filters: Optional[dict[str, str]] = None) -> list[dict[str, Any]]:
    """Liste les taches d'un projet avec filtres optionnels."""
    r = get_redis()
    task_ids = list(r.smembers(RedisKeys.project_tasks(project_id)))
    return _fetch_and_filter_tasks(task_ids, filters or {})


def list_user_accessible_tasks(user_id: str, filters: Optional[dict[str, str]] = None) -> list[dict[str, Any]]:
    """Liste toutes les taches des projets auxquels appartient l'etudiant."""
    r = get_redis()
    project_ids = project_model.get_user_project_ids(user_id)
    all_task_ids: list[str] = list(r.smembers(RedisKeys.user_tasks(user_id)))
    for pid in project_ids:
        all_task_ids.extend(r.smembers(RedisKeys.project_tasks(pid)))
    return _fetch_and_filter_tasks(list(dict.fromkeys(all_task_ids)), filters or {})


def _fetch_and_filter_tasks(task_ids: list[str], filters: dict[str, str]) -> list[dict[str, Any]]:
    if not task_ids:
        return []
    r = get_redis()
    pipe = r.pipeline(transaction=False)
    for tid in task_ids:
        pipe.hgetall(RedisKeys.task(tid))
    raw_tasks = [row for row in pipe.execute() if row]

    tasks = [enrich_task(raw) for raw in raw_tasks]

    status_f = filters.get("status")
    priority_f = filters.get("priority")
    project_f = filters.get("project_id")
    unassigned_f = filters.get("unassigned")
    assigned_to_me = filters.get("assigned_to")

    filtered = []
    for t in tasks:
        if status_f and t["status"] != status_f:
            continue
        if priority_f and t["priority"] != priority_f:
            continue
        if project_f == "personal" and t["project_id"]:
            continue
        if project_f and project_f != "personal" and t["project_id"] != project_f:
            continue
        if unassigned_f == "true" and not t["is_unassigned"]:
            continue
        if assigned_to_me and assigned_to_me not in t["assignee_ids"]:
            continue
        filtered.append(t)

    filtered.sort(key=lambda item: (item["status"] == "terminee", item["due_ts"]))
    return filtered


def update_task(task_id: str, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Modifie les proprietes d'une tache et notifie les personnes concernees."""
    current = _assert_task_member_access(task_id, user_id)
    project_id = current["project_id"]
    old_assignees = set(task_model.get_task_assignee_ids(task_id))
    old_status = current["status"]

    title = validate_required_str(data.get("title", current["title"]), "titre", min_len=2, max_len=140)
    description = validate_optional_str(data.get("description", current.get("description", "")), "description", max_len=2000)
    priority = validate_choice(data.get("priority", current["priority"]), TASK_PRIORITIES, "priorite")
    status = validate_choice(data.get("status", current["status"]), TASK_STATUSES, "statut")
    task_type = validate_choice(data.get("task_type", current["task_type"]), TASK_TYPES, "type de tache")

    if "due_date" in data:
        due_date, due_ts = parse_date_to_iso_and_ts(data["due_date"], "date limite", required=True)
    else:
        due_date = current["due_date"]
        due_ts = float(current.get("due_ts") or 0)

    new_assignee_ids: Optional[list[str]] = None
    if "assignee_ids" in data:
        new_assignee_ids = _validate_assignees(project_id, task_type, data["assignee_ids"], user_id)
    elif task_type == "individuelle" and len(old_assignees) > 1:
        raise ValidationError("Reduisez le nombre de responsables a 1 avant de passer en tache individuelle.")

    updates: dict[str, str] = {
        "title": title,
        "description": description,
        "priority": priority,
        "status": status,
        "task_type": task_type,
        "due_date": due_date,
        "due_ts": str(due_ts),
    }

    if status == "terminee" and old_status != "terminee":
        updates["completed_by"] = str(user_id)
        updates["completed_at"] = now_utc_iso()
    elif status != "terminee" and old_status == "terminee":
        updates["completed_by"] = ""
        updates["completed_at"] = ""

    updated = task_model.update_task_fields(
        task_id,
        updates=updates,
        new_assignee_ids=new_assignee_ids,
        new_due_ts=due_ts if "due_date" in data else None,
    )

    actor = user_model.get_user_by_id(user_id)
    actor_name = actor["full_name"] if actor else "Un membre"
    if not project_id:
        return enrich_task(updated)  # type: ignore[arg-type]
    project = project_model.get_project_by_id(project_id)
    proj_title = project["title"] if project else ""

    project_model.add_activity(project_id, user_id, actor_name, "task_updated", f"Tache '{title}' modifiee.")

    current_assignees = new_assignee_ids if new_assignee_ids is not None else list(old_assignees)
    newly_assigned = [uid for uid in current_assignees if uid not in old_assignees]
    if newly_assigned:
        notification_service.notify_users(
            newly_assigned,
            notif_type="task_assigned",
            title="Tache attribuee",
            message=f"{actor_name} vous a attribue la tache '{title}' ({proj_title}).",
            link=f"/project?id={project_id}",
            exclude_user_id=user_id,
        )

    other_assignees = [uid for uid in current_assignees if uid not in newly_assigned]
    if status == "terminee" and old_status != "terminee":
        _notify_task_completion(project_id, proj_title, title, actor_name, user_id, current_assignees)
    else:
        notification_service.notify_users(
            other_assignees,
            notif_type="task_updated",
            title="Tache modifiee",
            message=f"{actor_name} a modifie la tache '{title}' ({proj_title}).",
            link=f"/project?id={project_id}",
            exclude_user_id=user_id,
        )

    return enrich_task(updated)  # type: ignore[arg-type]


def change_task_status(task_id: str, user_id: str, status_raw: object) -> dict[str, Any]:
    """Met a jour le statut d'une tache (avec regle d'achevement collectif)."""
    current = _assert_task_member_access(task_id, user_id)
    new_status = validate_choice(status_raw, TASK_STATUSES, "statut")
    old_status = current["status"]

    if new_status == old_status:
        return enrich_task(current)

    updates: dict[str, str] = {"status": new_status}
    if new_status == "terminee":
        updates["completed_by"] = str(user_id)
        updates["completed_at"] = now_utc_iso()
    elif old_status == "terminee":
        updates["completed_by"] = ""
        updates["completed_at"] = ""

    updated = task_model.update_task_fields(task_id, updates=updates)
    project_id = current["project_id"]
    project = project_model.get_project_by_id(project_id) if project_id else None
    proj_title = project["title"] if project else ""
    actor = user_model.get_user_by_id(user_id)
    actor_name = actor["full_name"] if actor else "Un membre"
    assignees = task_model.get_task_assignee_ids(task_id)

    if not project_id:
        return enrich_task(updated)  # type: ignore[arg-type]

    project_model.add_activity(
        project_id,
        user_id,
        actor_name,
        "task_status_changed",
        f"Tache '{current['title']}' passee au statut '{new_status}'.",
    )

    if new_status == "terminee":
        _notify_task_completion(project_id, proj_title, current["title"], actor_name, user_id, assignees)
    else:
        notification_service.notify_users(
            assignees,
            notif_type="task_status_changed",
            title="Changement de statut",
            message=f"{actor_name} a passe '{current['title']}' en '{new_status}'.",
            link=f"/project?id={project_id}",
            exclude_user_id=user_id,
        )

    return enrich_task(updated)  # type: ignore[arg-type]


def _notify_task_completion(
    project_id: str,
    proj_title: str,
    task_title: str,
    actor_name: str,
    actor_id: str,
    assignees: list[str],
) -> None:
    """Notifie les participants et membres du projet lorsqu'une tache est terminee."""
    member_ids = project_model.get_project_member_ids(project_id)
    targets = set(assignees) | set(member_ids)
    notification_service.notify_users(
        targets,
        notif_type="task_completed",
        title="Tache terminee",
        message=f"{actor_name} a termine la tache '{task_title}' ({proj_title}).",
        link=f"/project?id={project_id}",
        exclude_user_id=actor_id,
    )


def claim_task(task_id: str, user_id: str) -> dict[str, Any]:
    """Permet a un membre du projet de reprendre une tache sans responsable."""
    current = _assert_task_member_access(task_id, user_id)
    if current["status"] == "terminee":
        raise ValueError("Impossible de reprendre une tache deja terminee.")

    assignees = task_model.get_task_assignee_ids(task_id)
    if current["task_type"] == "individuelle" and len(assignees) > 0:
        raise ValueError("Cette tache individuelle possede deja un responsable.")

    if str(user_id) in assignees:
        return enrich_task(current)

    task_model.add_assignee(task_id, user_id)
    actor = user_model.get_user_by_id(user_id)
    actor_name = actor["full_name"] if actor else "Un membre"
    project_model.add_activity(
        current["project_id"],
        user_id,
        actor_name,
        "task_claimed",
        f"{actor_name} a repris la tache '{current['title']}'.",
    )

    member_ids = project_model.get_project_member_ids(current["project_id"])
    notification_service.notify_users(
        member_ids,
        notif_type="task_assigned",
        title="Tache reprise",
        message=f"{actor_name} a repris la tache '{current['title']}'.",
        link=f"/project?id={current['project_id']}",
        exclude_user_id=user_id,
    )

    return enrich_task(task_model.get_task_by_id(task_id))  # type: ignore[arg-type]


def delete_task(task_id: str, user_id: str) -> None:
    """Supprime une tache d'un projet."""
    current = _assert_task_member_access(task_id, user_id)
    actor = user_model.get_user_by_id(user_id)
    actor_name = actor["full_name"] if actor else "Un membre"
    project_id = current["project_id"]

    task_model.delete_task_cascade(task_id)
    if project_id:
        project_model.add_activity(
            project_id,
            user_id,
            actor_name,
            "task_deleted",
            f"Tache '{current['title']}' supprimee.",
        )
