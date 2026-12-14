from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models.admins import Admin
from app.models.categories import Category
from app.models.machine_admin_assignments import MachineAdminAssignment
from app.models.machine_ownerships import MachineOwnership
from app.models.machines import Machine
from app.models.machine_products import MachineProduct
from app.models.products import Product
from app.models.roles import Role
from app.security.dependencies import get_current_admin
from app.security.password import hash_password


@pytest.fixture()
def owner_api_context() -> Generator[tuple[TestClient, Admin, Admin, Machine, Machine, Session], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = Session(engine)

    owner_role = Role(
        code="MACHINE_OWNER",
        name="Machine Owner",
        is_system=True,
    )
    machine_admin_role = Role(
        code="MACHINE_ADMIN",
        name="Machine Administrator",
        is_system=True,
    )
    owner_one = Admin(
        full_name="Owner One",
        email="owner-one@example.com",
        password_hash=hash_password("owner-one-password"),
        is_active=True,
        roles=[owner_role],
    )
    owner_two = Admin(
        full_name="Owner Two",
        email="owner-two@example.com",
        password_hash=hash_password("owner-two-password"),
        is_active=True,
        roles=[owner_role],
    )
    machine_one = Machine(
        machine_code="API-OWNER-01",
        name="Owner One Machine",
        status="online",
        lifecycle_status="ACTIVE_OWNER_CONTROL",
        is_active=True,
    )
    machine_two = Machine(
        machine_code="API-OWNER-02",
        name="Owner Two Machine",
        status="online",
        lifecycle_status="ACTIVE_OWNER_CONTROL",
        is_active=True,
    )
    category = Category(name="Owner API category", is_active=True)
    db.add_all([machine_admin_role, owner_one, owner_two, machine_one, machine_two, category])
    db.flush()
    product = Product(
        category_id=category.id,
        name="Owner API product",
        sku="OWNER-API-01",
        price=10,
        is_active=True,
    )
    db.add(product)
    db.flush()
    db.add_all([
        MachineProduct(
            machine_id=machine_one.id,
            product_id=product.id,
            price=10,
            is_active=True,
        ),
        MachineProduct(
            machine_id=machine_two.id,
            product_id=product.id,
            price=12,
            is_active=True,
        ),
    ])
    db.add_all([
        MachineOwnership(
            machine_id=machine_one.id,
            owner_admin_id=owner_one.id,
            status="ACTIVE",
        ),
        MachineOwnership(
            machine_id=machine_two.id,
            owner_admin_id=owner_two.id,
            status="ACTIVE",
        ),
    ])
    db.commit()

    def override_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_admin] = lambda: owner_one
    client = TestClient(app)

    try:
        yield client, owner_one, owner_two, machine_one, machine_two, db
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_owner_machine_list_is_scoped_to_current_owner(
    owner_api_context,
) -> None:
    client, _owner_one, _owner_two, machine_one, machine_two, _db = owner_api_context

    response = client.get("/api/owner/machines")

    assert response.status_code == 200
    assert [machine["id"] for machine in response.json()] == [str(machine_one.id)]
    assert str(machine_two.id) not in {machine["id"] for machine in response.json()}


def test_owner_cannot_read_another_owners_machine(
    owner_api_context,
) -> None:
    client, _owner_one, _owner_two, _machine_one, machine_two, _db = owner_api_context

    response = client.get(f"/api/owner/machines/{machine_two.id}")

    assert response.status_code == 403


def test_machine_admin_can_read_only_assigned_machine(
    owner_api_context,
) -> None:
    client, owner_one, _owner_two, machine_one, machine_two, db = owner_api_context
    admin_role = db.query(Role).filter(Role.code == "MACHINE_ADMIN").one()
    machine_admin = Admin(
        full_name="Assigned Admin",
        email="assigned@example.com",
        password_hash=hash_password("assigned-password"),
        is_active=True,
        roles=[admin_role],
    )
    db.add(machine_admin)
    db.flush()
    db.add(
        MachineAdminAssignment(
            machine_id=machine_two.id,
            admin_id=machine_admin.id,
            assigned_by_admin_id=owner_one.id,
            status="ACTIVE",
            permissions=["machine:read"],
        )
    )
    db.commit()

    app.dependency_overrides[get_current_admin] = lambda: machine_admin
    assigned_response = client.get(f"/api/owner/machines/{machine_two.id}")
    unrelated_response = client.get(f"/api/owner/machines/{machine_one.id}")

    assert assigned_response.status_code == 200
    assert unrelated_response.status_code == 403


