from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import limiter

# Tests hors Elasticsearch : on force le repli de démonstration et un mode
# déterministe (les paramètres enregistrés en base sont ignorés).
settings.env = "test"
settings.es_url = ""
settings.es_demo_fallback = True

from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402

limiter.enabled = False

engine = create_engine(settings.database_url, future=True)


@pytest.fixture(scope="session", autouse=True)
def require_database():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT count(*) FROM users")).scalar()
    except SQLAlchemyError as exc:
        pytest.skip(f"Base indisponible ou schéma absent : {exc}")


@pytest.fixture()
def db_session():
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_headers(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@zital.mg", "password": "Admin@1234"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def reader_headers(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "lecteur@zital.mg", "password": "Zital@1234"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
