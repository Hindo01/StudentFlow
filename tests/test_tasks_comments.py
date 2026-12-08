"""Tests des Modules 6 & 7 : Taches individuelles/collectives, reprise apres depart, commentaires."""

from tests.conftest import auth_headers, register_and_auth


def _setup_two_member_project(app):
    c1 = app.test_client()
    c2 = app.test_client()
    _, b1, csrf1 = register_and_auth(c1, "Alice", "alice_t", "alice.t@univ.edu")
    _, b2, csrf2 = register_and_auth(c2, "Bob", "bob_t", "bob.t@univ.edu")
    uid1 = b1["data"]["user"]["id"]
    uid2 = b2["data"]["user"]["id"]

    pid = c1.post(
        "/api/projects",
        headers=auth_headers(csrf1),
        json={"title": "Projet S3", "start_date": "2026-12-01", "due_date": "2026-12-30"},
    ).get_json()["data"]["project"]["id"]

    inv_id = c1.post(
        f"/api/projects/{pid}/invitations",
        headers=auth_headers(csrf1),
        json={"email": "bob.t@univ.edu"},
    ).get_json()["data"]["invitation"]["id"]
    c2.post(f"/api/invitations/{inv_id}/accept", headers=auth_headers(csrf2))
    return (c1, uid1, csrf1), (c2, uid2, csrf2), pid


def test_collective_task_and_leave_reclaim_flow(app):
    (c1, uid1, csrf1), (c2, uid2, csrf2), pid = _setup_two_member_project(app)

    # 1. Tache collective attribuee a Alice et Bob
    t_col = c1.post(
        f"/api/projects/{pid}/tasks",
        headers=auth_headers(csrf1),
        json={
            "title": "Rediger rapport",
            "priority": "haute",
            "task_type": "collective",
            "due_date": "2026-12-25",
            "assignee_ids": [uid1, uid2],
        },
    )
    assert t_col.status_code == 201
    tid_col = t_col.get_json()["data"]["task"]["id"]

    # 2. Tache individuelle en cours attribuee a Bob
    t_ind_open = c2.post(
        f"/api/projects/{pid}/tasks",
        headers=auth_headers(csrf2),
        json={
            "title": "Configurer Redis AOF",
            "priority": "urgente",
            "status": "en_cours",
            "task_type": "individuelle",
            "due_date": "2026-12-18",
            "assignee_ids": [uid2],
        },
    ).get_json()["data"]["task"]
    tid_open = t_ind_open["id"]

    # 3. Tache individuelle terminee par Bob (pour tester la conservation d'historique)
    t_ind_done = c2.post(
        f"/api/projects/{pid}/tasks",
        headers=auth_headers(csrf2),
        json={
            "title": "Installer Docker",
            "priority": "basse",
            "status": "terminee",
            "task_type": "individuelle",
            "due_date": "2026-12-10",
            "assignee_ids": [uid2],
        },
    ).get_json()["data"]["task"]
    tid_done = t_ind_done["id"]

    # 4. Bob termine la tache collective -> devient terminee pour tous (Alice aussi!)
    done_res = c2.patch(
        f"/api/tasks/{tid_col}/status",
        headers=auth_headers(csrf2),
        json={"status": "terminee"},
    )
    assert done_res.status_code == 200
    assert done_res.get_json()["data"]["task"]["status"] == "terminee"
    assert done_res.get_json()["data"]["task"]["completed_by"] == uid2

    # Progression du projet = 2 terminees / 3 total = 66.7%
    proj_detail = c1.get(f"/api/projects/{pid}").get_json()["data"]["project"]
    assert proj_detail["total_tasks"] == 3
    assert proj_detail["completed_tasks"] == 2
    assert proj_detail["progress"] == 66.7

    # 5. Bob quitte le projet :
    # - Sa tache individuelle non terminee (tid_open) devient sans responsable
    # - Sa tache terminee (tid_done) conserve son historique (assignee + completed_by)
    leave_res = c2.post(f"/api/projects/{pid}/leave", headers=auth_headers(csrf2))
    assert leave_res.status_code == 200
    assert leave_res.get_json()["data"]["unassigned_tasks"] == 1

    open_after = c1.get(f"/api/tasks/{tid_open}").get_json()["data"]["task"]
    assert open_after["is_unassigned"] is True
    assert open_after["assignee_ids"] == []

    done_after = c1.get(f"/api/tasks/{tid_done}").get_json()["data"]["task"]
    assert done_after["status"] == "terminee"
    assert uid2 in done_after["assignee_ids"]

    # 6. Alice reprend la tache individuelle sans responsable
    claim_res = c1.post(f"/api/tasks/{tid_open}/claim", headers=auth_headers(csrf1))
    assert claim_res.status_code == 200
    assert claim_res.get_json()["data"]["task"]["assignee_ids"] == [uid1]


def test_comments_author_permissions(app):
    (c1, _, csrf1), (c2, _, csrf2), pid = _setup_two_member_project(app)

    tid = c1.post(
        f"/api/projects/{pid}/tasks",
        headers=auth_headers(csrf1),
        json={"title": "API REST", "due_date": "2026-12-22"},
    ).get_json()["data"]["task"]["id"]

    # Alice poste un commentaire
    com_res = c1.post(
        f"/api/tasks/{tid}/comments",
        headers=auth_headers(csrf1),
        json={"content": "Premier brouillon pret"},
    )
    assert com_res.status_code == 201
    cid = com_res.get_json()["data"]["comment"]["id"]

    # Bob ne peut pas modifier ni supprimer le commentaire d'Alice (403)
    assert c2.put(
        f"/api/comments/{cid}", headers=auth_headers(csrf2), json={"content": "Pirate"}
    ).status_code == 403
    assert c2.delete(f"/api/comments/{cid}", headers=auth_headers(csrf2)).status_code == 403

    # Alice modifie puis supprime son commentaire
    upd = c1.put(
        f"/api/comments/{cid}",
        headers=auth_headers(csrf1),
        json={"content": "Brouillon valide"},
    )
    assert upd.status_code == 200
    assert upd.get_json()["data"]["comment"]["content"] == "Brouillon valide"

    listed = c2.get(f"/api/tasks/{tid}/comments").get_json()["data"]["comments"]
    assert len(listed) == 1
    assert listed[0]["can_edit"] is False

    assert c1.delete(f"/api/comments/{cid}", headers=auth_headers(csrf1)).status_code == 200
    assert c1.get(f"/api/tasks/{tid}/comments").get_json()["data"]["comments"] == []
