"""Decorateurs de securite : authentification Redis, protection CSRF et appartenance aux projets."""

from functools import wraps
import json
import secrets
from flask import g, request

from backend.config import Config
from backend.database.redis_client import get_redis
from backend.models.keys import RedisKeys
from backend.utils.response import error_response

MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def load_session_into_g() -> None:
    """Charge la session courante depuis le cookie et Redis dans `flask.g`."""
    g.current_user_id = None
    g.current_user = None
    g.session_token = None
    g.csrf_token = None

    token = request.cookies.get(Config.SESSION_COOKIE_NAME)
    if not token:
        return

    r = get_redis()
    raw_session = r.get(RedisKeys.session(token))
    if not raw_session:
        return

    try:
        session_data = json.loads(raw_session)
    except json.JSONDecodeError:
        return

    user_id = session_data.get("user_id")
    if not user_id:
        return

    user_data = r.hgetall(RedisKeys.user(user_id))
    if not user_data:
        return

    # Renouvelle la duree de vie de la session active (sliding TTL)
    r.expire(RedisKeys.session(token), Config.SESSION_TTL_SECONDS)

    g.session_token = token
    g.current_user_id = str(user_id)
    g.csrf_token = session_data.get("csrf_token")
    g.current_user = {
        "id": user_data["id"],
        "username": user_data["username"],
        "email": user_data["email"],
        "full_name": user_data.get("full_name", ""),
        "field_of_study": user_data.get("field_of_study", ""),
        "created_at": user_data.get("created_at", ""),
        "updated_at": user_data.get("updated_at", ""),
    }


def login_required(view_func):
    """Protege une route API : exige une session valide et un jeton CSRF sur mutations."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not getattr(g, "current_user_id", None):
            return error_response("Authentification requise.", 401)

        if request.method in MUTATING_METHODS:
            header_csrf = request.headers.get("X-CSRF-Token", "")
            expected_csrf = getattr(g, "csrf_token", "") or ""
            if not expected_csrf or not secrets.compare_digest(header_csrf, expected_csrf):
                return error_response("Jeton CSRF manquant ou invalide.", 403)

        return view_func(*args, **kwargs)

    return wrapped


def project_member_required(view_func):
    """Verifie que le projet existe et que l'utilisateur connecte en est membre accepte."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        project_id = str(kwargs.get("project_id", ""))
        r = get_redis()
        if not r.exists(RedisKeys.project(project_id)):
            return error_response("Projet introuvable.", 404)

        if not r.sismember(RedisKeys.project_members(project_id), g.current_user_id):
            return error_response("Acces refuse : vous n'etes pas membre de ce projet.", 403)

        return view_func(*args, **kwargs)

    return wrapped
