"""Routes API REST du Module 6 : Taches individuelles et collectives."""

from flask import Blueprint, g, request

from backend.services import task_service
from backend.utils.decorators import login_required, project_member_required
from backend.utils.response import error_response, success_response
from backend.utils.validators import ValidationError

task_bp = Blueprint("tasks", __name__, url_prefix="/api")


@task_bp.get("/tasks")
@login_required
def list_all_tasks():
    """Liste toutes les taches des projets de l'etudiant avec filtres."""
    filters = {
        "status": request.args.get("status", ""),
        "priority": request.args.get("priority", ""),
        "project_id": request.args.get("project_id", ""),
        "unassigned": request.args.get("unassigned", ""),
        "assigned_to": g.current_user_id if request.args.get("mine") == "true" else "",
    }
    tasks = task_service.list_user_accessible_tasks(g.current_user_id, filters)
    return success_response(data={"tasks": tasks}, status_code=200)


@task_bp.get("/projects/<project_id>/tasks")
@login_required
@project_member_required
def list_project_tasks(project_id: str):
    """Liste les taches d'un projet specifique."""
    filters = {
        "status": request.args.get("status", ""),
        "priority": request.args.get("priority", ""),
        "unassigned": request.args.get("unassigned", ""),
    }
    tasks = task_service.list_project_tasks(project_id, filters)
    return success_response(data={"tasks": tasks}, status_code=200)


@task_bp.post("/projects/<project_id>/tasks")
@login_required
@project_member_required
def create_task(project_id: str):
    """Cree une nouvelle tache dans un projet."""
    payload = request.get_json(silent=True) or {}
    try:
        task = task_service.create_task(project_id, g.current_user_id, payload)
    except ValidationError as exc:
        return error_response(str(exc), 400)
    except ValueError as exc:
        return error_response(str(exc), 404)

    return success_response(
        data={"task": task},
        message="Tache creee avec succes.",
        status_code=201,
    )


@task_bp.post("/tasks/personal")
@login_required
def create_personal_task():
    """Cree une tache personnelle sans projet associe."""
    payload = request.get_json(silent=True) or {}
    try:
        task = task_service.create_personal_task(g.current_user_id, payload)
    except ValidationError as exc:
        return error_response(str(exc), 400)
    return success_response(data={"task": task}, message="Tache personnelle creee avec succes.", status_code=201)


@task_bp.get("/tasks/<task_id>")
@login_required
def get_task(task_id: str):
    """Consulte les details d'une tache."""
    try:
        task = task_service.get_task_detail(task_id, g.current_user_id)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)
    return success_response(data={"task": task}, status_code=200)


@task_bp.put("/tasks/<task_id>")
@login_required
def update_task(task_id: str):
    """Modifie une tache existante."""
    payload = request.get_json(silent=True) or {}
    try:
        task = task_service.update_task(task_id, g.current_user_id, payload)
    except ValidationError as exc:
        return error_response(str(exc), 400)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)

    return success_response(
        data={"task": task},
        message="Tache mise a jour avec succes.",
        status_code=200,
    )


@task_bp.patch("/tasks/<task_id>/status")
@login_required
def patch_task_status(task_id: str):
    """Change le statut d'une tache (avec regle des taches collectives)."""
    payload = request.get_json(silent=True) or {}
    try:
        task = task_service.change_task_status(task_id, g.current_user_id, payload.get("status"))
    except ValidationError as exc:
        return error_response(str(exc), 400)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)

    return success_response(
        data={"task": task},
        message="Statut de la tache mis a jour.",
        status_code=200,
    )


@task_bp.post("/tasks/<task_id>/claim")
@login_required
def claim_task(task_id: str):
    """Permet a un membre du projet de reprendre une tache sans responsable."""
    try:
        task = task_service.claim_task(task_id, g.current_user_id)
    except ValueError as exc:
        return error_response(str(exc), 409 if "responsable" in str(exc) or "deja terminee" in str(exc) else 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)

    return success_response(
        data={"task": task},
        message="Tache reprise avec succes.",
        status_code=200,
    )


@task_bp.delete("/tasks/<task_id>")
@login_required
def delete_task(task_id: str):
    """Supprime une tache."""
    try:
        task_service.delete_task(task_id, g.current_user_id)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)

    return success_response(message="Tache supprimee avec succes.", status_code=200)
