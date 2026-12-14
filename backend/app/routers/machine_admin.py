from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.admins import Admin
from app.models.machine_admin_assignments import MachineAdminAssignment
from app.models.machines import Machine
from app.schemas.machine_admin import MachineAdminMachineResponse
from app.security.dependencies import get_current_admin


router = APIRouter(
    prefix="/api/machine-admin",
    tags=["Machine Admin"],
)


@router.get(
    "/machines",
    response_model=list[MachineAdminMachineResponse],
)
def list_assigned_machines(
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[MachineAdminMachineResponse]:
    """List only active machine assignments for the current delegate."""

    rows = db.execute(
        select(Machine, MachineAdminAssignment.permissions)
        .join(
            MachineAdminAssignment,
            MachineAdminAssignment.machine_id == Machine.id,
        )
        .where(
            MachineAdminAssignment.admin_id == current_admin.id,
            MachineAdminAssignment.status == "ACTIVE",
            Machine.is_active.is_(True),
        )
        .order_by(Machine.name.asc())
    ).all()

    return [
        MachineAdminMachineResponse(
            id=machine.id,
            machine_code=machine.machine_code,
            name=machine.name,
            status=machine.status,
            lifecycle_status=machine.lifecycle_status,
            is_active=machine.is_active,
            firmware_version=machine.firmware_version,
            last_seen_at=machine.last_seen_at,
            permissions=permissions or [],
            created_at=machine.created_at,
            updated_at=machine.updated_at,
        )
        for machine, permissions in rows
    ]
