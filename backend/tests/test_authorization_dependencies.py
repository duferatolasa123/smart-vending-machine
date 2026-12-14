from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.security.dependencies import (
    assert_company_machine_control_allowed,
    require_company_admin,
    require_company_viewer,
    require_roles,
)


def admin_with_roles(*codes: str) -> SimpleNamespace:
    return SimpleNamespace(
        roles=[SimpleNamespace(code=code) for code in codes],
    )


def test_require_roles_accepts_matching_role() -> None:
    checker = require_roles("ADMIN")
    admin = admin_with_roles("ADMIN")

    assert checker(admin) is admin


def test_require_roles_rejects_non_matching_role() -> None:
    checker = require_roles("ADMIN")

    with pytest.raises(HTTPException) as error:
        checker(admin_with_roles("VIEWER"))

    assert error.value.status_code == 403


def test_company_admin_allows_current_company_admin_roles() -> None:
    assert (
        require_company_admin(admin_with_roles("SUPER_ADMIN"))
        .roles[0]
        .code
        == "SUPER_ADMIN"
    )
    assert (
        require_company_admin(admin_with_roles("ADMIN"))
        .roles[0]
        .code
        == "ADMIN"
    )


def test_company_admin_rejects_read_only_role() -> None:
    with pytest.raises(HTTPException) as error:
        require_company_admin(admin_with_roles("VIEWER"))

    assert error.value.status_code == 403


def test_company_machine_control_rejects_sold_machine() -> None:
    machine = SimpleNamespace(lifecycle_status="SOLD")

    with pytest.raises(HTTPException) as error:
        assert_company_machine_control_allowed(machine)

    assert error.value.status_code == 403


def test_company_machine_control_allows_pre_sale_machine() -> None:
    machine = SimpleNamespace(lifecycle_status="AVAILABLE")

    assert assert_company_machine_control_allowed(machine) is machine


def test_company_viewer_allows_read_only_company_role() -> None:
    admin = admin_with_roles("COMPANY_VIEWER")

    assert require_company_viewer(admin) is admin


def test_company_viewer_rejects_owner_without_company_role() -> None:
    with pytest.raises(HTTPException) as error:
        require_company_viewer(admin_with_roles("MACHINE_OWNER"))

    assert error.value.status_code == 403
