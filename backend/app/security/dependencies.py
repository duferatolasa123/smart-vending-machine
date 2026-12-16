
from collections.abc import Callable
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.admins import Admin
from app.models.machine_admin_assignments import MachineAdminAssignment
from app.models.machine_ownerships import MachineOwnership
from app.models.machines import Machine
from app.security.token import decode_access_token


COMPANY_MANAGED_MACHINE_LIFECYCLE_STATUSES = {
    "PREPARING",
    "AVAILABLE",
    "ORDERED",
    "PAYMENT_PENDING",
}


def assert_company_machine_control_allowed(machine: Machine) -> Machine:
    """Prevent company staff from controlling a sold or retired machine."""

    if machine.lifecycle_status not in COMPANY_MANAGED_MACHINE_LIFECYCLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Company staff cannot control a sold or retired machine.",
        )

    return machine


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/admin/auth/login"
)


def get_current_admin(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Admin:
    """Retrieve the administrator associated with the JWT."""

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_access_token(token)
        subject = payload.get("sub")
        if not isinstance(subject, str):
            raise ValueError("Token subject must be a UUID string.")
        admin_id = UUID(subject)

    except (ValueError, InvalidTokenError, KeyError, TypeError):
        raise credentials_exception

    admin = db.scalar(
        select(Admin).where(Admin.id == admin_id)
    )

    if admin is None or not admin.is_active:
        raise credentials_exception

    return admin


def require_roles(*allowed_roles: str):
    """Restrict an endpoint to administrators with specified roles."""

    allowed = {role.upper() for role in allowed_roles}

    def role_checker(
        current_admin: Admin = Depends(get_current_admin),
    ) -> Admin:

        admin_roles = {
            role.code.upper()
            for role in current_admin.roles
        }

        if not admin_roles.intersection(allowed):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )

        return current_admin

    return role_checker


def require_company_admin(
    current_admin: Admin = Depends(get_current_admin),
) -> Admin:
    """Require a current administrator with company-wide admin rights."""

    # Machine-owner and machine-admin authorization will be added with
    # machine-scoped assignments in a later phase.
    allowed = {"SUPER_ADMIN", "ADMIN", "COMPANY_ADMIN"}
    admin_roles = {
        role.code.upper()
        for role in current_admin.roles
    }

    if not admin_roles.intersection(allowed):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have company administrator permission.",
        )

    return current_admin


def require_company_viewer(
    current_admin: Admin = Depends(get_current_admin),
) -> Admin:
    """Require read-only company status access."""

    allowed = {"SUPER_ADMIN", "ADMIN", "COMPANY_ADMIN", "COMPANY_VIEWER"}
    if not _role_codes(current_admin).intersection(allowed):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have company status access.",
        )

    return current_admin


def _role_codes(admin: Admin) -> set[str]:
    """Return normalized role codes for an authenticated principal."""

    return {role.code.upper() for role in admin.roles}


def require_machine_owner(
    machine_id: UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> Machine:
    """Require active ownership of the requested machine."""

    roles = _role_codes(current_admin)
    if not roles.intersection({"MACHINE_OWNER", "OWNER_ADMIN"}):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have machine owner permission.",
        )

    statement = select(Machine).join(MachineOwnership, MachineOwnership.machine_id == Machine.id).where(
        Machine.id == machine_id,
        MachineOwnership.status == "ACTIVE",
    )
    if "OWNER_ADMIN" not in roles:
        statement = statement.where(MachineOwnership.owner_admin_id == current_admin.id)
    machine = db.scalar(statement)

    if machine is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this machine.",
        )

    return machine


