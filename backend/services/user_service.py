"""Logique metier du Module 2 : Consultation, modification et suppression du profil."""

from typing import Any
from werkzeug.security import check_password_hash, generate_password_hash

from backend.models import user_model
from backend.services.auth_service import AuthConflictError, AuthCredentialsError, destroy_session
from backend.utils.validators import (
    ValidationError,
    validate_email,
    validate_optional_str,
    validate_password,
    validate_required_str,
    validate_username,
)


def get_profile(user_id: str) -> dict[str, str]:
    """Retourne les informations publiques du profil de l'etudiant."""
    user = user_model.get_user_by_id(user_id, include_hash=False)
    if not user:
        raise ValueError("Utilisateur introuvable.")
    return user


def update_profile(user_id: str, data: dict[str, Any]) -> dict[str, str]:
    """Met a jour les informations personnelles, le nom d'utilisateur et l'e-mail."""
    current = user_model.get_user_by_id(user_id, include_hash=False)
    if not current:
        raise ValueError("Utilisateur introuvable.")

    full_name = validate_required_str(
        data.get("full_name", current["full_name"]), "nom complet", min_len=2, max_len=100
    )
    field_of_study = validate_optional_str(
        data.get("field_of_study", current.get("field_of_study", "")), "filiere", max_len=120
    )
    new_username = validate_username(data.get("username", current["username"]))
    new_email = validate_email(data.get("email", current["email"]))

    if new_email.lower() != current["email"].lower():
        existing_email = user_model.get_user_by_email(new_email)
        if existing_email and existing_email["id"] != user_id:
            raise AuthConflictError("Cette adresse e-mail est deja utilisee par un autre compte.")

    if new_username.lower() != current["username"].lower():
        existing_username = user_model.get_user_by_username(new_username)
        if existing_username and existing_username["id"] != user_id:
            raise AuthConflictError("Ce nom d'utilisateur est deja pris.")

    updated = user_model.update_user(
        user_id=user_id,
        updates={
            "full_name": full_name,
            "field_of_study": field_of_study,
            "username": new_username,
            "email": new_email,
        },
        old_email=current["email"],
        old_username=current["username"],
    )
    return updated  # type: ignore[return-value]


def change_password(user_id: str, data: dict[str, Any]) -> None:
    """Change le mot de passe apres verification de l'ancien mot de passe."""
    current = user_model.get_user_by_id(user_id, include_hash=True)
    if not current:
        raise ValueError("Utilisateur introuvable.")

    current_password = data.get("current_password")
    if not isinstance(current_password, str) or not current_password:
        raise ValidationError("Le mot de passe actuel est obligatoire.")

    if not check_password_hash(current["password_hash"], current_password):
        raise AuthCredentialsError("Le mot de passe actuel est incorrect.")

    new_password = validate_password(data.get("new_password"))
    new_hash = generate_password_hash(new_password, method="pbkdf2:sha256", salt_length=16)
    user_model.update_user(user_id=user_id, updates={"password_hash": new_hash})


def delete_account(user_id: str, password: object, session_token: str) -> None:
    """Supprime le compte etudiant apres verification du mot de passe et nettoyage propre."""
    current = user_model.get_user_by_id(user_id, include_hash=True)
    if not current:
        raise ValueError("Utilisateur introuvable.")

    if not isinstance(password, str) or not password:
        raise ValidationError("Le mot de passe est obligatoire pour supprimer le compte.")

    if not check_password_hash(current["password_hash"], password):
        raise AuthCredentialsError("Mot de passe incorrect.")

    # Si le service projets est disponible, on fait quitter proprement chaque projet
    try:
        from backend.database.redis_client import get_redis
        from backend.models.keys import RedisKeys
        from backend.services import project_service

        project_ids = list(get_redis().smembers(RedisKeys.user_projects(user_id)))
        for pid in project_ids:
            project_service.leave_project(pid, user_id)
    except ImportError:
        pass

    user_model.delete_user_record(user_id, current["email"], current["username"])
    destroy_session(session_token)
