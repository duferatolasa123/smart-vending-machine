from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.inventory import Inventory
from app.models.inventory_cells import InventoryCell
from app.models.dispense_jobs import DispenseJob


RACK_ROWS = 3
RACK_COLUMNS = 5
RACK_CAPACITY = RACK_ROWS * RACK_COLUMNS


def active_job_positions(db: Session, inventory: Inventory) -> set[tuple[int, int]]:
    jobs = db.scalars(
        select(DispenseJob).where(
            DispenseJob.machine_slot_id == inventory.machine_slot_id,
            DispenseJob.status == "IN_PROGRESS",
        )
    ).all()
    return {
        (position["row_number"], position["column_number"])
        for job in jobs
        for position in (job.rack_positions or [])
    }


def ensure_rack_cells(db: Session, inventory: Inventory) -> list[InventoryCell]:
    """Ensure the full fixed rack exists; seed legacy quantity row-major once."""
    cells = list(db.scalars(
        select(InventoryCell)
        .where(InventoryCell.inventory_id == inventory.id)
        .order_by(InventoryCell.row_number, InventoryCell.column_number)
    ).all())
    present = {(cell.row_number, cell.column_number) for cell in cells}
    if len(present) < RACK_CAPACITY:
        occupied_count = sum(cell.is_occupied for cell in cells)
        missing = [
            (row, column)
            for row in range(1, RACK_ROWS + 1)
            for column in range(1, RACK_COLUMNS + 1)
            if (row, column) not in present
        ]
        for row, column in missing:
            is_occupied = occupied_count < min(inventory.quantity, RACK_CAPACITY)
            db.add(InventoryCell(
                inventory_id=inventory.id,
                row_number=row,
                column_number=column,
                is_occupied=is_occupied,
            ))
            occupied_count += int(is_occupied)
        db.flush()
        cells = list(db.scalars(
            select(InventoryCell)
            .where(InventoryCell.inventory_id == inventory.id)
            .order_by(InventoryCell.row_number, InventoryCell.column_number)
        ).all())
    return cells


def set_cell_occupancy(
    db: Session,
    inventory: Inventory,
    *,
    row_number: int,
    column_number: int,
    is_occupied: bool,
) -> int:
    cells = ensure_rack_cells(db, inventory)
    cell = next(
        (item for item in cells if item.row_number == row_number and item.column_number == column_number),
        None,
    )
    if cell is None:
        raise HTTPException(status_code=404, detail="Rack cell not found.")
    if cell.is_occupied == is_occupied:
        raise HTTPException(status_code=409, detail="Rack cell already has the requested state.")

    if is_occupied:
        if inventory.quantity >= min(inventory.capacity, RACK_CAPACITY):
            raise HTTPException(status_code=400, detail="The product rack is full (15 items maximum).")
        inventory.quantity += 1
    else:
        if inventory.quantity <= inventory.reserved_quantity:
            raise HTTPException(status_code=409, detail="Reserved items cannot be removed from the rack.")
        if (row_number, column_number) in active_job_positions(db, inventory):
            raise HTTPException(status_code=409, detail="This rack cell is currently assigned to a dispense job.")
        inventory.quantity -= 1
    cell.is_occupied = is_occupied
    return 1 if is_occupied else -1


def apply_quantity_change(db: Session, inventory: Inventory, quantity_changed: int) -> None:
    """Keep aggregate inventory and physical single-item positions in sync."""
    cells = ensure_rack_cells(db, inventory)
    new_quantity = inventory.quantity + quantity_changed
    if new_quantity < inventory.reserved_quantity:
        raise HTTPException(status_code=409, detail="Adjustment would remove reserved items.")
    if new_quantity < 0:
        raise HTTPException(status_code=400, detail="Insufficient stock for this adjustment.")
    if new_quantity > min(inventory.capacity, RACK_CAPACITY):
        raise HTTPException(status_code=400, detail="The product rack capacity is 15 items.")
    if quantity_changed > 0:
        empty = [cell for cell in cells if not cell.is_occupied]
        for cell in empty[:quantity_changed]:
            cell.is_occupied = True
    else:
        active_positions = active_job_positions(db, inventory)
        occupied = [
            cell for cell in reversed(cells)
            if cell.is_occupied and (cell.row_number, cell.column_number) not in active_positions
        ]
        if len(occupied) < abs(quantity_changed):
            raise HTTPException(status_code=409, detail="Adjustment would remove cells assigned to dispense jobs.")
        for cell in occupied[:abs(quantity_changed)]:
            cell.is_occupied = False
    inventory.quantity = new_quantity
