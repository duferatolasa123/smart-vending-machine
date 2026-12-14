import hashlib
import secrets
from collections.abc import Generator
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models.admins import Admin


@pytest.fixture()
def activation_api_context() -> Generator[tuple[TestClient, Session, str], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = Session(engine)
    token = secrets.token_urlsafe(48)
    db.add(
        Admin(
            full_name="API Owner",
            email="api-owner@example.com",
            password_hash="unused",
            is_active=True,
            activation_token_hash=hashlib.sha256(token.encode()).hexdigest(),
            activation_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
    )
    db.commit()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    try:
        yield TestClient(app), db, token
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_owner_activation_endpoint_is_single_use(activation_api_context) -> None:
    client, _db, token = activation_api_context
    payload = {
        "activation_token": token,
        "new_password": "a-secure-owner-password",
    }

    first = client.post("/api/admin/auth/activate-owner", json=payload)
    replay = client.post("/api/admin/auth/activate-owner", json=payload)

    assert first.status_code == 200
    assert first.json()["access_token"]
    assert replay.status_code == 400
    assert "invalid or expired" in replay.json()["detail"]
