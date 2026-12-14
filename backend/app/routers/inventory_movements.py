
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.admins import Admin
from app.models.inventory_movements import InventoryMovement
from app.models.inventory import Inventory
from app.models.machine_slots import MachineSlot
from app.models.machines import Machine
from app.schemas.inventory_movement import InventoryMovementResponse
from app.security.dependencies import (
    assert_company_machine_control_allowed,
    require_company_admin,
)

router = APIRouter(
    prefix="/api/inventory-movements",
    tags=["Inventory Movements"],
)

@router.get(
    "/",
    response_model=list[InventoryMovementResponse],
)
def get_inventory_movements(
    inventory_id: UUID | None = Query(default=None),
    movement_type: str | None = Query(default=None, min_length=1, max_length=30),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(require_company_admin),
) -> list[InventoryMovementResponse]:
    """Retrieve inventory movement history with optional filters."""

    statement = (
        select(InventoryMovement)
        .join(Inventory, Inventory.id == InventoryMovement.inventory_id)
        .join(MachineSlot, MachineSlot.id == Inventory.machine_slot_id)
        .join(Machine, Machine.id == MachineSlot.machine_id)
        .where(
            Machine.lifecycle_status.in_(
                ("PREPARING", "AVAILABLE", "ORDERED", "PAYMENT_PENDING")
            )
        )
    )

    if inventory_id is not None:
        statement = statement.where(
            InventoryMovement.inventory_id == inventory_id
        )

    if movement_type is not None:
        statement = statement.where(
            InventoryMovement.movement_type == movement_type.strip()
        )

    statement = (
        statement
        .order_by(InventoryMovement.created_at.desc())
        .offset(offset)
        .limit(limit)
    )

    movements = db.scalars(statement).all()

    return [
        InventoryMovementResponse.model_validate(movement)
        for movement in movements
    ]

@router.get(
    "/{movement_id}",
    response_model=InventoryMovementResponse,
)
def get_inventory_movement(
    movement_id: UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(require_company_admin),
) -> InventoryMovementResponse:
    """Retrieve one inventory movement record."""

    movement = db.get(InventoryMovement, movement_id)

    if movement is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory movement not found.",
        )

    inventory = db.get(Inventory, movement.inventory_id)
    slot = db.get(MachineSlot, inventory.machine_slot_id) if inventory else None
    machine = db.get(Machine, slot.machine_id) if slot else None
    if machine is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated machine not found.",
        )
    assert_company_machine_control_allowed(machine)

    return InventoryMovementResponse.model_validate(movement)
