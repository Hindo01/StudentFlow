"""Tests de fumee des pages HTML, redirections de securite et fichiers statiques."""

from tests.conftest import register_and_auth


def test_html_routes_protection_and_assets(client):
    private_paths = [
        "/dashboard",
        "/projects",
        "/project",
        "/tasks",
        "/calendar",
        "/notifications",
        "/profile",
    ]
    # Sans session -> redirection vers /login
    for path in private_paths:
        res = client.get(path)
        assert res.status_code == 302
        assert "/login" in res.headers["Location"]

    # Pages publiques accessibles
    assert client.get("/login").status_code == 200
    assert client.get("/register").status_code == 200

    # Connexion -> pages privees accessibles en 200
    register_and_auth(client, "Test UI", "test_ui", "ui@univ.edu")
    for path in private_paths:
        res = client.get(path)
        assert res.status_code == 200

    # Verification des fichiers CSS / JS / SVG servis separement
    assert client.get("/css/variables.css").status_code == 200
    assert client.get("/css/base.css").status_code == 200
    assert client.get("/css/layout.css").status_code == 200
    assert client.get("/js/api.js").status_code == 200
    assert client.get("/js/dashboard.js").status_code == 200
    assert client.get("/assets/logo.svg").status_code == 200
