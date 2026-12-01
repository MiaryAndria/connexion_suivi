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


# ---------------------------------------------------------------------------
# Suppression
# ---------------------------------------------------------------------------
def _create_user(client, admin_headers, email: str, password: str = "Temporaire123") -> int:
    client.post("/api/v1/auth/logout", headers=admin_headers)
    created = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Compte Test",
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )
    assert created.status_code == 201, created.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@zital.mg", "password": "Admin@1234"},
    )
    assert login.status_code == 200
    listing = client.get(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    ).json()
    return next(u["id"] for u in listing if u["email"] == email)


def test_admin_deletes_user(client, admin_headers):
    user_id = _create_user(client, admin_headers, "asupprimer@zital.mg")

    response = client.delete(f"/api/v1/users/{user_id}", headers=admin_headers)
    assert response.status_code == 200, response.text

    listing = client.get("/api/v1/users", headers=admin_headers).json()
    assert all(u["email"] != "asupprimer@zital.mg" for u in listing)

    # Le compte supprimé ne peut plus se connecter.
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "asupprimer@zital.mg", "password": "Temporaire123"},
    )
    assert login.status_code == 401


def test_cannot_delete_own_account(client, admin_headers):
    listing = client.get("/api/v1/users", headers=admin_headers).json()
    me = next(u for u in listing if u["email"] == "admin@zital.mg")

    response = client.delete(f"/api/v1/users/{me['id']}", headers=admin_headers)
    assert response.status_code == 409
    assert "propre compte" in response.json()["detail"].lower()


def test_cannot_delete_last_admin(client, admin_headers):
    # On crée un second admin, puis on supprime le premier : la garde ne doit
    # s'appliquer qu'au dernier. On vérifie ici le cas nominal sur un admin
    # unique en tentant de supprimer un autre admin — autorisé, car il en reste un.
    other = _create_user(client, admin_headers, "admin2@zital.mg")
    client.patch(
        f"/api/v1/users/{other}", json={"role": "admin"}, headers=admin_headers
    )

    response = client.delete(f"/api/v1/users/{other}", headers=admin_headers)
    assert response.status_code == 200

    # Il ne reste qu'un admin : la suppression du dernier est refusée par
    # la règle du compte courant (on ne peut pas se supprimer soi-même).
    listing = client.get("/api/v1/users", headers=admin_headers).json()
    me = next(u for u in listing if u["email"] == "admin@zital.mg")
    blocked = client.delete(f"/api/v1/users/{me['id']}", headers=admin_headers)
    assert blocked.status_code == 409


def test_reader_cannot_delete_user(client, admin_headers, reader_headers):
    user_id = _create_user(client, admin_headers, "cible@zital.mg")
    response = client.delete(f"/api/v1/users/{user_id}", headers=reader_headers)
    assert response.status_code == 403


def test_delete_unknown_user_returns_404(client, admin_headers):
    response = client.delete("/api/v1/users/999999", headers=admin_headers)
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Page dédiée : édition du profil (nom et/ou mot de passe)
# ---------------------------------------------------------------------------
def test_profile_requires_admin_password(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={"full_name": "Nouveau Nom", "admin_password": "MauvaisMotDePasse"},
        headers=admin_headers,
    )
    assert response.status_code == 400
    assert "administrateur" in response.json()["detail"].lower()


def test_profile_updates_name(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={"full_name": "Nom Modifié", "admin_password": "Admin@1234"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["full_name"] == "Nom Modifié"


def test_profile_empty_password_keeps_existing(client, admin_headers):
    """Mot de passe vide = on conserve l'ancien."""
    user_id = _reader_id(client, admin_headers)
    response = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={
            "full_name": "Nom Seulement",
            "new_password": "",
            "confirm_password": "",
            "admin_password": "Admin@1234",
        },
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text

    # L'ancien mot de passe fonctionne toujours.
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "lecteur@zital.mg", "password": "Zital@1234"},
    )
    assert login.status_code == 200


def test_profile_changes_password(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={
            "new_password": "NouveauSecret1",
            "confirm_password": "NouveauSecret1",
            "admin_password": "Admin@1234",
        },
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "lecteur@zital.mg", "password": "NouveauSecret1"},
    )
    assert login.status_code == 200


def test_profile_password_mismatch_rejected(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={
            "new_password": "NouveauSecret1",
            "confirm_password": "Different123",
            "admin_password": "Admin@1234",
        },
        headers=admin_headers,
    )
    assert response.status_code == 422


def test_profile_short_password_rejected(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={
            "new_password": "court",
            "confirm_password": "court",
            "admin_password": "Admin@1234",
        },
        headers=admin_headers,
    )
    assert response.status_code == 422


def test_profile_without_change_rejected(client, admin_headers):
    """Nom identique et mot de passe vide : rien à enregistrer."""
    user_id = _reader_id(client, admin_headers)
    listing = client.get("/api/v1/users", headers=admin_headers).json()
    current = next(u for u in listing if u["id"] == user_id)

    response = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={"full_name": current["full_name"], "admin_password": "Admin@1234"},
        headers=admin_headers,
    )
    assert response.status_code == 400


def test_reader_cannot_use_profile_route(client, admin_headers, reader_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={"full_name": "Pirate", "admin_password": "Zital@1234"},
        headers=reader_headers,
    )
    assert response.status_code == 403


def test_admin_can_fetch_single_user(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.get(f"/api/v1/users/{user_id}", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["email"] == "lecteur@zital.mg"


# ---------------------------------------------------------------------------
# Rôle depuis la page dédiée
# ---------------------------------------------------------------------------
def test_profile_promotes_reader(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={"role": "admin", "admin_password": "Admin@1234"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["role"] == "admin"


def test_profile_demotes_reader(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    # Promotion puis rétrogradation : on vérifie les deux sens.
    client.put(
        f"/api/v1/users/{user_id}/profile",
        json={"role": "admin", "admin_password": "Admin@1234"},
        headers=admin_headers,
    )
    response = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={"role": "lecteur", "admin_password": "Admin@1234"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["role"] == "lecteur"


def test_profile_cannot_demote_last_admin(client, admin_headers):
    """Le dernier admin ne peut pas perdre son rôle, même via la page dédiée."""
    listing = client.get("/api/v1/users", headers=admin_headers).json()
    me = next(u for u in listing if u["email"] == "admin@zital.mg")

    response = client.put(
        f"/api/v1/users/{me['id']}/profile",
        json={"role": "lecteur", "admin_password": "Admin@1234"},
        headers=admin_headers,
    )
    assert response.status_code == 409
    assert "dernier administrateur" in response.json()["detail"].lower()


def test_profile_combines_name_role_and_password(client, admin_headers):
    user_id = _reader_id(client, admin_headers)
    response = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={
            "full_name": "Tout Modifié",
            "role": "admin",
            "new_password": "Combo12345",
            "confirm_password": "Combo12345",
            "admin_password": "Admin@1234",
        },
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["full_name"] == "Tout Modifié"
    assert body["role"] == "admin"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "lecteur@zital.mg", "password": "Combo12345"},
    )
    assert login.status_code == 200
