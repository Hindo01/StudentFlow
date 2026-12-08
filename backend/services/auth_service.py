"""Logique metier d'authentification et de gestion des sessions Redis."""

import json
import secrets
from typing import Any, Tuple
from werkzeug.security import check_password_hash, generate_password_hash

from backend.config import Config
from backend.database.redis_client import get_redis
from backend.models import user_model
from backend.models.keys import RedisKeys
from backend.utils.validators import (
    ValidationError,
    clean_str,
    now_utc_iso,
    validate_email,
    validate_optional_str,
    validate_password,
    validate_required_str,
    validate_username,
)


class AuthConflictError(Exception):
    """Erreur levee lorsque l'e-mail ou le nom d'utilisateur existe deja."""


class AuthCredentialsError(Exception):
    """Erreur levee lorsque les identifiants de connexion sont incorrects."""


def create_session(user_id: str) -> Tuple[str, str]:
    """Cree une session persistante dans Redis avec un jeton CSRF associe."""
    r = get_redis()
    session_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(24)

    session_payload = {
        "user_id": str(user_id),
        "csrf_token": csrf_token,
        "created_at": now_utc_iso(),
    }
    r.setex(
        RedisKeys.session(session_token),
        Config.SESSION_TTL_SECONDS,
        json.dumps(session_payload),
    )
    return session_token, csrf_token


def destroy_session(session_token: str) -> None:
    """Supprime une session Redis lors de la deconnexion."""
    if session_token:
        get_redis().delete(RedisKeys.session(session_token))


def register_user(data: dict[str, Any]) -> dict[str, Any]:
    """Valide l'inscription, cree le compte et ouvre une session."""
    full_name = validate_required_str(data.get("full_name"), "nom complet", min_len=2, max_len=100)
    username = validate_username(data.get("username"))
    email = validate_email(data.get("email"))
    password = validate_password(data.get("password"))
    field_of_study = validate_optional_str(data.get("field_of_study", ""), "filiere", max_len=120)

    if user_model.get_user_by_email(email):
        raise AuthConflictError("Cette adresse e-mail est deja utilisee.")
    if user_model.get_user_by_username(username):
        raise AuthConflictError("Ce nom d'utilisateur est deja pris.")

    password_hash = generate_password_hash(password, method="pbkdf2:sha256", salt_length=16)
    user = user_model.create_user(
        username=username,
        email=email,
        password_hash=password_hash,
        full_name=full_name,
        field_of_study=field_of_study,
    )
    session_token, csrf_token = create_session(user["id"])
    return {"user": user, "session_token": session_token, "csrf_token": csrf_token}


def login_user(data: dict[str, Any]) -> dict[str, Any]:
    """Authentifie un etudiant par e-mail ou nom d'utilisateur et cree une session."""
    identifier = clean_str(data.get("identifier") or data.get("email") or data.get("username"))
    password = data.get("password")

    if not identifier or not isinstance(password, str) or not password:
        raise ValidationError("L'identifiant et le mot de passe sont obligatoires.")

    if "@" in identifier:
        user_record = user_model.get_user_by_email(identifier.lower(), include_hash=True)
    else:
        user_record = user_model.get_user_by_username(identifier, include_hash=True)

    if not user_record or not check_password_hash(user_record["password_hash"], password):
        raise AuthCredentialsError("Identifiants incorrects.")

    session_token, csrf_token = create_session(user_record["id"])
    return {
        "user": user_model.sanitize_user(user_record),
        "session_token": session_token,
        "csrf_token": csrf_token,
    }
