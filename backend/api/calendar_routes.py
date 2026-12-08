"""Routes API REST du Module 8 : Calendrier personnel."""

from flask import Blueprint, g, request

from backend.services import calendar_service
from backend.utils.decorators import login_required
from backend.utils.response import error_response, success_response
from backend.utils.validators import ValidationError

calendar_bp = Blueprint("calendar", __name__, url_prefix="/api/calendar")


@calendar_bp.get("")
@login_required
def get_calendar():
    """Retourne les taches du calendrier personnel (vues month, week, day)."""
    view = request.args.get("view", "month")
    date_param = request.args.get("date")
    try:
        data = calendar_service.get_personal_calendar(g.current_user_id, view_raw=view, date_raw=date_param)
    except ValidationError as exc:
        return error_response(str(exc), 400)
    return success_response(data=data, status_code=200)
