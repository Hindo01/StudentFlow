"""Tests du Module 2 : Consultation, modification et suppression du profil etudiant."""

from backend.models.keys import RedisKeys
from tests.conftest import auth_headers, register_and_auth


def test_update_profile_and_redis_indexes(client, redis_client):
    res, body, csrf = register_and_auth(client, "Salma Bennani", "salma_b", "salma@univ.edu")
    user_id = body["data"]["user"]["id"]

    # Mise a jour email + username + nom + filiere
    upd = client.put(
        "/api/users/profile",
        headers=auth_headers(csrf),
        json={
            "full_name": "Salma Bennani El",
            "username": "salma_new",
            "email": "salma.new@univ.edu",
            "field_of_study": "Master Big Data",
        },
    )
    assert upd.status_code == 200
    updated_user = upd.get_json()["data"]["user"]
    assert updated_user["email"] == "salma.new@univ.edu"
    assert updated_user["username"] == "salma_new"

    # Anciens index supprimes, nouveaux index presents dans Redis
    assert redis_client.get(RedisKeys.user_email_index("salma@univ.edu")) is None
    assert redis_client.get(RedisKeys.user_username_index("salma_b")) is None
    assert redis_client.get(RedisKeys.user_email_index("salma.new@univ.edu")) == user_id
    assert redis_client.get(RedisKeys.user_username_index("salma_new")) == user_id


def test_change_password_and_delete_account(client, redis_client):
    _, body, csrf = register_and_auth(client, "Karim Tazi", "karim_t", "karim@univ.edu")
    user_id = body["data"]["user"]["id"]

    # Mauvais mot de passe actuel
    bad = client.put(
        "/api/users/password",
        headers=auth_headers(csrf),
        json={"current_password": "WrongPassword1", "new_password": "NewPassword2"},
    )
    assert bad.status_code == 401

    # Changement reussi
    ok = client.put(
        "/api/users/password",
        headers=auth_headers(csrf),
        json={"current_password": "Password123", "new_password": "NewPassword2"},
    )
    assert ok.status_code == 200

    # Suppression de compte avec nouveau mot de passe
    del_res = client.delete(
        "/api/users/account",
        headers=auth_headers(csrf),
        json={"password": "NewPassword2"},
    )
    assert del_res.status_code == 200
    assert not redis_client.exists(RedisKeys.user(user_id))
    assert client.get("/api/users/profile").status_code == 401
