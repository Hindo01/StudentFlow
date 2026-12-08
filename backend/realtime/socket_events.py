"""Gestion des connexions WebSocket authentifiees avec Flask-SocketIO."""

import json
from flask import request
from flask_socketio import SocketIO, join_room

from backend.config import Config
from backend.database.redis_client import get_redis
from backend.models.keys import RedisKeys

socketio = SocketIO(cors_allowed_origins="*", async_mode=Config.SOCKETIO_ASYNC_MODE)


def _get_user_id_from_cookie() -> str | None:
    """Identifie l'utilisateur connecte via le cookie de session Redis."""
    token = request.cookies.get(Config.SESSION_COOKIE_NAME)
    if not token:
        return None
    raw = get_redis().get(RedisKeys.session(token))
    if not raw:
        return None
    try:
        data = json.loads(raw)
        return str(data.get("user_id")) if data.get("user_id") else None
    except json.JSONDecodeError:
        return None


@socketio.on("connect")
def handle_connect():
    """Place l'utilisateur authentifie dans sa room personnelle `user:<id>`."""
    user_id = _get_user_id_from_cookie()
    if not user_id:
        return False  # Refuse la connexion WebSocket non authentifiee
    join_room(f"user:{user_id}")
    return True


def emit_to_user(user_id: str, event_name: str, payload: dict) -> None:
    """Emet un evenement temps reel vers tous les onglets ouverts d'un etudiant."""
    socketio.emit(event_name, payload, room=f"user:{user_id}")
