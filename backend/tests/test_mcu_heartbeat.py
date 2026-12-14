import hashlib
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models.machines import Machine


@pytest.fixture()
def heartbeat_context() -> Generator[tuple[TestClient, Machine, str], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = Session(engine)
    token = "heartbeat-machine-token"
    machine = Machine(
        machine_code="HEARTBEAT-01",
        name="Heartbeat machine",
        status="offline",
        lifecycle_status="ACTIVE_OWNER_CONTROL",
        is_active=True,
        machine_token_hash=hashlib.sha256(token.encode()).hexdigest(),
    )
    db.add(machine)
    db.commit()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    try:
        yield TestClient(app), machine, token
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_machine_heartbeat_updates_status_and_firmware(heartbeat_context) -> None:
    client, machine, token = heartbeat_context

    response = client.post(
        f"/api/mcu/{machine.id}/heartbeat",
        headers={"X-Machine-Token": token},
        json={"firmware_version": "2.0.1"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "online"
    assert response.json()["firmware_version"] == "2.0.1"
    assert response.json()["last_seen_at"]


def test_machine_heartbeat_rejects_invalid_token(heartbeat_context) -> None:
    client, machine, _token = heartbeat_context

    response = client.post(
        f"/api/mcu/{machine.id}/heartbeat",
        headers={"X-Machine-Token": "wrong-token"},
        json={},
    )

    assert response.status_code == 401
