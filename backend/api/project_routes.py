"""Routes API REST des Modules 3 & 5 : Projets et gestion des membres."""

from flask import Blueprint, g, request

from backend.services import project_service
from backend.utils.decorators import login_required, project_member_required
from backend.utils.response import error_response, success_response
from backend.utils.validators import ValidationError

project_bp = Blueprint("projects", __name__, url_prefix="/api/projects")


@project_bp.get("")
@login_required
def list_projects():
    """Liste les projets auxquels l'etudiant appartient."""
    projects = project_service.list_user_projects(g.current_user_id)
    return success_response(data={"projects": projects}, status_code=200)


@project_bp.post("")
@login_required
def create_project():
    """Cree un nouveau projet collaboratif ou personnel."""
    payload = request.get_json(silent=True) or {}
    try:
        project = project_service.create_project(g.current_user_id, payload)
    except ValidationError as exc:
        return error_response(str(exc), 400)

    return success_response(
        data={"project": project},
        message="Projet cree avec succes.",
        status_code=201,
    )


@project_bp.get("/<project_id>")
@login_required
@project_member_required
def get_project(project_id: str):
    """Consulte les details complets d'un projet (membres, progression, activite)."""
    try:
        project = project_service.get_project_detail(project_id)
    except ValueError as exc:
        return error_response(str(exc), 404)
    return success_response(data={"project": project}, status_code=200)


@project_bp.put("/<project_id>")
@login_required
@project_member_required
def update_project(project_id: str):
    """Modifie les informations d'un projet."""
    payload = request.get_json(silent=True) or {}
    try:
        project = project_service.update_project(project_id, g.current_user_id, payload)
    except ValidationError as exc:
        return error_response(str(exc), 400)
    except ValueError as exc:
        return error_response(str(exc), 404)

    return success_response(
        data={"project": project},
        message="Projet mis a jour avec succes.",
        status_code=200,
    )


@project_bp.delete("/<project_id>")
@login_required
@project_member_required
def delete_project(project_id: str):
    """Supprime un projet et toutes ses donnees liees."""
    try:
        project_service.delete_project(project_id, g.current_user_id)
    except ValueError as exc:
        return error_response(str(exc), 404)
    return success_response(message="Projet supprime avec succes.", status_code=200)


@project_bp.post("/<project_id>/leave")
@login_required
@project_member_required
def leave_project(project_id: str):
    """Permet au membre connecte de quitter librement le projet."""
    try:
        outcome = project_service.leave_project(project_id, g.current_user_id)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)

    return success_response(
        data=outcome,
        message="Vous avez quitte le projet.",
        status_code=200,
    )
