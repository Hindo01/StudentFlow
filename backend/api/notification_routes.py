"""Routes API REST du Module 10 : Notifications persistantes et statut lu/non lu."""

from flask import Blueprint, g, request

from backend.models import notification_model
from backend.services import notification_service
from backend.utils.decorators import login_required
from backend.utils.response import error_response, success_response
from backend.utils.validators import ValidationError, safe_page_params

notification_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


@notification_bp.get("")
@login_required
def list_notifications():
    """Liste les notifications de l'etudiant connecte."""
    try:
        page, limit = safe_page_params(request.args.get("page"), request.args.get("limit"), default_limit=25)
    except ValidationError as exc:
        return error_response(str(exc), 400)

    unread_only = request.args.get("unread_only", "false").lower() == "true"
    result = notification_service.list_user_notifications(
        g.current_user_id, page=page, limit=limit, unread_only=unread_only
    )
    return success_response(data=result, status_code=200)


@notification_bp.patch("/<notif_id>/read")
@login_required
def mark_notification_read(notif_id: str):
    """Marque une notification specifique comme lue."""
    try:
        notif = notification_service.mark_read(g.current_user_id, notif_id)
    except ValueError as exc:
        return error_response(str(exc), 404)
    except PermissionError as exc:
        return error_response(str(exc), 403)

    return success_response(
        data={
            "notification": notif,
            "unread_count": notification_model.get_unread_count(g.current_user_id),
        },
        message="Notification marquee comme lue.",
        status_code=200,
    )


@notification_bp.patch("/read-all")
@login_required
def mark_all_notifications_read():
    """Marque toutes les notifications de l'utilisateur comme lues."""
    updated_count = notification_service.mark_all_read(g.current_user_id)
    return success_response(
        data={"updated_count": updated_count, "unread_count": 0},
        message="Toutes les notifications ont ete marquees comme lues.",
        status_code=200,
    )
