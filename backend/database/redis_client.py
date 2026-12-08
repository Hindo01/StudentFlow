"""Gestion de la connexion Redis avec redis-py (singleton injectable pour tests)."""

from typing import Optional
import redis

from backend.config import Config

_redis_client: Optional[redis.Redis] = None


def init_redis(custom_client: Optional[redis.Redis] = None) -> redis.Redis:
    """Initialise le client Redis global (ou injecte un client de test)."""
    global _redis_client
    if custom_client is not None:
        _redis_client = custom_client
        return _redis_client

    _redis_client = redis.Redis(
        host=Config.REDIS_HOST,
        port=Config.REDIS_PORT,
        db=Config.REDIS_DB,
        password=Config.REDIS_PASSWORD,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5,
        retry_on_timeout=True,
    )
    return _redis_client


def get_redis() -> redis.Redis:
    """Retourne le client Redis actif en l'initialisant si besoin."""
    global _redis_client
    if _redis_client is None:
        return init_redis()
    return _redis_client


def check_redis_health() -> bool:
    """Verifie que le serveur Redis repond correctement au PING."""
    try:
        return bool(get_redis().ping())
    except redis.RedisError:
        return False