def test_owner_can_edit_only_their_machine_catalog(
    owner_api_context,
) -> None:
    client, _owner_one, _owner_two, machine_one, machine_two, db = owner_api_context
    product = db.query(Product).filter(Product.sku == "OWNER-API-01").one()

    own_response = client.patch(
        f"/api/owner/machines/{machine_one.id}/catalog/{product.id}",
        json={"price": "15.50"},
    )
    cross_owner_response = client.patch(
        f"/api/owner/machines/{machine_two.id}/catalog/{product.id}",
        json={"price": "99.00"},
    )

    assert own_response.status_code == 200
    assert own_response.json()["price"] == "15.50"
    assert cross_owner_response.status_code == 403


def test_machine_admin_catalog_write_requires_catalog_permission(
    owner_api_context,
) -> None:
    client, owner_one, _owner_two, _machine_one, machine_two, db = owner_api_context
    admin_role = db.query(Role).filter(Role.code == "MACHINE_ADMIN").one()
    product = db.query(Product).filter(Product.sku == "OWNER-API-01").one()
    machine_admin = Admin(
        full_name="Catalog Operator",
        email="catalog-operator@example.com",
        password_hash=hash_password("catalog-password"),
        is_active=True,
        roles=[admin_role],
    )
    db.add(machine_admin)
    db.flush()
    db.add(
        MachineAdminAssignment(
            machine_id=machine_two.id,
            admin_id=machine_admin.id,
            assigned_by_admin_id=owner_one.id,
            status="ACTIVE",
            permissions=["machine:read", "catalog:write"],
        )
    )
    db.commit()
    app.dependency_overrides[get_current_admin] = lambda: machine_admin

    response = client.patch(
        f"/api/owner/machines/{machine_two.id}/catalog/{product.id}",
        json={"price": "18.00"},
    )

    assert response.status_code == 200
    assert response.json()["price"] == "18.00"


def test_machine_admin_machine_list_exposes_only_active_assignments(
    owner_api_context,
) -> None:
    client, owner_one, _owner_two, machine_one, machine_two, db = owner_api_context
    admin_role = db.query(Role).filter(Role.code == "MACHINE_ADMIN").one()
    machine_admin = Admin(
        full_name="Scoped Operator",
        email="scoped-operator@example.com",
        password_hash=hash_password("scoped-password"),
        is_active=True,
        roles=[admin_role],
    )
    db.add(machine_admin)
    db.flush()
    db.add(
        MachineAdminAssignment(
            machine_id=machine_two.id,
            admin_id=machine_admin.id,
            assigned_by_admin_id=owner_one.id,
            status="ACTIVE",
            permissions=["machine:read", "catalog:read"],
        )
    )
    db.commit()
    app.dependency_overrides[get_current_admin] = lambda: machine_admin

    response = client.get("/api/machine-admin/machines")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [str(machine_two.id)]
    assert response.json()[0]["permissions"] == ["machine:read", "catalog:read"]
    assert str(machine_one.id) not in {item["id"] for item in response.json()}


def test_owner_transfer_revokes_previous_owner_access(owner_api_context) -> None:
    client, _owner_one, _owner_two, machine_one, _machine_two, db = owner_api_context

    response = client.post(
        f"/api/owner/machines/{machine_one.id}/transfer",
        json={
            "owner_name": "Transferred Owner",
            "owner_email": "transferred-owner@example.com",
        },
    )

    assert response.status_code == 200
    assert response.json()["owner_email"] == "transferred-owner@example.com"
    assert response.json()["activation_token"]

    previous_owner_response = client.get(f"/api/owner/machines/{machine_one.id}")
    assert previous_owner_response.status_code == 403
    assert db.query(MachineOwnership).filter(
        MachineOwnership.machine_id == machine_one.id,
        MachineOwnership.status == "ACTIVE",
    ).one().owner_admin_id != _owner_one.id
