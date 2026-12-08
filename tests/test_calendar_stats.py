"""Tests des Modules 8, 9 & 10 : Calendrier, statistiques, notifications et Socket.IO."""

from backend.realtime.socket_events import socketio
from tests.conftest import auth_headers, register_and_auth


def test_calendar_views_and_dashboard_stats(app):
    c1 = app.test_client()
    _, b1, csrf1 = register_and_auth(c1, "Nadia", "nadia_1", "nadia@univ.edu")
    uid1 = b1["data"]["user"]["id"]

    pid = c1.post(
        "/api/projects",
        headers=auth_headers(csrf1),
        json={"title": "Projet Python", "start_date": "2026-12-01", "due_date": "2026-12-31"},
    ).get_json()["data"]["project"]["id"]

    # Tache en retard (2020-01-01)
    c1.post(
        f"/api/projects/{pid}/tasks",
        headers=auth_headers(csrf1),
        json={
            "title": "Tache ancienne en retard",
            "priority": "urgente",
            "status": "a_faire",
            "due_date": "2020-01-10",
            "assignee_ids": [uid1],
        },
    )
    # Tache en cours dans le mois cible (2026-12-12)
    c1.post(
        f"/api/projects/{pid}/tasks",
        headers=auth_headers(csrf1),
        json={
            "title": "Soutenance mi-parcours",
            "priority": "haute",
            "status": "en_cours",
            "due_date": "2026-12-12",
            "assignee_ids": [uid1],
        },
    )
    # Tache terminee dans le mois cible (2026-12-13)
    c1.post(
        f"/api/projects/{pid}/tasks",
        headers=auth_headers(csrf1),
        json={
            "title": "Schema Redis",
            "priority": "moyenne",
            "status": "terminee",
            "due_date": "2026-12-13",
            "assignee_ids": [uid1],
        },
    )

    # Vue mensuelle 2026-12
    cal_month = c1.get("/api/calendar?view=month&date=2026-12-12").get_json()["data"]
    assert cal_month["counts"]["in_range"] == 2
    assert cal_month["counts"]["completed_in_range"] == 1
    assert cal_month["counts"]["overdue_total"] == 1

    # Vue hebdomadaire (semaine du 2026-12-07 au 2026-12-13)
    cal_week = c1.get("/api/calendar?view=week&date=2026-12-12").get_json()["data"]
    assert cal_week["range_start"] == "2026-12-07"
    assert cal_week["range_end"] == "2026-12-13"
    assert len(cal_week["tasks"]) == 2

    # Vue quotidienne (2026-12-12)
    cal_day = c1.get("/api/calendar?view=day&date=2026-12-12").get_json()["data"]
    assert len(cal_day["tasks"]) == 1
    assert cal_day["tasks"][0]["title"] == "Soutenance mi-parcours"

    # Tableau de bord & statistiques
    dash = c1.get("/api/statistics/dashboard").get_json()["data"]
    assert dash["kpi"]["total_tasks"] == 3
    assert dash["kpi"]["todo_tasks"] == 1
    assert dash["kpi"]["in_progress_tasks"] == 1
    assert dash["kpi"]["completed_tasks"] == 1
    assert dash["kpi"]["overdue_tasks"] == 1
    assert dash["kpi"]["completion_rate"] == 33.3
    assert dash["charts"]["project_progress"][0]["progress"] == 33.3


def test_notifications_read_and_websocket_realtime(app):
    c1 = app.test_client()
    c2 = app.test_client()
    _, _, csrf1 = register_and_auth(c1, "Nadia", "nadia_ws", "nadia.ws@univ.edu")
    _, _, csrf2 = register_and_auth(c2, "Omar", "omar_ws", "omar.ws@univ.edu")

    # Connexion Socket.IO authentifiee pour Omar
    sio_client = socketio.test_client(app, flask_test_client=c2)
    assert sio_client.is_connected()

    pid = c1.post(
        "/api/projects",
        headers=auth_headers(csrf1),
        json={"title": "Projet Temps Reel", "start_date": "2026-12-01", "due_date": "2026-12-20"},
    ).get_json()["data"]["project"]["id"]

    # Nadia invite Omar -> declenche notification Redis + WebSocket en temps reel
    c1.post(
        f"/api/projects/{pid}/invitations",
        headers=auth_headers(csrf1),
        json={"email": "omar.ws@univ.edu"},
    )

    received = sio_client.get_received()
    notif_events = [evt for evt in received if evt["name"] == "notification:new"]
    assert len(notif_events) == 1
    assert notif_events[0]["args"][0]["unread_count"] == 1

    # Persistance apres deconnexion : Omar se deconnecte puis se reconnecte
    c2.post("/api/auth/logout", headers=auth_headers(csrf2))
    login2 = c2.post(
        "/api/auth/login",
        json={"identifier": "omar.ws@univ.edu", "password": "Password123"},
    )
    csrf2_new = login2.get_json()["data"]["csrf_token"]

    notifs = c2.get("/api/notifications").get_json()["data"]
    assert notifs["unread_count"] == 1
    nid = notifs["items"][0]["id"]

    # Marquer comme lue
    mark = c2.patch(f"/api/notifications/{nid}/read", headers=auth_headers(csrf2_new))
    assert mark.status_code == 200
    assert mark.get_json()["data"]["unread_count"] == 0
