from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models.admins import Admin
from app.models.machines import Machine
from app.models.roles import Role
from app.security.dependencies import get_current_admin
from app.security.password import hash_password


@pytest.fixture()
def company_status_context() -> Generator[tuple[TestClient, Machine], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = Session(engine)
    viewer_role = Role(
        code="COMPANY_VIEWER",
        name="Company Viewer",
        is_system=True,
    )
    viewer = Admin(
        full_name="Company Viewer",
        email="viewer@example.com",
        password_hash=hash_password("viewer-password"),
        is_active=True,
        roles=[viewer_role],
    )
    machine = Machine(
        machine_code="COMPANY-STATUS-01",
        name="Sold status machine",
        serial_number="SERIAL-STATUS-01",
        status="online",
        lifecycle_status="ACTIVE_OWNER_CONTROL",
        firmware_version="1.2.3",
        is_active=True,
    )
    db.add_all([viewer, machine])
    db.commit()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_admin] = lambda: viewer
    try:
        yield TestClient(app), machine
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_company_viewer_can_read_sold_machine_technical_status(
    company_status_context,
) -> None:
    client, machine = company_status_context

    response = client.get(f"/api/company/machines/{machine.id}/status")

    assert response.status_code == 200
    assert response.json()["machine_code"] == "COMPANY-STATUS-01"
    assert response.json()["lifecycle_status"] == "ACTIVE_OWNER_CONTROL"
    assert "serial_number" not in response.json()


def test_company_viewer_cannot_register_or_control_machines(
    company_status_context,
) -> None:
    client, _machine = company_status_context

    response = client.post(
        "/api/machines/",
        json={
            "machine_code": "COMPANY-STATUS-02",
            "name": "Unauthorized machine",
        },
    )

    assert response.status_code == 403
