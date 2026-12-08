"""Routes API REST du Module 4 : Invitations par e-mail."""

from flask import Blueprint, g, request

from backend.services import invitation_service
from backend.services.invitation_service import InvitationConflictError
from backend.utils.decorators import login_required, project_member_required
from backend.utils.response import error_response, success_response
from backend.utils.validators import ValidationError

invitation_bp = Blueprint("invitations", __name__, url_prefix="/api")


@invitation_bp.get("/invitations")
@login_required
def list_my_invitations():
    """Consulte les invitations recues et envoyees par l'etudiant connecte."""
    data = invitation_service.list_my_invitations(g.current_user_id)
    return success_response(data=data, status_code=200)


@invitation_bp.get("/projects/<project_id>/invitations")
@login_required
@project_member_required
def list_project_invitations(project_id: str):
    """Consulte les invitations d'un projet donne."""
    invitations = invitation_service.list_project_invitations(project_id)
    return success_response(data={"invitations": invitations}, status_code=200)


@invitation_bp.post("/projects/<project_id>/invitations")
@login_required
@project_member_required
def send_invitation(project_id: str):
    """Envoie une invitation a un etudiant via son adresse e-mail."""
    payload = request.get_json(silent=True) or {}
    try:
        inv = invitation_service.send_invitation(project_id, g.current_user_id, payload.get("email"))
    except ValidationError as exc:
        return error_response(str(exc), 400)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except InvitationConflictError as exc:
        return error_response(str(exc), 409)

    return success_response(
        data={"invitation": inv},
        message="Invitation envoyee avec succes.",
        status_code=201,
    )


@invitation_bp.post("/invitations/<invitation_id>/accept")
@login_required
def accept_invitation(invitation_id: str):
    """Accepte une invitation recue."""
    try:
        inv = invitation_service.respond_invitation(invitation_id, g.current_user_id, accept=True)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)
    except InvitationConflictError as exc:
        return error_response(str(exc), 409)

    return success_response(
        data={"invitation": inv},
        message="Invitation acceptee. Vous etes maintenant membre du projet.",
        status_code=200,
    )


@invitation_bp.post("/invitations/<invitation_id>/decline")
@login_required
def decline_invitation(invitation_id: str):
    """Refuse une invitation recue."""
    try:
        inv = invitation_service.respond_invitation(invitation_id, g.current_user_id, accept=False)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)
    except InvitationConflictError as exc:
        return error_response(str(exc), 409)

    return success_response(
        data={"invitation": inv},
        message="Invitation refusee.",
        status_code=200,
    )
