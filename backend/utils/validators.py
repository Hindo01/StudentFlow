"""Validation et normalisation des donnees entrantes cote serveur."""

import re
from datetime import datetime, timezone
from typing import Iterable, Optional, Tuple

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")

TASK_PRIORITIES = ("basse", "moyenne", "haute", "urgente")
TASK_STATUSES = ("a_faire", "en_cours", "terminee")
TASK_TYPES = ("individuelle", "collective")


class ValidationError(ValueError):
    """Erreur levee lorsqu'une donnee utilisateur est invalide."""


def clean_str(value: object) -> str:
    """Convertit en chaine et supprime les espaces superflus."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError("Le format du champ doit etre une chaine de caracteres.")
    return value.strip()


def validate_required_str(value: object, field_label: str, min_len: int = 1, max_len: int = 500) -> str:
    """Verifie qu'une chaine est non vide et respecte les bornes de longueur."""
    cleaned = clean_str(value)
    if len(cleaned) < min_len:
        raise ValidationError(f"Le champ '{field_label}' doit contenir au moins {min_len} caractere(s).")
    if len(cleaned) > max_len:
        raise ValidationError(f"Le champ '{field_label}' ne doit pas depasser {max_len} caracteres.")
    return cleaned


def validate_optional_str(value: object, field_label: str, max_len: int = 2000) -> str:
    """Valide une chaine optionnelle en bornant sa longueur."""
    cleaned = clean_str(value)
    if len(cleaned) > max_len:
        raise ValidationError(f"Le champ '{field_label}' ne doit pas depasser {max_len} caracteres.")
    return cleaned


def validate_email(email: object) -> str:
    """Valide et normalise une adresse e-mail en minuscules."""
    cleaned = clean_str(email).lower()
    if not cleaned or len(cleaned) > 120 or not EMAIL_REGEX.match(cleaned):
        raise ValidationError("Adresse e-mail invalide.")
    return cleaned


def validate_username(username: object) -> str:
    """Valide un nom d'utilisateur (3 a 30 caracteres alphanumeriques, _, ., -)."""
    cleaned = clean_str(username)
    if not USERNAME_REGEX.match(cleaned):
        raise ValidationError(
            "Le nom d'utilisateur doit contenir entre 3 et 30 caracteres (lettres, chiffres, _, ., -)."
        )
    return cleaned


def validate_password(password: object) -> str:
    """Valide la robustesse minimale d'un mot de passe."""
    if not isinstance(password, str) or len(password) < 8:
        raise ValidationError("Le mot de passe doit contenir au moins 8 caracteres.")
    if len(password) > 128:
        raise ValidationError("Le mot de passe est trop long.")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        raise ValidationError("Le mot de passe doit contenir au moins une lettre et un chiffre.")
    return password


def validate_choice(value: object, allowed: Iterable[str], field_label: str) -> str:
    """Verifie qu'une valeur appartient a une liste autorisee."""
    cleaned = clean_str(value).lower()
    allowed_tuple = tuple(allowed)
    if cleaned not in allowed_tuple:
        raise ValidationError(
            f"Valeur invalide pour '{field_label}'. Valeurs autorisees : {', '.join(allowed_tuple)}."
        )
    return cleaned


def parse_date_to_iso_and_ts(value: object, field_label: str, required: bool = True) -> Tuple[str, float]:
    """Valide une date ISO (YYYY-MM-DD ou YYYY-MM-DDTHH:MM) et retourne (iso_date, timestamp_utc)."""
    cleaned = clean_str(value)
    if not cleaned:
        if required:
            raise ValidationError(f"La date '{field_label}' est obligatoire.")
        return "", 0.0

    # Supporte YYYY-MM-DD ou format ISO complet
    try:
        if len(cleaned) == 10:
            dt = datetime.strptime(cleaned, "%Y-%m-%d").replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
            return cleaned, dt.timestamp()
        normalized = cleaned.replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%d"), dt.timestamp()
    except ValueError as exc:
        raise ValidationError(f"Format de date invalide pour '{field_label}' (attendu : YYYY-MM-DD).") from exc


def now_utc_iso() -> str:
    """Retourne l'horodatage UTC courant au format ISO 8601."""
    return datetime.now(timezone.utc).isoformat()


def now_utc_ts() -> float:
    """Retourne le timestamp Unix UTC courant."""
    return datetime.now(timezone.utc).timestamp()


def safe_page_params(page_raw: Optional[str], limit_raw: Optional[str], default_limit: int = 20) -> Tuple[int, int]:
    """Parse et borne les parametres de pagination."""
    try:
        page = max(1, int(page_raw or 1))
        limit = min(100, max(1, int(limit_raw or default_limit)))
    except ValueError as exc:
        raise ValidationError("Parametres de pagination invalides.") from exc
    return page, limit
