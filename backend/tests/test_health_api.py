from collections.abc import Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def health_context() -> Generator[tuple[TestClient, Session], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = Session(engine)

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    try:
        yield TestClient(app), db
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_readiness_check_confirms_database_access(health_context) -> None:
    client, _db = health_context

    response = client.get("/api/health/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_readiness_check_returns_service_unavailable_when_database_fails(
    health_context,
) -> None:
    client, _db = health_context

    class BrokenDb:
        def execute(self, _statement):
            raise RuntimeError("database unavailable")

    def broken_db():
        yield BrokenDb()

    app.dependency_overrides[get_db] = broken_db

    response = client.get("/api/health/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "Database is not ready."
