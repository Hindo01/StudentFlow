"""Routes API REST du Module 1 : Authentification et sessions."""

from flask import Blueprint, g, make_response, request

from backend.config import Config
from backend.services import auth_service
from backend.utils.decorators import login_required
from backend.utils.response import error_response, success_response
from backend.utils.validators import ValidationError

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _attach_session_cookie(resp, session_token: str):
    """Attache le cookie de session HttpOnly a la reponse HTTP."""
    resp.set_cookie(
        key=Config.SESSION_COOKIE_NAME,
        value=session_token,
        max_age=Config.SESSION_TTL_SECONDS,
        httponly=Config.SESSION_COOKIE_HTTPONLY,
        samesite=Config.SESSION_COOKIE_SAMESITE,
        path="/",
    )
    return resp


@auth_bp.post("/register")
def register():
    """Inscription d'un nouvel etudiant."""
    payload = request.get_json(silent=True) or {}
    try:
        result = auth_service.register_user(payload)
    except ValidationError as exc:
        return error_response(str(exc), 400)
    except auth_service.AuthConflictError as exc:
        return error_response(str(exc), 409)

    resp, status = success_response(
        data={"user": result["user"], "csrf_token": result["csrf_token"]},
        message="Compte cree avec succes.",
        status_code=201,
    )
    return _attach_session_cookie(make_response(resp, status), result["session_token"])


@auth_bp.post("/login")
def login():
    """Connexion d'un etudiant existant."""
    payload = request.get_json(silent=True) or {}
    try:
        result = auth_service.login_user(payload)
    except ValidationError as exc:
        return error_response(str(exc), 400)
    except auth_service.AuthCredentialsError as exc:
        return error_response(str(exc), 401)

    resp, status = success_response(
        data={"user": result["user"], "csrf_token": result["csrf_token"]},
        message="Connexion reussie.",
        status_code=200,
    )
    return _attach_session_cookie(make_response(resp, status), result["session_token"])


@auth_bp.post("/logout")
@login_required
def logout():
    """Deconnexion et invalidation de la session dans Redis."""
    auth_service.destroy_session(getattr(g, "session_token", ""))
    resp, status = success_response(message="Deconnexion reussie.", status_code=200)
    response = make_response(resp, status)
    response.delete_cookie(Config.SESSION_COOKIE_NAME, path="/")
    return response


@auth_bp.get("/me")
@login_required
def me():
    """Retourne l'utilisateur connecte et son jeton CSRF courant."""
    return success_response(
        data={"user": g.current_user, "csrf_token": g.csrf_token},
        status_code=200,
    )
