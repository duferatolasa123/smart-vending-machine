import hashlib
import secrets
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.admins import Admin
from app.models.machines import Machine
from app.models.machine_admin_assignments import MachineAdminAssignment
from app.models.machine_ownerships import MachineOwnership
from app.models.roles import Role, admin_roles
from app.schemas.machine import (
    CompanyAdminResponse,
    CompanyAvailableMachineResponse,
    CompanyMachineStatusResponse,
    MachineCredentialResponse,
)
from app.security.dependencies import (
    assert_company_machine_control_allowed,
    require_company_admin,
    require_company_viewer,
)
from app.schemas.admin import CompanyAdminCreate
from app.security.password import hash_password
from app.services.machine_connectivity_service import mark_stale_machines_offline


router = APIRouter(
    prefix="/api/company",
    tags=["Company Status"],
)

COMPANY_ASSIGNABLE_LIFECYCLES = {"PREPARING", "AVAILABLE", "ORDERED", "PAYMENT_PENDING"}
MACHINE_ADMIN_PERMISSIONS = [
    "machine:read", "catalog:read", "catalog:write",
    "inventory:read", "inventory:write", "orders:read",
]


@router.get("/available-machines", response_model=list[CompanyAvailableMachineResponse])
def list_available_machines(
    db: Session = Depends(get_db),
    _current_admin: Admin = Depends(require_company_admin),
) -> list[CompanyAvailableMachineResponse]:
    """List active company-controlled machines available for delegation."""

    machines = db.scalars(
        select(Machine)
        .where(
            Machine.is_active.is_(True),
            Machine.lifecycle_status.in_(COMPANY_ASSIGNABLE_LIFECYCLES),
            ~Machine.ownerships.any(
                MachineOwnership.status.in_(("PENDING", "ACTIVE", "TRANSFER_PENDING"))
            ),
            ~Machine.admin_assignments.any(
                MachineAdminAssignment.status.in_(("INVITED", "ACTIVE"))
            ),
        )
        .order_by(Machine.name.asc())
    ).all()
    return [CompanyAvailableMachineResponse.model_validate(machine) for machine in machines]


@router.get("/admins", response_model=list[CompanyAdminResponse])
def list_company_admins(
    db: Session = Depends(get_db),
    _current_admin: Admin = Depends(require_company_admin),
) -> list[CompanyAdminResponse]:
    """List delegated machine administrators created for the company."""

    rows = db.execute(
        select(Admin, MachineAdminAssignment, Machine)
        .join(admin_roles, admin_roles.c.admin_id == Admin.id)
        .join(Role, Role.id == admin_roles.c.role_id)
        .join(MachineAdminAssignment, MachineAdminAssignment.admin_id == Admin.id, isouter=True)
        .join(Machine, Machine.id == MachineAdminAssignment.machine_id, isouter=True)
        .where(Role.code == "MACHINE_ADMIN")
        .order_by(Admin.created_at.desc())
    ).all()
    return [CompanyAdminResponse(
        id=admin.id,
        full_name=admin.full_name,
        email=admin.email,
        is_active=admin.is_active,
        machine_id=assignment.machine_id if assignment else None,
        machine_name=machine.name if machine else None,
        assignment_status=assignment.status if assignment else None,
        created_at=admin.created_at,
        updated_at=admin.updated_at,
    ) for admin, assignment, machine in rows]


