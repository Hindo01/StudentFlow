"""Routes API REST du Module 7 : Commentaires sur les taches."""

from flask import Blueprint, g, request

from backend.services import comment_service
from backend.utils.decorators import login_required
from backend.utils.response import error_response, success_response
from backend.utils.validators import ValidationError

comment_bp = Blueprint("comments", __name__, url_prefix="/api")


@comment_bp.get("/tasks/<task_id>/comments")
@login_required
def list_comments(task_id: str):
    """Liste les commentaires d'une tache."""
    try:
        comments = comment_service.list_comments(task_id, g.current_user_id)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)
    return success_response(data={"comments": comments}, status_code=200)


@comment_bp.post("/tasks/<task_id>/comments")
@login_required
def create_comment(task_id: str):
    """Ajoute un commentaire sur une tache."""
    payload = request.get_json(silent=True) or {}
    try:
        comment = comment_service.add_comment(task_id, g.current_user_id, payload.get("content"))
    except ValidationError as exc:
        return error_response(str(exc), 400)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)

    return success_response(
        data={"comment": comment},
        message="Commentaire publie.",
        status_code=201,
    )


@comment_bp.put("/comments/<comment_id>")
@login_required
def update_comment(comment_id: str):
    """Modifie un commentaire appartenant a l'etudiant connecte."""
    payload = request.get_json(silent=True) or {}
    try:
        comment = comment_service.update_comment(comment_id, g.current_user_id, payload.get("content"))
    except ValidationError as exc:
        return error_response(str(exc), 400)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)

    return success_response(
        data={"comment": comment},
        message="Commentaire modifie.",
        status_code=200,
    )


@comment_bp.delete("/comments/<comment_id>")
@login_required
def delete_comment(comment_id: str):
    """Supprime un commentaire appartenant a l'etudiant connecte."""
    try:
        comment_service.delete_comment(comment_id, g.current_user_id)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)

    return success_response(message="Commentaire supprime.", status_code=200)
