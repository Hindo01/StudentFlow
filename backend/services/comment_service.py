"""Logique metier du Module 7 : Commentaires sur les taches."""

from typing import Any
from backend.database.redis_client import get_redis
from backend.models import comment_model, project_model, task_model, user_model
from backend.models.keys import RedisKeys
from backend.services import notification_service
from backend.utils.validators import validate_required_str


def _enrich_comment(raw: dict[str, str], current_user_id: str) -> dict[str, Any]:
    author = user_model.get_user_by_id(raw["author_id"])
    return {
        **raw,
        "author_name": author["full_name"] if author else "Ancien membre",
        "author_username": author["username"] if author else "",
        "can_edit": str(raw["author_id"]) == str(current_user_id),
    }


def _assert_task_access(task_id: str, user_id: str) -> dict[str, str]:
    task = task_model.get_task_by_id(task_id)
    if not task:
        raise ValueError("Tache introuvable.")
    if not get_redis().sismember(RedisKeys.project_members(task["project_id"]), str(user_id)):
        raise PermissionError("Acces refuse : vous n'etes pas membre de ce projet.")
    return task


def list_comments(task_id: str, user_id: str) -> list[dict[str, Any]]:
    """Retourne les commentaires d'une tache avec auteur et date."""
    _assert_task_access(task_id, user_id)
    rows = comment_model.list_task_comments(task_id)
    return [_enrich_comment(row, user_id) for row in rows]


def add_comment(task_id: str, user_id: str, content_raw: object) -> dict[str, Any]:
    """Ajoute un commentaire a une tache et notifie les participants."""
    task = _assert_task_access(task_id, user_id)
    content = validate_required_str(content_raw, "commentaire", min_len=1, max_len=1500)

    comment = comment_model.create_comment(
        task_id=task_id,
        project_id=task["project_id"],
        author_id=user_id,
        content=content,
    )

    author = user_model.get_user_by_id(user_id)
    author_name = author["full_name"] if author else "Un membre"
    project = project_model.get_project_by_id(task["project_id"])
    proj_title = project["title"] if project else ""

    project_model.add_activity(
        task["project_id"],
        user_id,
        author_name,
        "comment_added",
        f"Commentaire ajoute sur '{task['title']}'.",
    )

    assignees = task_model.get_task_assignee_ids(task_id)
    member_ids = project_model.get_project_member_ids(task["project_id"])
    targets = set(assignees) | set(member_ids)
    notification_service.notify_users(
        targets,
        notif_type="comment_added",
        title="Nouveau commentaire",
        message=f"{author_name} a commente la tache '{task['title']}' ({proj_title}).",
        link=f"/project?id={task['project_id']}",
        exclude_user_id=user_id,
    )

    return _enrich_comment(comment, user_id)


def update_comment(comment_id: str, user_id: str, content_raw: object) -> dict[str, Any]:
    """Modifie un commentaire (uniquement autorise pour son auteur)."""
    comment = comment_model.get_comment_by_id(comment_id)
    if not comment:
        raise ValueError("Commentaire introuvable.")
    if not get_redis().sismember(RedisKeys.project_members(comment["project_id"]), str(user_id)):
        raise PermissionError("Acces refuse a ce projet.")
    if str(comment["author_id"]) != str(user_id):
        raise PermissionError("Vous ne pouvez modifier que vos propres commentaires.")

    content = validate_required_str(content_raw, "commentaire", min_len=1, max_len=1500)
    updated = comment_model.update_comment(comment_id, content)
    return _enrich_comment(updated, user_id)  # type: ignore[arg-type]


def delete_comment(comment_id: str, user_id: str) -> None:
    """Supprime un commentaire (uniquement autorise pour son auteur)."""
    comment = comment_model.get_comment_by_id(comment_id)
    if not comment:
        raise ValueError("Commentaire introuvable.")
    if not get_redis().sismember(RedisKeys.project_members(comment["project_id"]), str(user_id)):
        raise PermissionError("Acces refuse a ce projet.")
    if str(comment["author_id"]) != str(user_id):
        raise PermissionError("Vous ne pouvez supprimer que vos propres commentaires.")

    comment_model.delete_comment(comment_id, comment["task_id"])
