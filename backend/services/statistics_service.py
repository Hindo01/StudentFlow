"""Logique metier du Module 9 : Tableau de bord complet et statistiques Chart.js."""

from typing import Any
from backend.services import notification_service, project_service, task_service
from backend.utils.validators import now_utc_ts


def get_dashboard_statistics(user_id: str) -> dict[str, Any]:
    """Agrege les indicateurs cles, projets, echeances, notifications et donnees graphiques."""
    projects = project_service.list_user_projects(user_id)
    tasks = task_service.list_user_accessible_tasks(user_id)
    notifs = notification_service.list_user_notifications(user_id, page=1, limit=5)

    now_ts = now_utc_ts()
    total_tasks = len(tasks)
    todo_count = sum(1 for t in tasks if t["status"] == "a_faire")
    in_progress_count = sum(1 for t in tasks if t["status"] == "en_cours")
    completed_count = sum(1 for t in tasks if t["status"] == "terminee")
    overdue_count = sum(1 for t in tasks if t["status"] != "terminee" and t["due_ts"] < now_ts)

    completion_rate = round((completed_count / total_tasks) * 100, 1) if total_tasks > 0 else 0.0

    # Prochaines echeances (taches non terminees triees par date limite croissante)
    upcoming = [t for t in tasks if t["status"] != "terminee"]
    upcoming.sort(key=lambda t: t["due_ts"])

    priority_dist = {
        "basse": sum(1 for t in tasks if t["priority"] == "basse"),
        "moyenne": sum(1 for t in tasks if t["priority"] == "moyenne"),
        "haute": sum(1 for t in tasks if t["priority"] == "haute"),
        "urgente": sum(1 for t in tasks if t["priority"] == "urgente"),
    }

    return {
        "kpi": {
            "total_tasks": total_tasks,
            "todo_tasks": todo_count,
            "in_progress_tasks": in_progress_count,
            "completed_tasks": completed_count,
            "overdue_tasks": overdue_count,
            "completion_rate": completion_rate,
            "total_projects": len(projects),
        },
        "upcoming_deadlines": upcoming[:6],
        "projects": projects,
        "recent_notifications": notifs["items"],
        "unread_notifications": notifs["unread_count"],
        "charts": {
            "status_distribution": {
                "a_faire": todo_count,
                "en_cours": in_progress_count,
                "terminee": completed_count,
                "en_retard": overdue_count,
            },
            "priority_distribution": priority_dist,
            "project_progress": [
                {
                    "id": p["id"],
                    "title": p["title"],
                    "progress": p["progress"],
                    "completed_tasks": p["completed_tasks"],
                    "total_tasks": p["total_tasks"],
                }
                for p in projects
            ],
        },
    }