def require_machine_admin(
    *required_permissions: str,
) -> Callable[..., Machine]:
    """Build a dependency requiring scoped machine-admin permissions."""

    required = {permission.strip().lower() for permission in required_permissions}

    def machine_admin_checker(
        machine_id: UUID,
        db: Session = Depends(get_db),
        current_admin: Admin = Depends(get_current_admin),
    ) -> Machine:
        if "MACHINE_ADMIN" not in _role_codes(current_admin):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have machine administrator permission.",
            )

        assignment = db.scalar(
            select(MachineAdminAssignment).where(
                MachineAdminAssignment.machine_id == machine_id,
                MachineAdminAssignment.admin_id == current_admin.id,
                MachineAdminAssignment.status == "ACTIVE",
            )
        )

        if assignment is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have an active assignment for this machine.",
            )

        granted = {
            permission.strip().lower()
            for permission in (assignment.permissions or [])
        }

        if not required.issubset(granted):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your machine assignment lacks the required permission.",
            )

        machine = db.scalar(
            select(Machine).where(Machine.id == machine_id)
        )

        if machine is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Machine not found.",
            )

        return machine

    return machine_admin_checker


def require_machine_operator(
    required_permission: str,
) -> Callable[..., Machine]:
    """Allow an owner or delegated admin with one machine permission."""

    required = required_permission.strip().lower()

    def machine_operator_checker(
        machine_id: UUID,
        db: Session = Depends(get_db),
        current_admin: Admin = Depends(get_current_admin),
    ) -> Machine:
        roles = _role_codes(current_admin)

        if "MACHINE_OWNER" in roles or "OWNER_ADMIN" in roles:
            machine = db.scalar(
                select(Machine)
                .join(
                    MachineOwnership,
                    MachineOwnership.machine_id == Machine.id,
                )
                .where(Machine.id == machine_id, MachineOwnership.status == "ACTIVE")
            )
            if "OWNER_ADMIN" not in roles:
                machine = db.scalar(select(Machine).join(MachineOwnership, MachineOwnership.machine_id == Machine.id).where(Machine.id == machine_id, MachineOwnership.owner_admin_id == current_admin.id, MachineOwnership.status == "ACTIVE"))
            if machine is not None:
                return machine

        if "MACHINE_ADMIN" in roles:
            assignment = db.scalar(
                select(MachineAdminAssignment).where(
                    MachineAdminAssignment.machine_id == machine_id,
                    MachineAdminAssignment.admin_id == current_admin.id,
                    MachineAdminAssignment.status == "ACTIVE",
                )
            )
            granted = {
                permission.strip().lower()
                for permission in (
                    assignment.permissions if assignment is not None else []
                )
            }
            if assignment is not None and required in granted:
                machine = db.scalar(
                    select(Machine).where(Machine.id == machine_id)
                )
                if machine is not None:
                    return machine

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have the required permission for this machine.",
        )

    return machine_operator_checker


def require_machine_viewer(
    required_permission: str = "machine:read",
) -> Callable[..., Machine]:
    """Build a dependency for owner or delegated machine read access."""

    required = required_permission.strip().lower()

    def machine_viewer_checker(
        machine_id: UUID,
        db: Session = Depends(get_db),
        current_admin: Admin = Depends(get_current_admin),
    ) -> Machine:
        roles = _role_codes(current_admin)

        if "MACHINE_OWNER" in roles or "OWNER_ADMIN" in roles:
            machine = db.scalar(
                select(Machine)
                .join(
                    MachineOwnership,
                    MachineOwnership.machine_id == Machine.id,
                )
                .where(Machine.id == machine_id, MachineOwnership.status == "ACTIVE")
            )
            if "OWNER_ADMIN" not in roles:
                machine = db.scalar(select(Machine).join(MachineOwnership, MachineOwnership.machine_id == Machine.id).where(Machine.id == machine_id, MachineOwnership.owner_admin_id == current_admin.id, MachineOwnership.status == "ACTIVE"))
            if machine is not None:
                return machine

        if roles.intersection({"MACHINE_ADMIN", "MACHINE_VIEWER"}):
            assignment = db.scalar(
                select(MachineAdminAssignment).where(
                    MachineAdminAssignment.machine_id == machine_id,
                    MachineAdminAssignment.admin_id == current_admin.id,
                    MachineAdminAssignment.status == "ACTIVE",
                )
            )

            granted = {
                permission.strip().lower()
                for permission in (
                    assignment.permissions if assignment is not None else []
                )
            }

            if assignment is not None and required in granted:
                machine = db.scalar(
                    select(Machine).where(Machine.id == machine_id)
                )
                if machine is not None:
                    return machine

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have read access to this machine.",
        )

    return machine_viewer_checker
