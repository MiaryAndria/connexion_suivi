from __future__ import annotations


def test_login_success(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@zital.mg", "password": "Admin@1234"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["user"]["role"] == "admin"
    assert "refresh_token" in response.cookies


def test_login_bad_password(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@zital.mg", "password": "mauvais"},
    )
    assert response.status_code == 401


def test_register_creates_lecteur(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Nouveau Compte",
            "email": "nouveau.compte@zital.mg",
            "password": "Test@1234",
            "confirm_password": "Test@1234",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user"]["role"] == "lecteur"
    assert body["user"]["email"] == "nouveau.compte@zital.mg"
    assert body["access_token"]


def test_register_rejects_mismatched_passwords(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Deux Mots",
            "email": "deux.mots@zital.mg",
            "password": "Test@1234",
            "confirm_password": "Autre@1234",
        },
    )
    assert response.status_code == 422
    assert "correspondent pas" in str(response.json())


def test_register_rejects_short_name(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "A",
            "email": "nom.court@zital.mg",
            "password": "Test@1234",
            "confirm_password": "Test@1234",
        },
    )
    assert response.status_code == 422


def test_register_rejects_duplicate_email(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Doublon",
            "email": "admin@zital.mg",
            "password": "Test@1234",
            "confirm_password": "Test@1234",
        },
    )
    assert response.status_code == 409


def test_register_rejects_short_password(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Court",
            "email": "court@zital.mg",
            "password": "court",
            "confirm_password": "court",
        },
    )
    assert response.status_code == 422


def test_me_requires_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_returns_user(client, reader_headers):
    response = client.get("/api/v1/auth/me", headers=reader_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "lecteur"
    assert body["email"] == "lecteur@zital.mg"
