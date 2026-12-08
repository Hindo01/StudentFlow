"""Couche modele Redis pour les utilisateurs et index d'unicite."""

from typing import Any, Optional
from backend.database.redis_client import get_redis
from backend.models.keys import RedisKeys
from backend.utils.validators import now_utc_iso


def sanitize_user(raw_user: dict[str, str]) -> Optional[dict[str, str]]:
    """Retourne une copie publique d'un utilisateur sans son hash de mot de passe."""
    if not raw_user:
        return None
    return {
        "id": raw_user.get("id", ""),
        "username": raw_user.get("username", ""),
        "email": raw_user.get("email", ""),
        "full_name": raw_user.get("full_name", ""),
        "field_of_study": raw_user.get("field_of_study", ""),
        "created_at": raw_user.get("created_at", ""),
        "updated_at": raw_user.get("updated_at", ""),
    }


def create_user(
    username: str,
    email: str,
    password_hash: str,
    full_name: str,
    field_of_study: str = "",
) -> dict[str, str]:
    """Cree un utilisateur dans Redis (Hash + Set global + Strings d'index)."""
    r = get_redis()
    user_id = str(r.incr(RedisKeys.SEQ_USER))
    timestamp = now_utc_iso()
    email_norm = email.strip().lower()
    username_norm = username.strip().lower()

    user_data = {
        "id": user_id,
        "username": username.strip(),
        "email": email_norm,
        "password_hash": password_hash,
        "full_name": full_name.strip(),
        "field_of_study": field_of_study.strip(),
        "created_at": timestamp,
        "updated_at": timestamp,
    }

    pipe = r.pipeline(transaction=True)
    pipe.hset(RedisKeys.user(user_id), mapping=user_data)
    pipe.sadd(RedisKeys.USERS_ALL, user_id)
    pipe.set(RedisKeys.user_email_index(email_norm), user_id)
    pipe.set(RedisKeys.user_username_index(username_norm), user_id)
    pipe.execute()

    return sanitize_user(user_data)  # type: ignore[return-value]


def get_user_by_id(user_id: str, include_hash: bool = False) -> Optional[dict[str, str]]:
    """Recupere un utilisateur par son identifiant."""
    r = get_redis()
    raw = r.hgetall(RedisKeys.user(str(user_id)))
    if not raw:
        return None
    return raw if include_hash else sanitize_user(raw)


def get_user_by_email(email: str, include_hash: bool = False) -> Optional[dict[str, str]]:
    """Recupere un utilisateur a partir de son adresse e-mail via l'index O(1)."""
    r = get_redis()
    user_id = r.get(RedisKeys.user_email_index(email))
    if not user_id:
        return None
    return get_user_by_id(user_id, include_hash=include_hash)


def get_user_by_username(username: str, include_hash: bool = False) -> Optional[dict[str, str]]:
    """Recupere un utilisateur a partir de son nom d'utilisateur via l'index O(1)."""
    r = get_redis()
    user_id = r.get(RedisKeys.user_username_index(username))
    if not user_id:
        return None
    return get_user_by_id(user_id, include_hash=include_hash)


def update_user(
    user_id: str,
    updates: dict[str, Any],
    old_email: Optional[str] = None,
    old_username: Optional[str] = None,
) -> Optional[dict[str, str]]:
    """Met a jour le hash utilisateur et maintient les index email/username de facon atomique."""
    r = get_redis()
    key = RedisKeys.user(user_id)
    if not r.exists(key):
        return None

    updates["updated_at"] = now_utc_iso()
    pipe = r.pipeline(transaction=True)
    pipe.hset(key, mapping=updates)

    new_email = updates.get("email")
    if new_email and old_email and new_email.lower() != old_email.lower():
        pipe.delete(RedisKeys.user_email_index(old_email))
        pipe.set(RedisKeys.user_email_index(new_email), user_id)

    new_username = updates.get("username")
    if new_username and old_username and new_username.lower() != old_username.lower():
        pipe.delete(RedisKeys.user_username_index(old_username))
        pipe.set(RedisKeys.user_username_index(new_username), user_id)

    pipe.execute()
    return get_user_by_id(user_id, include_hash=False)


def delete_user_record(user_id: str, email: str, username: str) -> None:
    """Supprime les donnees principales d'un utilisateur et ses index d'unicite."""
    r = get_redis()
    pipe = r.pipeline(transaction=True)
    pipe.delete(RedisKeys.user(user_id))
    pipe.srem(RedisKeys.USERS_ALL, user_id)
    pipe.delete(RedisKeys.user_email_index(email))
    pipe.delete(RedisKeys.user_username_index(username))
    pipe.delete(RedisKeys.user_projects(user_id))
    pipe.delete(RedisKeys.user_tasks(user_id))
    pipe.delete(RedisKeys.user_deadlines(user_id))
    pipe.delete(RedisKeys.user_notifications(user_id))
    pipe.delete(RedisKeys.user_notifications_unread(user_id))
    pipe.delete(RedisKeys.user_invitations_received(user_id))
    pipe.delete(RedisKeys.user_invitations_sent(user_id))
    pipe.execute()
