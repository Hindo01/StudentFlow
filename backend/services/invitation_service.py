"""Logique metier du Module 4 : Invitations par e-mail, verification compte et anti-doublons."""

from typing import Any
from backend.database.redis_client import get_redis
from backend.models import invitation_model, project_model, user_model
from backend.models.keys import RedisKeys
from backend.services import notification_service
from backend.utils.validators import validate_email


class InvitationConflictError(Exception):
    """Erreur levee en cas de doublon ou d'etat incoherent d'une invitation."""


def _enrich_invitation(inv: dict[str, str]) -> dict[str, Any]:
    project = project_model.get_project_by_id(inv["project_id"])
    sender = user_model.get_user_by_id(inv["sender_id"])
    recipient = user_model.get_user_by_id(inv["recipient_id"])
    return {
        **inv,
        "project_title": project["title"] if project else "Projet supprime",
        "sender_name": sender["full_name"] if sender else "Etudiant",
        "sender_email": sender["email"] if sender else "",
        "recipient_name": recipient["full_name"] if recipient else inv.get("recipient_email", ""),
    }


def send_invitation(project_id: str, sender_id: str, email_raw: object) -> dict[str, Any]:
    """Envoie une invitation apres verification du compte cible et prevention des doublons."""
    email = validate_email(email_raw)
    project = project_model.get_project_by_id(project_id)
    if not project:
        raise ValueError("Projet introuvable.")

    recipient = user_model.get_user_by_email(email)
    if not recipient:
        raise ValueError("Aucun compte etudiant trouve avec cette adresse e-mail.")

    if str(recipient["id"]) == str(sender_id):
        raise InvitationConflictError("Vous ne pouvez pas vous inviter vous-meme.")

    if get_redis().sismember(RedisKeys.project_members(project_id), recipient["id"]):
        raise InvitationConflictError("Cet etudiant est deja membre du projet.")

    if invitation_model.is_email_pending(project_id, email):
        raise InvitationConflictError("Une invitation est deja en attente pour cette adresse e-mail.")

    inv = invitation_model.create_invitation(
        project_id=project_id,
        sender_id=sender_id,
        recipient_id=recipient["id"],
        recipient_email=email,
    )

    sender = user_model.get_user_by_id(sender_id)
    sender_name = sender["full_name"] if sender else "Un etudiant"
    project_model.add_activity(
        project_id,
        sender_id,
        sender_name,
        "invitation_sent",
        f"Invitation envoyee a {recipient['full_name']} ({email}).",
    )

    notification_service.notify_user(
        user_id=recipient["id"],
        notif_type="invitation_received",
        title="Nouvelle invitation a un projet",
        message=f"{sender_name} vous invite a rejoindre le projet '{project['title']}'.",
        link="/projects",
    )

    return _enrich_invitation(inv)


def list_my_invitations(user_id: str) -> dict[str, list[dict[str, Any]]]:
    """Retourne les invitations recues et envoyees enrichies."""
    raw = invitation_model.list_user_invitations(user_id)
    return {
        "received": [_enrich_invitation(i) for i in raw["received"]],
        "sent": [_enrich_invitation(i) for i in raw["sent"]],
    }


def list_project_invitations(project_id: str) -> list[dict[str, Any]]:
    """Retourne les invitations liees a un projet."""
    r = get_redis()
    inv_ids = r.zrevrange(RedisKeys.project_invitations(project_id), 0, -1)
    result = []
    for iid in inv_ids:
        inv = invitation_model.get_invitation_by_id(iid)
        if inv:
            result.append(_enrich_invitation(inv))
    return result


def respond_invitation(invitation_id: str, user_id: str, accept: bool) -> dict[str, Any]:
    """Accepte ou refuse une invitation recue."""
    inv = invitation_model.get_invitation_by_id(invitation_id)
    if not inv:
        raise ValueError("Invitation introuvable.")

    if str(inv["recipient_id"]) != str(user_id):
        raise PermissionError("Vous ne pouvez repondre qu'a vos propres invitations.")

    if inv["status"] != "pending":
        raise InvitationConflictError("Cette invitation a deja recu une reponse.")

    project = project_model.get_project_by_id(inv["project_id"])
    if not project:
        raise ValueError("Le projet associe n'existe plus.")

    new_status = "accepted" if accept else "declined"
    updated = invitation_model.respond_to_invitation(invitation_id, new_status=new_status, accept=accept)

    recipient = user_model.get_user_by_id(user_id)
    recipient_name = recipient["full_name"] if recipient else "Un etudiant"

    if accept:
        project_model.add_activity(
            inv["project_id"],
            user_id,
            recipient_name,
            "invitation_accepted",
            f"{recipient_name} a rejoint le projet.",
        )
        member_ids = project_model.get_project_member_ids(inv["project_id"])
        notification_service.notify_users(
            member_ids,
            notif_type="invitation_accepted",
            title="Invitation acceptee",
            message=f"{recipient_name} a accepte l'invitation au projet '{project['title']}'.",
            link=f"/project?id={inv['project_id']}",
            exclude_user_id=user_id,
        )
    else:
        project_model.add_activity(
            inv["project_id"],
            user_id,
            recipient_name,
            "invitation_declined",
            f"{recipient_name} a refuse l'invitation.",
        )
        notification_service.notify_user(
            user_id=inv["sender_id"],
            notif_type="invitation_declined",
            title="Invitation refusee",
            message=f"{recipient_name} a refuse votre invitation au projet '{project['title']}'.",
            link=f"/project?id={inv['project_id']}",
        )

    return _enrich_invitation(updated)  # type: ignore[arg-type]
