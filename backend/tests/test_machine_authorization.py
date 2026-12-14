from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.security.dependencies import (
    require_machine_admin,
    require_machine_owner,
    require_machine_operator,
    require_machine_viewer,
)


def principal(admin_id, *roles: str) -> SimpleNamespace:
    return SimpleNamespace(
        id=admin_id,
        roles=[SimpleNamespace(code=role) for role in roles],
    )


def fake_database(*results: object) -> SimpleNamespace:
    remaining = list(results)

    def scalar(_statement: object) -> object | None:
        return remaining.pop(0) if remaining else None

    return SimpleNamespace(
        scalar=scalar,
    )


def test_machine_owner_requires_active_ownership() -> None:
    machine_id = uuid4()
    owner_id = uuid4()
    machine = SimpleNamespace(id=machine_id)

    result = require_machine_owner(
        machine_id,
        fake_database(machine),
        principal(owner_id, "MACHINE_OWNER"),
    )

    assert result is machine


def test_machine_owner_rejects_company_admin() -> None:
    with pytest.raises(HTTPException) as error:
        require_machine_owner(
            uuid4(),
            fake_database(),
            principal(uuid4(), "ADMIN"),
        )

    assert error.value.status_code == 403


def test_machine_owner_rejects_unassigned_machine() -> None:
    with pytest.raises(HTTPException) as error:
        require_machine_owner(
            uuid4(),
            fake_database(None),
            principal(uuid4(), "MACHINE_OWNER"),
        )

    assert error.value.status_code == 403


def test_machine_admin_requires_active_assignment_and_permission() -> None:
    machine_id = uuid4()
    admin_id = uuid4()
    machine = SimpleNamespace(id=machine_id)
    assignment = SimpleNamespace(permissions=["inventory:read", "inventory:write"])
    checker = require_machine_admin("inventory:write")

    result = checker(
        machine_id,
        fake_database(assignment, machine),
        principal(admin_id, "MACHINE_ADMIN"),
    )

    assert result is machine


def test_machine_admin_rejects_missing_permission() -> None:
    checker = require_machine_admin("inventory:write")
    assignment = SimpleNamespace(permissions=["inventory:read"])

    with pytest.raises(HTTPException) as error:
        checker(
            uuid4(),
            fake_database(assignment),
            principal(uuid4(), "MACHINE_ADMIN"),
        )

    assert error.value.status_code == 403


def test_machine_admin_rejects_company_admin() -> None:
    checker = require_machine_admin("inventory:read")

    with pytest.raises(HTTPException) as error:
        checker(
            uuid4(),
            fake_database(),
            principal(uuid4(), "ADMIN"),
        )

    assert error.value.status_code == 403


def test_machine_operator_allows_admin_with_catalog_write_permission() -> None:
    machine_id = uuid4()
    machine = SimpleNamespace(id=machine_id)
    assignment = SimpleNamespace(permissions=["catalog:write"])

    result = require_machine_operator("catalog:write")(
        machine_id,
        fake_database(assignment, machine),
        principal(uuid4(), "MACHINE_ADMIN"),
    )

    assert result is machine


def test_machine_operator_rejects_admin_without_inventory_write_permission() -> None:
    checker = require_machine_operator("inventory:write")
    assignment = SimpleNamespace(permissions=["inventory:read"])

    with pytest.raises(HTTPException) as error:
        checker(
            uuid4(),
            fake_database(assignment),
            principal(uuid4(), "MACHINE_ADMIN"),
        )

    assert error.value.status_code == 403


def test_machine_viewer_allows_owner_without_assignment() -> None:
    machine_id = uuid4()
    machine = SimpleNamespace(id=machine_id)

    result = require_machine_viewer("machine:read")(
        machine_id,
        fake_database(machine),
        principal(uuid4(), "MACHINE_OWNER"),
    )

    assert result is machine


def test_machine_viewer_allows_assigned_viewer_permission() -> None:
    machine_id = uuid4()
    machine = SimpleNamespace(id=machine_id)
    assignment = SimpleNamespace(permissions=["machine:read"])

    result = require_machine_viewer("machine:read")(
        machine_id,
        fake_database(assignment, machine),
        principal(uuid4(), "MACHINE_VIEWER"),
    )

    assert result is machine


def test_machine_viewer_rejects_company_admin() -> None:
    with pytest.raises(HTTPException) as error:
        require_machine_viewer("machine:read")(
            uuid4(),
            fake_database(),
            principal(uuid4(), "ADMIN"),
        )

    assert error.value.status_code == 403
