"""Formatage uniforme des reponses JSON de l'API REST."""

from typing import Any, Optional
from flask import jsonify


def success_response(data: Any = None, message: Optional[str] = None, status_code: int = 200):
    """Retourne une reponse JSON standardisee en cas de succes."""
    payload: dict[str, Any] = {"success": True}
    if message is not None:
        payload["message"] = message
    if data is not None:
        payload["data"] = data
    return jsonify(payload), status_code


def error_response(message: str, status_code: int = 400, details: Any = None):
    """Retourne une reponse JSON standardisee en cas d'erreur."""
    payload: dict[str, Any] = {"success": False, "error": message}
    if details is not None:
        payload["details"] = details
    return jsonify(payload), status_code
