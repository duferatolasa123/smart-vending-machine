import hashlib
import secrets
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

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
    CompanyMachineOwnerRequest,
    CompanyMachineOwnerResponse,
    MachineCredentialResponse,
)
from app.security.dependencies import (
    assert_company_machine_control_allowed,
    require_company_admin,
    require_company_viewer,
)
from app.schemas.admin import CompanyAdminCreate
from app.security.password import hash_password
from app.services.ownership_activation_service import provision_activation_account, OwnershipActivationError
from app.services.owner_activation_email_service import send_owner_activation_email
from app.services.machine_connectivity_service import mark_stale_machines_offline


router = APIRouter(
    prefix="/api/company",
    tags=["Company Status"],
)

MACHINE_ADMIN_PERMISSIONS = [
    "machine:read", "catalog:read", "catalog:write",
    "inventory:read", "inventory:write", "orders:read",
]


def _ensure_machine_owner_role(db: Session, owner: Admin) -> None:
    """Ensure the account can pass the owner-workspace role check."""

    if any(role.code.strip().upper() == "MACHINE_OWNER" for role in owner.roles):
        return

    owner_role = db.scalar(select(Role).where(Role.code == "MACHINE_OWNER"))
    if owner_role is None:
        owner_role = Role(
            code="MACHINE_OWNER",
            name="Machine Owner",
            description="Controls machines assigned through ownership.",
            is_system=True,
        )
        db.add(owner_role)
        db.flush()

    owner.roles.append(owner_role)
    db.flush()
    if not any(role.code.strip().upper() == "MACHINE_OWNER" for role in owner.roles):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not confirm the MACHINE_OWNER role for this account.",
        )


