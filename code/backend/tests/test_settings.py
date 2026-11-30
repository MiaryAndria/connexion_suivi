from __future__ import annotations


def test_settings_requires_admin(client, reader_headers):
    assert client.get("/api/v1/settings", headers=reader_headers).status_code == 403


def test_settings_readable_by_admin(client, admin_headers):
    response = client.get("/api/v1/settings", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert "elastic" in body and "sync" in body
    assert body["elastic"]["demo_fallback"] is True  # forcé par les tests
    assert isinstance(body["sync"]["refresh_interval_seconds"], int)


def test_public_settings(client, reader_headers):
    response = client.get("/api/v1/settings/public", headers=reader_headers)
    assert response.status_code == 200
    assert response.json()["refresh_interval_seconds"] >= 5


def test_settings_rejects_invalid_url(client, admin_headers):
    response = client.put(
        "/api/v1/settings", headers=admin_headers, json={"es_url": "ftp://serveur"}
    )
    assert response.status_code == 422


def test_settings_rejects_invalid_interval(client, admin_headers):
    response = client.put(
        "/api/v1/settings", headers=admin_headers, json={"refresh_interval_seconds": 1}
    )
    assert response.status_code == 422


def test_settings_update_accepts_valid_payload(client, admin_headers):
    response = client.put(
        "/api/v1/settings",
        headers=admin_headers,
        json={"refresh_interval_seconds": 45, "es_timeout_seconds": 8},
    )
    assert response.status_code == 200
    assert response.json()["sync"]["refresh_interval_seconds"] >= 5


def test_elasticsearch_check_reports_failure_without_server(client, admin_headers):
    response = client.post("/api/v1/settings/check-elasticsearch", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["ok"] is False
