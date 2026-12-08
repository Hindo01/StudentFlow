"""Tests des Modules 3, 4, 5 : Projets, invitations, permissions egalitaires et depart."""

from tests.conftest import auth_headers, register_and_auth


def test_project_crud_and_permissions(app):
    client1 = app.test_client()
    client2 = app.test_client()

    _, _, csrf1 = register_and_auth(client1, "Alice", "alice_1", "alice@univ.edu")
    _, _, csrf2 = register_and_auth(client2, "Bob", "bob_1", "bob@univ.edu")

    # Creation projet par Alice
    create_res = client1.post(
        "/api/projects",
        headers=auth_headers(csrf1),
        json={
            "title": "Projet Big Data",
            "description": "Architecture Redis",
            "start_date": "2026-12-01",
            "due_date": "2026-12-20",
        },
    )
    assert create_res.status_code == 201
    project = create_res.get_json()["data"]["project"]
    pid = project["id"]
    assert project["member_count"] == 1
    assert project["progress"] == 0.0

    # Bob n'est pas membre : acces refuse (403)
    assert client2.get(f"/api/projects/{pid}").status_code == 403

    # Alice invite un email inexistant -> 404
    missing_inv = client1.post(
        f"/api/projects/{pid}/invitations",
        headers=auth_headers(csrf1),
        json={"email": "inconnu@univ.edu"},
    )
    assert missing_inv.status_code == 404

    # Alice invite Bob -> 201
    inv_res = client1.post(
        f"/api/projects/{pid}/invitations",
        headers=auth_headers(csrf1),
        json={"email": "bob@univ.edu"},
    )
    assert inv_res.status_code == 201
    inv_id = inv_res.get_json()["data"]["invitation"]["id"]

    # Doublon d'invitation -> 409
    dup_inv = client1.post(
        f"/api/projects/{pid}/invitations",
        headers=auth_headers(csrf1),
        json={"email": "bob@univ.edu"},
    )
    assert dup_inv.status_code == 409

    # Bob consulte ses invitations et accepte
    my_invs = client2.get("/api/invitations").get_json()["data"]["received"]
    assert len(my_invs) == 1
    acc = client2.post(f"/api/invitations/{inv_id}/accept", headers=auth_headers(csrf2))
    assert acc.status_code == 200

    # Bob a maintenant les memes permissions fonctionnelles (peut modifier le projet)
    upd = client2.put(
        f"/api/projects/{pid}",
        headers=auth_headers(csrf2),
        json={"title": "Projet Big Data & Redis"},
    )
    assert upd.status_code == 200
    assert upd.get_json()["data"]["project"]["title"] == "Projet Big Data & Redis"
    assert upd.get_json()["data"]["project"]["member_count"] == 2

    # Bob quitte le projet librement -> Alice recoit une notification
    leave = client2.post(f"/api/projects/{pid}/leave", headers=auth_headers(csrf2))
    assert leave.status_code == 200
    assert client2.get(f"/api/projects/{pid}").status_code == 403

    alice_notifs = client1.get("/api/notifications").get_json()["data"]["items"]
    assert any(n["type"] == "member_left" for n in alice_notifs)


def test_decline_invitation_allows_reinvite(app):
    client1 = app.test_client()
    client2 = app.test_client()

    _, _, csrf1 = register_and_auth(client1, "Alice", "alice_2", "alice2@univ.edu")
    _, _, csrf2 = register_and_auth(client2, "Bob", "bob_2", "bob2@univ.edu")

    pid = client1.post(
        "/api/projects",
        headers=auth_headers(csrf1),
        json={"title": "Projet Web", "start_date": "2026-12-01", "due_date": "2026-12-15"},
    ).get_json()["data"]["project"]["id"]

    inv_id = client1.post(
        f"/api/projects/{pid}/invitations",
        headers=auth_headers(csrf1),
        json={"email": "bob2@univ.edu"},
    ).get_json()["data"]["invitation"]["id"]

    dec = client2.post(f"/api/invitations/{inv_id}/decline", headers=auth_headers(csrf2))
    assert dec.status_code == 200

    # Re-invitation possible apres refus
    reinv = client1.post(
        f"/api/projects/{pid}/invitations",
        headers=auth_headers(csrf1),
        json={"email": "bob2@univ.edu"},
    )
    assert reinv.status_code == 201