@router.get("/available-machines", response_model=list[CompanyAvailableMachineResponse])
def list_available_machines(
    db: Session = Depends(get_db),
    _current_admin: Admin = Depends(require_company_admin),
) -> list[CompanyAvailableMachineResponse]:
    """List active machines that are not owned or delegated to an operator."""

    machines = db.scalars(
        select(Machine)
        .where(
            Machine.is_active.is_(True),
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
    if machine is None or not machine.is_active:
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


@router.get("/ownership", response_model=list[CompanyMachineOwnerResponse])
def list_machine_ownership(
    db: Session = Depends(get_db),
    _current_admin: Admin = Depends(require_company_admin),
) -> list[CompanyMachineOwnerResponse]:
    machines = db.scalars(select(Machine).where(Machine.is_active.is_(True)).order_by(Machine.name.asc())).all()
    ownerships = db.scalars(
        select(MachineOwnership)
        .options(selectinload(MachineOwnership.owner))
        .where(MachineOwnership.status.in_(("PENDING", "ACTIVE", "TRANSFER_PENDING")))
    ).all()
    by_machine = {ownership.machine_id: ownership for ownership in ownerships}
    return [CompanyMachineOwnerResponse(
        machine_id=machine.id,
        machine_code=machine.machine_code,
        machine_name=machine.name,
        owner_admin_id=by_machine[machine.id].owner_admin_id if machine.id in by_machine else None,
        owner_name=by_machine[machine.id].owner.full_name if machine.id in by_machine else None,
        owner_email=by_machine[machine.id].owner.email if machine.id in by_machine else None,
        ownership_status=by_machine[machine.id].status if machine.id in by_machine else "AVAILABLE",
        created_at=machine.created_at,
        updated_at=machine.updated_at,
    ) for machine in machines]


@router.post("/machines/{machine_id}/owner", response_model=CompanyMachineOwnerResponse)
def assign_machine_owner(
    machine_id: UUID,
    owner_data: CompanyMachineOwnerRequest,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(require_company_admin),
) -> CompanyMachineOwnerResponse:
    machine = db.get(Machine, machine_id)
    if machine is None or not machine.is_active:
        raise HTTPException(status_code=404, detail="Machine not found.")
    existing = db.scalar(select(MachineOwnership).where(
        MachineOwnership.machine_id == machine.id,
        MachineOwnership.status.in_(("PENDING", "ACTIVE", "TRANSFER_PENDING")),
    ))
    email = owner_data.owner_email.strip().lower()

    # Allow the company workspace to repair/confirm role access for the same
    # active owner without unassigning and recreating machine ownership.
    if existing is not None:
        if existing.status != "ACTIVE":
            raise HTTPException(status_code=409, detail="This machine already has an owner.")
        existing_owner = db.get(Admin, existing.owner_admin_id)
        if existing_owner is None:
            raise HTTPException(status_code=409, detail="The assigned owner account was not found.")
        if existing_owner.email.strip().lower() != email:
            raise HTTPException(status_code=409, detail="This machine already has a different owner.")
        if not existing_owner.is_active:
            raise HTTPException(status_code=409, detail="The owner account is inactive.")

        try:
            _ensure_machine_owner_role(db, existing_owner)
            db.commit()
            db.refresh(existing)
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(status_code=409, detail="Owner workspace access could not be confirmed.") from exc

        return CompanyMachineOwnerResponse(
            machine_id=machine.id,
            machine_code=machine.machine_code,
            machine_name=machine.name,
            owner_admin_id=existing_owner.id,
            owner_name=existing_owner.full_name,
            owner_email=existing_owner.email,
            ownership_status=existing.status,
            activation_token=None,
            created_at=machine.created_at,
            updated_at=machine.updated_at,
        )

    owner = db.scalar(select(Admin).where(Admin.email == email))
    activation_token = None
    if owner is None:
        try:
            owner, activation_token = provision_activation_account(
                db,
                full_name=owner_data.owner_name,
                email=email,
                role_code="MACHINE_OWNER",
                role_name="Machine Owner",
                role_description="Controls machines assigned through ownership.",
            )
        except OwnershipActivationError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not owner.is_active:
        raise HTTPException(status_code=409, detail="The owner account is inactive.")
    _ensure_machine_owner_role(db, owner)
    ownership = MachineOwnership(
        machine_id=machine.id,
        owner_admin_id=owner.id,
        status="ACTIVE",
        effective_at=datetime.now(timezone.utc),
    )
    db.add(ownership)
    machine.lifecycle_status = "ACTIVE_OWNER_CONTROL"
    try:
        db.commit()
        db.refresh(ownership)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="The machine owner could not be assigned.") from exc
    if activation_token:
        try:
            if send_owner_activation_email(recipient_email=owner.email, recipient_name=owner.full_name, activation_token=activation_token):
                activation_token = None
        except Exception:
            pass
    return CompanyMachineOwnerResponse(
        machine_id=machine.id,
        machine_code=machine.machine_code,
        machine_name=machine.name,
        owner_admin_id=owner.id,
        owner_name=owner.full_name,
        owner_email=owner.email,
        ownership_status=ownership.status,
        activation_token=activation_token,
        created_at=machine.created_at,
        updated_at=machine.updated_at,
    )


@router.delete("/machines/{machine_id}/owner", response_model=CompanyMachineOwnerResponse)
def unassign_machine_owner(
    machine_id: UUID,
    db: Session = Depends(get_db),
    _current_admin: Admin = Depends(require_company_admin),
) -> CompanyMachineOwnerResponse:
    machine = db.get(Machine, machine_id)
    ownership = db.scalar(select(MachineOwnership).where(
        MachineOwnership.machine_id == machine_id,
        MachineOwnership.status.in_(("PENDING", "ACTIVE", "TRANSFER_PENDING")),
    ))
    if machine is None or ownership is None:
        raise HTTPException(status_code=404, detail="Active machine ownership not found.")
    owner = db.get(Admin, ownership.owner_admin_id)
    ownership.status = "ENDED"
    ownership.ended_at = datetime.now(timezone.utc)
    machine.lifecycle_status = "AVAILABLE"
    assignments = db.scalars(select(MachineAdminAssignment).where(
        MachineAdminAssignment.machine_id == machine.id,
        MachineAdminAssignment.status.in_(("INVITED", "ACTIVE")),
    )).all()
    for assignment in assignments:
        assignment.status = "REVOKED"
        assignment.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return CompanyMachineOwnerResponse(
        machine_id=machine.id,
        machine_code=machine.machine_code,
        machine_name=machine.name,
        owner_admin_id=owner.id if owner else None,
        owner_name=owner.full_name if owner else None,
        owner_email=owner.email if owner else None,
        ownership_status="AVAILABLE",
        created_at=machine.created_at,
        updated_at=machine.updated_at,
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
