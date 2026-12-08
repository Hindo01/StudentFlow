"""Routes API REST du Module 9 : Statistiques et tableau de bord."""

from flask import Blueprint, g

from backend.services import statistics_service
from backend.utils.decorators import login_required
from backend.utils.response import success_response

statistics_bp = Blueprint("statistics", __name__, url_prefix="/api/statistics")


@statistics_bp.get("/dashboard")
@login_required
def get_dashboard():
    """Retourne les indicateurs cles, projets, echeances, notifications et donnees graphiques."""
    data = statistics_service.get_dashboard_statistics(g.current_user_id)
    return success_response(data=data, status_code=200)