@router.post("/admins", response_model=CompanyAdminResponse, status_code=status.HTTP_201_CREATED)
def create_company_admin(
    admin_data: CompanyAdminCreate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(require_company_admin),
) -> CompanyAdminResponse:
    """Create a machine-admin account and activate its machine assignment."""

    machine = db.get(Machine, admin_data.machine_id)
    if machine is None or not machine.is_active or machine.lifecycle_status not in COMPANY_ASSIGNABLE_LIFECYCLES:
        raise HTTPException(status_code=400, detail="That machine is not available for assignment.")
    if db.scalar(select(MachineOwnership.id).where(
        MachineOwnership.machine_id == machine.id,
        MachineOwnership.status.in_(("PENDING", "ACTIVE", "TRANSFER_PENDING")),
    )) is not None or db.scalar(select(MachineAdminAssignment.id).where(
        MachineAdminAssignment.machine_id == machine.id,
        MachineAdminAssignment.status.in_(("INVITED", "ACTIVE")),
    )) is not None:
        raise HTTPException(status_code=409, detail="That machine is already assigned or owned.")
    email = str(admin_data.email).strip().lower()
    if db.scalar(select(Admin.id).where(Admin.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    role = db.scalar(select(Role).where(Role.code == "MACHINE_ADMIN"))
    if role is None:
        role = Role(code="MACHINE_ADMIN", name="Machine Administrator", description="Delegated control of assigned machines.", is_system=True)
        db.add(role)
        db.flush()
    now = datetime.now(timezone.utc)
    new_admin = Admin(
        full_name=admin_data.full_name,
        email=email,
        password_hash=hash_password(admin_data.password.get_secret_value()),
        password_set_at=now,
        is_active=True,
        roles=[role],
    )
    db.add(new_admin)
    db.flush()
    assignment = MachineAdminAssignment(
        machine_id=machine.id,
        admin_id=new_admin.id,
        assigned_by_admin_id=current_admin.id,
        status="ACTIVE",
        permissions=MACHINE_ADMIN_PERMISSIONS,
        invited_at=now,
        accepted_at=now,
    )
    db.add(assignment)
    try:
        db.commit()
        db.refresh(new_admin)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="The account or machine assignment already exists.")
    return CompanyAdminResponse(
        id=new_admin.id,
        full_name=new_admin.full_name,
        email=new_admin.email,
        is_active=new_admin.is_active,
        machine_id=machine.id,
        machine_name=machine.name,
        assignment_status=assignment.status,
        created_at=new_admin.created_at,
        updated_at=new_admin.updated_at,
    )


@router.get(
    "/machines",
    response_model=list[CompanyMachineStatusResponse],
)
def list_company_machine_status(
    db: Session = Depends(get_db),
    _current_admin: Admin = Depends(require_company_viewer),
) -> list[CompanyMachineStatusResponse]:
    """List technical status without exposing owner business data."""

    machines = db.scalars(
        select(Machine)
        .where(Machine.is_active.is_(True))
        .order_by(Machine.name.asc())
    ).all()
    if mark_stale_machines_offline(db, machines):
        db.commit()
    return [CompanyMachineStatusResponse.model_validate(machine) for machine in machines]


@router.get(
    "/machines/{machine_id}/status",
    response_model=CompanyMachineStatusResponse,
)
def get_company_machine_status(
    machine_id: UUID,
    db: Session = Depends(get_db),
    _current_admin: Admin = Depends(require_company_viewer),
) -> CompanyMachineStatusResponse:
    """Return technical status for one machine, including sold machines."""

    machine = db.scalar(
        select(Machine).where(
            Machine.id == machine_id,
            Machine.is_active.is_(True),
        )
    )
    if machine is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Machine not found.",
        )
    if mark_stale_machines_offline(db, [machine]):
        db.commit()
    return CompanyMachineStatusResponse.model_validate(machine)


@router.post(
    "/machines/{machine_id}/credentials",
    response_model=MachineCredentialResponse,
)
def provision_machine_credentials(
    machine_id: UUID,
    db: Session = Depends(get_db),
    _current_admin: Admin = Depends(require_company_admin),
) -> MachineCredentialResponse:
    """Provision a new one-time machine credential before deployment."""

    machine = db.get(Machine, machine_id)
    if machine is None:
        raise HTTPException(status_code=404, detail="Machine not found.")
    assert_company_machine_control_allowed(machine)

    machine_token = secrets.token_urlsafe(48)
    machine.machine_token_hash = hashlib.sha256(
        machine_token.encode("utf-8")
    ).hexdigest()
    db.commit()
    return MachineCredentialResponse(
        machine_id=machine.id,
        machine_token=machine_token,
    )
