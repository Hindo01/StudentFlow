"""Fixtures partagees pour la suite de tests StudentFlow."""

import os
import sys
from pathlib import Path
import fakeredis
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app import create_app


@pytest.fixture()
def redis_client():
    """Fournit une instance Redis isolee (FakeRedis en memoire par defaut)."""
    server = fakeredis.FakeServer()
    client = fakeredis.FakeRedis(server=server, decode_responses=True)
    yield client
    client.flushall()


@pytest.fixture()
def app(redis_client):
    """Cree une instance Flask configuree pour les tests."""
    application = create_app(custom_redis=redis_client)
    application.config["TESTING"] = True
    return application


@pytest.fixture()
def client(app):
    """Client HTTP de test Flask."""
    return app.test_client()


def register_and_auth(client, full_name, username, email, password="Password123", field_of_study="Informatique"):
    """Helper pour inscrire un etudiant et recuperer son jeton CSRF."""
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": full_name,
            "username": username,
            "email": email,
            "password": password,
            "field_of_study": field_of_study,
        },
    )
    body = res.get_json()
    csrf = body["data"]["csrf_token"] if res.status_code == 201 else ""
    return res, body, csrf


def auth_headers(csrf_token: str) -> dict[str, str]:
    """Construit les en-tetes CSRF pour les requetes mutantes."""
    return {"X-CSRF-Token": csrf_token}
