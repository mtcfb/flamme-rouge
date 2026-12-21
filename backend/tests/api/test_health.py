from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import app, database_check


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_ok_when_database_answers(client: TestClient) -> None:
    app.dependency_overrides[database_check] = lambda: lambda: True
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"api": "ok", "database": "ok"}


def test_health_503_when_database_is_down(client: TestClient) -> None:
    app.dependency_overrides[database_check] = lambda: lambda: False
    response = client.get("/api/v1/health")
    assert response.status_code == 503
    assert response.json() == {"api": "ok", "database": "unavailable"}


def test_unreachable_database_is_reported_not_raised(monkeypatch: pytest.MonkeyPatch) -> None:
    from app import db

    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://x:y@127.0.0.1:1/none")
    db.engine.cache_clear()
    try:
        assert db.database_ok() is False
    finally:
        db.engine.cache_clear()


def test_docs_are_served_under_api(client: TestClient) -> None:
    assert client.get("/api/docs").status_code == 200
    assert client.get("/api/openapi.json").json()["info"]["title"] == "Flamme Rouge API"
