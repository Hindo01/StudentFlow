"""Routes API REST du Module 2 : Profil etudiant et gestion du compte."""

from flask import Blueprint, g, make_response, request

from backend.config import Config
from backend.services import user_service
from backend.services.auth_service import AuthConflictError, AuthCredentialsError
from backend.utils.decorators import login_required
from backend.utils.response import error_response, success_response
from backend.utils.validators import ValidationError

user_bp = Blueprint("users", __name__, url_prefix="/api/users")


@user_bp.get("/profile")
@login_required
def get_profile():
    """Consulte le profil de l'etudiant connecte."""
    try:
        profile = user_service.get_profile(g.current_user_id)
    except ValueError as exc:
        return error_response(str(exc), 404)
    return success_response(data={"user": profile}, status_code=200)


@user_bp.put("/profile")
@login_required
def update_profile():
    """Met a jour les informations personnelles, e-mail et nom d'utilisateur."""
    payload = request.get_json(silent=True) or {}
    try:
        updated = user_service.update_profile(g.current_user_id, payload)
    except ValidationError as exc:
        return error_response(str(exc), 400)
    except AuthConflictError as exc:
        return error_response(str(exc), 409)
    except ValueError as exc:
        return error_response(str(exc), 404)

    return success_response(
        data={"user": updated},
        message="Profil mis a jour avec succes.",
        status_code=200,
    )


@user_bp.put("/password")
@login_required
def change_password():
    """Modifie le mot de passe de l'utilisateur connecte."""
    payload = request.get_json(silent=True) or {}
    try:
        user_service.change_password(g.current_user_id, payload)
    except ValidationError as exc:
        return error_response(str(exc), 400)
    except AuthCredentialsError as exc:
        return error_response(str(exc), 401)
    except ValueError as exc:
        return error_response(str(exc), 404)

    return success_response(message="Mot de passe modifie avec succes.", status_code=200)


@user_bp.delete("/account")
@login_required
def delete_account():
    """Supprime le compte etudiant apres confirmation du mot de passe."""
    payload = request.get_json(silent=True) or {}
    try:
        user_service.delete_account(
            user_id=g.current_user_id,
            password=payload.get("password"),
            session_token=getattr(g, "session_token", ""),
        )
    except ValidationError as exc:
        return error_response(str(exc), 400)
    except AuthCredentialsError as exc:
        return error_response(str(exc), 401)
    except ValueError as exc:
        return error_response(str(exc), 404)

    resp, status = success_response(message="Compte supprime definitivement.", status_code=200)
    response = make_response(resp, status)
    response.delete_cookie(Config.SESSION_COOKIE_NAME, path="/")
    return response
