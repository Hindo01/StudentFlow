"""Tests du Module 1 : Authentification, validation, sessions Redis et protection CSRF."""

from backend.models.keys import RedisKeys
from tests.conftest import auth_headers, register_and_auth


def test_register_login_me_logout_flow(client, redis_client):
    # 1. Inscription valide
    res, body, csrf = register_and_auth(client, "Salma Bennani", "salma_b", "salma@univ.edu")
    assert res.status_code == 201
    assert body["success"] is True
    user = body["data"]["user"]
    assert user["username"] == "salma_b"
    assert user["email"] == "salma@univ.edu"
    assert "password_hash" not in user
    assert csrf

    # Verifie la persistance dans les structures Redis
    stored = redis_client.hgetall(RedisKeys.user(user["id"]))
    assert stored["email"] == "salma@univ.edu"
    assert stored["password_hash"] != "Password123"
    assert redis_client.get(RedisKeys.user_email_index("salma@univ.edu")) == user["id"]
    assert redis_client.get(RedisKeys.user_username_index("salma_b")) == user["id"]

    # 2. Consultation session active (/api/auth/me)
    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.get_json()["data"]["user"]["id"] == user["id"]

    # 3. Protection CSRF : un POST /logout sans X-CSRF-Token doit echouer en 403
    bad_logout = client.post("/api/auth/logout")
    assert bad_logout.status_code == 403

    # 4. Deconnexion valide avec jeton CSRF
    logout_res = client.post("/api/auth/logout", headers=auth_headers(csrf))
    assert logout_res.status_code == 200

    # 5. Route privee refusee apres deconnexion
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/dashboard").status_code == 302

    # 6. Reconnexion par nom d'utilisateur puis par e-mail
    login_res = client.post("/api/auth/login", json={"identifier": "salma_b", "password": "Password123"})
    assert login_res.status_code == 200
    assert login_res.get_json()["data"]["user"]["email"] == "salma@univ.edu"


def test_register_validation_and_duplicates(client):
    # Mot de passe faible
    weak = client.post(
        "/api/auth/register",
        json={"full_name": "Ali", "username": "ali_01", "email": "ali@univ.edu", "password": "abc"},
    )
    assert weak.status_code == 400

    # Creation compte initial
    res, _, _ = register_and_auth(client, "Ali Rami", "ali_01", "ali@univ.edu")
    assert res.status_code == 201

    # Doublon e-mail
    dup_email = client.post(
        "/api/auth/register",
        json={"full_name": "Autre", "username": "autre_02", "email": "ALI@univ.edu", "password": "Password123"},
    )
    assert dup_email.status_code == 409

    # Doublon username
    dup_user = client.post(
        "/api/auth/register",
        json={"full_name": "Autre", "username": "ali_01", "email": "autre@univ.edu", "password": "Password123"},
    )
    assert dup_user.status_code == 409


def test_login_invalid_credentials(client):
    register_and_auth(client, "Youssef", "youssef_1", "youssef@univ.edu")
    res = client.post("/api/auth/login", json={"identifier": "youssef@univ.edu", "password": "WrongPassword1"})
    assert res.status_code == 401
    assert res.get_json()["success"] is False
