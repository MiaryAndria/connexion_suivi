from __future__ import annotations

from app.services import filiale_service


def test_timeseries_requires_auth(client):
    assert client.get("/api/v1/traffic/timeseries").status_code == 401


def test_timeseries_default_dimension_is_filiale(client, reader_headers):
    response = client.get(
        "/api/v1/traffic/timeseries?direction=total", headers=reader_headers
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["labels"]
    assert body["unit"] == "Mbps"
    assert body["dimension"] == "filiale"
    assert body["source"] in {"demo", "elasticsearch"}
    labels = {series["label"] for series in body["series"]}
    # Les filiales proviennent du référentiel reseaux_filiales.csv.
    assert labels & set(filiale_service.names())
    for series in body["series"]:
        assert len(series["points"]) == len(body["labels"])


def test_timeseries_by_link(client, reader_headers):
    response = client.get(
        "/api/v1/traffic/timeseries?direction=total&dimension=link",
        headers=reader_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["dimension"] == "link"
    labels = {series["label"] for series in body["series"]}
    assert {"SFI", "YAS", "Orange", "Starlink", "VPN"} <= labels


def test_timeseries_direction_in_and_out(client, reader_headers):
    for direction in ("in", "out"):
        response = client.get(
            f"/api/v1/traffic/timeseries?direction={direction}",
            headers=reader_headers,
        )
        assert response.status_code == 200


def test_invalid_direction_is_rejected(client, reader_headers):
    response = client.get(
        "/api/v1/traffic/timeseries?direction=sideways", headers=reader_headers
    )
    assert response.status_code == 422


def test_range_longer_than_limit_is_rejected(client, reader_headers):
    response = client.get(
        "/api/v1/traffic/timeseries"
        "?from=2026-01-01T00:00:00Z&to=2026-03-01T00:00:00Z",
        headers=reader_headers,
    )
    assert response.status_code == 422


def test_summary_totals(client, reader_headers):
    response = client.get("/api/v1/traffic/summary", headers=reader_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total_gb"] > 0
    assert len(body["links"]) == 5
    assert sum(link["share_pct"] for link in body["links"]) > 99


def test_filiales_are_sorted(client, reader_headers):
    response = client.get("/api/v1/traffic/filiales", headers=reader_headers)
    assert response.status_code == 200
    rows = response.json()["rows"]
    assert len(rows) >= 8
    totals = [row["gb_total"] for row in rows]
    assert totals == sorted(totals, reverse=True)


def test_top_filiales_respects_limit(client, reader_headers):
    response = client.get("/api/v1/traffic/top?limit=3", headers=reader_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["limit"] == 3
    assert len(body["rows"]) == 3
    assert [row["rank"] for row in body["rows"]] == [1, 2, 3]


def test_top_urls(client, reader_headers):
    response = client.get("/api/v1/top/urls?limit=10", headers=reader_headers)
    assert response.status_code == 200
    rows = response.json()["rows"]
    assert len(rows) == 10
    assert all(row["hits"] is not None for row in rows)


def test_top_devices_vector(client, reader_headers):
    response = client.get("/api/v1/top/devices?limit=5", headers=reader_headers)
    assert response.status_code == 200
    rows = response.json()["rows"]
    assert len(rows) == 5
    values = [row["gb"] for row in rows]
    assert values == sorted(values, reverse=True)


def test_top_limit_bounds(client, reader_headers):
    assert client.get("/api/v1/top/urls?limit=0", headers=reader_headers).status_code == 422
    assert client.get("/api/v1/top/urls?limit=101", headers=reader_headers).status_code == 422
