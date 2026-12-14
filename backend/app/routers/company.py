import hashlib
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.admins import Admin
from app.models.machines import Machine
from app.schemas.machine import (
    CompanyMachineStatusResponse,
    MachineCredentialResponse,
)
from app.security.dependencies import (
    assert_company_machine_control_allowed,
    require_company_admin,
    require_company_viewer,
)
from app.services.machine_connectivity_service import mark_stale_machines_offline


router = APIRouter(
    prefix="/api/company",
    tags=["Company Status"],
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
