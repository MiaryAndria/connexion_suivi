"""Gestion des comptes : rôles, désactivation, mots de passe.

Chaque test s'exécute dans une transaction annulée à la fin (fixture `client`),
donc la base n'est pas modifiée durablement.
"""

from __future__ import annotations

from app.core.security import hash_password


def _reader_id(client, admin_headers) -> int:
    response = client.get("/api/v1/users", headers=admin_headers)
    assert response.status_code == 200, response.text
    users = response.json()
    for user in users:
        if user["email"] == "lecteur@zital.mg":
            return user["id"]
    raise AssertionError("compte lecteur absent")


# ---------------------------------------------------------------------------
# Contrôle d'accès
# ---------------------------------------------------------------------------
def test_reader_cannot_list_users(client, reader_headers):
    response = client.get("/api/v1/users", headers=reader_headers)
    assert response.status_code == 403


def test_reader_cannot_change_role(client, reader_headers):
    response = client.patch(
        "/api/v1/users/1", json={"role": "admin"}, headers=reader_headers
    )
    assert response.status_code == 403


def test_reader_cannot_reset_password(client, reader_headers):
    response = client.post(
        "/api/v1/users/1/password",
        json={"new_password": "Nouveau12345", "confirm_password": "Nouveau12345"},
        headers=reader_headers,
    )
    assert response.status_code == 403


def test_anonymous_cannot_list_users(client):
    response = client.get("/api/v1/users")
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# Liste et mise à jour
# ---------------------------------------------------------------------------
def test_admin_lists_users(client, admin_headers):
    response = client.get("/api/v1/users", headers=admin_headers)
    assert response.status_code == 200
    emails = {user["email"] for user in response.json()}
    assert {"admin@zital.mg", "lecteur@zital.mg"} <= emails


def test_admin_promotes_reader(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.patch(
        f"/api/v1/users/{user_id}", json={"role": "admin"}, headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["role"] == "admin"


def test_admin_updates_full_name(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.patch(
        f"/api/v1/users/{user_id}",
        json={"full_name": "Lecteur Modifié"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "Lecteur Modifié"


def test_admin_deactivates_reader(client, admin_headers, reader_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.patch(
        f"/api/v1/users/{user_id}", json={"is_active": False}, headers=admin_headers
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    # Le compte désactivé ne peut plus se connecter.
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "lecteur@zital.mg", "password": "Zital@1234"},
    )
    assert login.status_code == 403


def test_unknown_user_returns_404(client, admin_headers):
    response = client.patch(
        "/api/v1/users/999999", json={"role": "admin"}, headers=admin_headers
    )
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Garde-fou : dernier administrateur
# ---------------------------------------------------------------------------
def test_cannot_demote_last_admin(client, admin_headers):
    listing = client.get("/api/v1/users", headers=admin_headers).json()
    admin = next(u for u in listing if u["email"] == "admin@zital.mg")

    response = client.patch(
        f"/api/v1/users/{admin['id']}", json={"role": "lecteur"}, headers=admin_headers
    )
    assert response.status_code == 409
    assert "dernier administrateur" in response.json()["detail"].lower()


def test_cannot_deactivate_last_admin(client, admin_headers):
    listing = client.get("/api/v1/users", headers=admin_headers).json()
    admin = next(u for u in listing if u["email"] == "admin@zital.mg")

    response = client.patch(
        f"/api/v1/users/{admin['id']}", json={"is_active": False}, headers=admin_headers
    )
    assert response.status_code == 409


# ---------------------------------------------------------------------------
# Mots de passe
# ---------------------------------------------------------------------------
def test_admin_resets_reader_password(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.post(
        f"/api/v1/users/{user_id}/password",
        json={"new_password": "Reinit12345", "confirm_password": "Reinit12345"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "lecteur@zital.mg", "password": "Reinit12345"},
    )
    assert login.status_code == 200


def test_password_reset_requires_matching_confirmation(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.post(
        f"/api/v1/users/{user_id}/password",
        json={"new_password": "Reinit12345", "confirm_password": "Different1"},
        headers=admin_headers,
    )
    assert response.status_code == 422


def test_password_reset_rejects_short_password(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.post(
        f"/api/v1/users/{user_id}/password",
        json={"new_password": "court", "confirm_password": "court"},
        headers=admin_headers,
    )
    assert response.status_code == 422


def test_user_changes_own_password(client, reader_headers):
    response = client.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": "Zital@1234",
            "new_password": "MonNouveau123",
            "confirm_password": "MonNouveau123",
        },
        headers=reader_headers,
    )
    assert response.status_code == 200, response.text

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "lecteur@zital.mg", "password": "MonNouveau123"},
    )
    assert login.status_code == 200


def test_change_password_rejects_wrong_current(client, reader_headers):
    response = client.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": "MauvaisMotDePasse",
            "new_password": "MonNouveau123",
            "confirm_password": "MonNouveau123",
        },
        headers=reader_headers,
    )
    assert response.status_code == 400
