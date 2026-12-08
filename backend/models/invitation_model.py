"""Couche modele Redis pour les invitations aux projets."""

from typing import Any, Optional
from backend.database.redis_client import get_redis
from backend.models.keys import RedisKeys
from backend.utils.validators import now_utc_iso, now_utc_ts


def create_invitation(
    project_id: str,
    sender_id: str,
    recipient_id: str,
    recipient_email: str,
) -> dict[str, Any]:
    """Cree une invitation en attente et met a jour les index Redis."""
    r = get_redis()
    inv_id = str(r.incr(RedisKeys.SEQ_INVITATION))
    ts = now_utc_ts()
    created_at = now_utc_iso()
    email_norm = recipient_email.strip().lower()

    inv_data = {
        "id": inv_id,
        "project_id": str(project_id),
        "sender_id": str(sender_id),
        "recipient_id": str(recipient_id),
        "recipient_email": email_norm,
        "status": "pending",
        "created_at": created_at,
        "responded_at": "",
    }

    pipe = r.pipeline(transaction=True)
    pipe.hset(RedisKeys.invitation(inv_id), mapping=inv_data)
    pipe.sadd(RedisKeys.project_pending_emails(project_id), email_norm)
    pipe.zadd(RedisKeys.project_invitations(project_id), {inv_id: ts})
    pipe.zadd(RedisKeys.user_invitations_received(recipient_id), {inv_id: ts})
    pipe.zadd(RedisKeys.user_invitations_sent(sender_id), {inv_id: ts})
    pipe.execute()

    return inv_data


def get_invitation_by_id(inv_id: str) -> Optional[dict[str, str]]:
    """Recupere une invitation par son identifiant."""
    raw = get_redis().hgetall(RedisKeys.invitation(str(inv_id)))
    return raw if raw else None


def is_email_pending(project_id: str, email: str) -> bool:
    """Verifie en O(1) si une invitation en attente existe deja pour cet e-mail."""
    return bool(get_redis().sismember(RedisKeys.project_pending_emails(project_id), email.strip().lower()))


def respond_to_invitation(inv_id: str, new_status: str, accept: bool) -> Optional[dict[str, str]]:
    """Met a jour le statut de l'invitation et ajoute le membre si acceptee."""
    r = get_redis()
    inv = get_invitation_by_id(inv_id)
    if not inv:
        return None

    responded_at = now_utc_iso()
    pipe = r.pipeline(transaction=True)
    pipe.hset(
        RedisKeys.invitation(inv_id),
        mapping={"status": new_status, "responded_at": responded_at},
    )
    pipe.srem(RedisKeys.project_pending_emails(inv["project_id"]), inv["recipient_email"])
    if accept:
        pipe.sadd(RedisKeys.project_members(inv["project_id"]), inv["recipient_id"])
        pipe.sadd(RedisKeys.user_projects(inv["recipient_id"]), inv["project_id"])
    pipe.execute()

    return get_invitation_by_id(inv_id)


def list_user_invitations(user_id: str) -> dict[str, list[dict[str, str]]]:
    """Retourne les invitations recues et envoyees par l'etudiant."""
    r = get_redis()
    received_ids = r.zrevrange(RedisKeys.user_invitations_received(user_id), 0, -1)
    sent_ids = r.zrevrange(RedisKeys.user_invitations_sent(user_id), 0, -1)

    def _fetch(ids: list[str]) -> list[dict[str, str]]:
        if not ids:
            return []
        pipe = r.pipeline(transaction=False)
        for iid in ids:
            pipe.hgetall(RedisKeys.invitation(iid))
        return [row for row in pipe.execute() if row]

    return {"received": _fetch(received_ids), "sent": _fetch(sent_ids)}
