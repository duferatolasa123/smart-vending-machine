from __future__ import annotations

import hashlib
import hmac
import math
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.dispense_jobs import DispenseJob
from app.models.inventory import Inventory
from app.models.inventory_cells import InventoryCell
from app.models.inventory_movements import InventoryMovement
from app.models.machine_events import MachineEvent
from app.models.machine_slots import MachineSlot
from app.models.machines import Machine
from app.models.order_items import OrderItem
from app.models.orders import Order
from app.schemas.dispense_job import DispenseJobResponse
from app.schemas.machine import MachineHeartbeat
from app.schemas.mcu import (
    McuDispenseCommand,
    McuDispenseProgress,
    McuDispenseResult,
    McuHeartbeatResponse,
)
from app.services.inventory_rack import ensure_rack_cells
from app.services.dispense_timeout_service import (
    confirmation_deadline_passed,
    expire_paid_order,
    order_confirmation_deadline,
    reconcile_terminal_order,
)

router = APIRouter(prefix="/api/mcu", tags=["MCU"])


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _authenticate(machine: Machine, token: str | None) -> None:
    configured_hash = (machine.machine_token_hash or "").strip()
    if not configured_hash:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Machine credentials are not provisioned.",
        )
    if not token or not hmac.compare_digest(
        hashlib.sha256(token.encode()).hexdigest(),
        configured_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid MCU token.",
        )


def _machine_or_404(db: Session, machine_id: UUID) -> Machine:
    machine = db.scalar(select(Machine).where(Machine.id == machine_id))
    if machine is None:
        raise HTTPException(status_code=404, detail="Machine not found.")
    if not machine.is_active or machine.status != "online":
        raise HTTPException(status_code=409, detail="Machine is not online.")
    return machine


def _machine_for_heartbeat(db: Session, machine_id: UUID) -> Machine:
    machine = db.scalar(select(Machine).where(Machine.id == machine_id))
    if machine is None:
        raise HTTPException(status_code=404, detail="Machine not found.")
    if not machine.is_active:
        raise HTTPException(status_code=409, detail="Machine is inactive.")
    return machine


def _record_machine_event(
    db: Session,
    *,
    machine_id: UUID,
    severity: str,
    event_code: str,
    message: str,
    event_data: dict[str, object],
    event_type: str = "DISPENSE_COMMAND",
    occurred_at: datetime | None = None,
) -> None:
    db.add(
        MachineEvent(
            machine_id=machine_id,
            event_type=event_type,
            severity=severity,
            event_code=event_code,
            message=message,
            event_data=event_data,
            occurred_at=occurred_at or _utc_now(),
        )
    )


@router.post(
    "/{machine_id}/heartbeat",
    response_model=McuHeartbeatResponse,
)
def report_machine_heartbeat(
    machine_id: UUID,
    heartbeat: MachineHeartbeat,
    x_machine_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> McuHeartbeatResponse:
    """Authenticate a machine heartbeat and update its technical status."""

    machine = _machine_for_heartbeat(db, machine_id)
    _authenticate(machine, x_machine_token)
    now = _utc_now()
    machine.status = "online"
    machine.last_seen_at = now
    if heartbeat.firmware_version is not None:
        machine.firmware_version = heartbeat.firmware_version.strip()
    db.commit()
    return McuHeartbeatResponse(
        machine_id=machine.id,
        status=machine.status,
        firmware_version=machine.firmware_version,
        last_seen_at=machine.last_seen_at,
    )


@router.get(
    "/{machine_id}/dispense/next",
    response_model=McuDispenseCommand | None,
)
def claim_next_dispense_job(
    machine_id: UUID,
    x_machine_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> McuDispenseCommand | None:
    """Atomically claim the next paid dispense job for an MCU."""
    machine = _machine_or_404(db, machine_id)
    _authenticate(machine, x_machine_token)
    machine = db.scalar(
        select(Machine).where(Machine.id == machine_id).with_for_update()
    ) or machine
    if machine.operational_status == "OUT_OF_SERVICE":
        return None
    candidate = db.scalar(
        select(DispenseJob)
        .where(
            DispenseJob.machine_id == machine_id,
            DispenseJob.status == "QUEUED",
        )
        .order_by(DispenseJob.created_at)
        .limit(1)
    )
    if candidate is None:
        return None
    order = db.scalar(select(Order).where(Order.id == candidate.order_id).with_for_update())
    if order is None or order.status != "PAID" or order.paid_at is None:
        return None
    now = _utc_now()
    if confirmation_deadline_passed(order, now):
        expire_paid_order(db, order.id, now)
        db.commit()
        return None
    deadline = order_confirmation_deadline(order)
    remaining_seconds = math.floor((deadline - now).total_seconds()) if deadline else 0
    if remaining_seconds < 1:
        expire_paid_order(db, order.id, now)
        db.commit()
        return None
    remaining_seconds = min(60, remaining_seconds)
    job = db.scalar(
        select(DispenseJob)
        .where(
            DispenseJob.id == candidate.id,
            DispenseJob.machine_id == machine_id,
            DispenseJob.status == "QUEUED",
        )
        .with_for_update(skip_locked=True)
    )
    if job is None:
        return None
    slot = db.get(MachineSlot, job.machine_slot_id)
    item = db.get(OrderItem, job.order_item_id)
    if slot is None or item is None:
        job.status = "FAILED"
        job.error_code = "MACHINE_CONFIGURATION"
        job.error_message = "Dispense job has invalid machine-slot configuration."
        job.completed_at = _utc_now()
        db.commit()
        reconcile_terminal_order(db, job.order_id)
        db.commit()
        raise HTTPException(status_code=409, detail=job.error_message)
    inventory = db.scalar(select(Inventory).where(Inventory.machine_slot_id == slot.id))
    if inventory is None or item.quantity > 15:
        job.status = "FAILED"
        job.error_code = "RACK_CONFIGURATION"
        job.error_message = "Product rack is missing or the requested quantity exceeds its 15-cell capacity."
        job.completed_at = _utc_now()
        db.commit()
        reconcile_terminal_order(db, job.order_id)
        db.commit()
        raise HTTPException(status_code=409, detail=job.error_message)
    cells = ensure_rack_cells(db, inventory)
    active_jobs = db.scalars(
        select(DispenseJob).where(
            DispenseJob.machine_id == machine_id,
            DispenseJob.machine_slot_id == slot.id,
            DispenseJob.status == "IN_PROGRESS",
            DispenseJob.id != job.id,
        )
    ).all()
    occupied_by_active = {
        (position["row_number"], position["column_number"])
        for active_job in active_jobs
        for position in (active_job.rack_positions or [])
    }
    available_cells = [
        cell for cell in cells
        if cell.is_occupied and (cell.row_number, cell.column_number) not in occupied_by_active
    ]
    if len(available_cells) < item.quantity:
        raise HTTPException(status_code=409, detail="Not enough occupied rack cells remain for this dispense job.")
    chosen_cells = available_cells[:item.quantity]
    job.rack_positions = [
        {"row_number": cell.row_number, "column_number": cell.column_number}
        for cell in chosen_cells
    ]
    job.status = "IN_PROGRESS"
    job.attempt_count += 1
    job.started_at = _utc_now()
    _record_machine_event(
        db,
        machine_id=machine_id,
        severity="INFO",
        event_code="DISPENSE_COMMAND_ISSUED",
        message="Dispense command issued to machine controller.",
        event_data={
            "job_id": str(job.id),
            "command_id": job.command_id,
            "attempt_count": job.attempt_count,
        },
        occurred_at=job.started_at,
    )
    db.commit()
    return McuDispenseCommand(
        job_id=job.id,
        command_id=job.command_id,
        machine_slot_id=slot.id,
        slot_code=slot.slot_code,
        quantity=item.quantity,
        rack_positions=job.rack_positions,
        gantry_profile="XY_GRAB_RELEASE_V1",
        x_position_mm=slot.x_position_mm,
        y_position_mm=slot.y_position_mm,
        pickup_height_mm=slot.pickup_height_mm,
        sensor_timeout_seconds=remaining_seconds,
    )


@router.post(
    "/{machine_id}/dispense/{job_id}/progress",
    response_model=DispenseJobResponse,
)
def report_dispense_progress(
    machine_id: UUID,
    job_id: UUID,
    progress: McuDispenseProgress,
    x_machine_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> DispenseJobResponse:
    """Persist a single sensor-confirmed pick before the next cell is selected."""
    machine = _machine_or_404(db, machine_id)
    _authenticate(machine, x_machine_token)
    order_id = db.scalar(
        select(DispenseJob.order_id).where(
            DispenseJob.id == job_id,
            DispenseJob.machine_id == machine_id,
        )
    )
    if order_id is None:
        raise HTTPException(status_code=404, detail="Dispense job not found.")
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found for dispense job.")
    job = db.scalar(
        select(DispenseJob).where(
            DispenseJob.id == job_id,
            DispenseJob.machine_id == machine_id,
        ).with_for_update()
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Dispense job not found.")
    if job.command_id != progress.command_id:
        raise HTTPException(status_code=409, detail="Command ID does not match the job.")
    if job.status in {"COMPLETED", "FAILED"}:
        return DispenseJobResponse.model_validate(job)
    if job.status != "IN_PROGRESS":
        raise HTTPException(status_code=409, detail="Dispense job is not in progress.")
    now = _utc_now()
    if order is None or order.status != "PAID":
        raise HTTPException(status_code=409, detail="The paid order is no longer eligible for dispensing.")
    if confirmation_deadline_passed(order, now):
        expire_paid_order(db, order.id, now)
        db.commit()
        db.refresh(job)
        raise HTTPException(status_code=409, detail="The one-minute delivery confirmation deadline has expired.")
    assigned = job.rack_positions or []
    delivered = list(job.delivered_positions or [])
    if progress.total != len(assigned) or progress.delivered > progress.total:
        raise HTTPException(status_code=409, detail="Dispense progress does not match the assigned cell count.")
    position = {"row_number": progress.row_number, "column_number": progress.column_number}
    already = next((index for index, value in enumerate(delivered) if value == position), None)
    if already is not None:
        if already == progress.delivered - 1 and progress.delivered <= len(delivered):
            return DispenseJobResponse.model_validate(job)
        raise HTTPException(status_code=409, detail="Rack cell progress was replayed with an inconsistent sequence number.")
    next_index = len(delivered)
    if progress.delivered != next_index + 1 or next_index >= len(assigned):
        raise HTTPException(status_code=409, detail="Confirmed rack cells must arrive one at a time in command order.")
    expected = {"row_number": assigned[next_index]["row_number"], "column_number": assigned[next_index]["column_number"]}
    if position != expected:
        raise HTTPException(status_code=409, detail="Confirmed rack cell does not match the next assigned position.")

    inventory = db.scalar(
        select(Inventory).where(Inventory.machine_slot_id == job.machine_slot_id).with_for_update()
    )
    if inventory is None or inventory.quantity <= 0 or inventory.reserved_quantity <= 0:
        raise HTTPException(status_code=409, detail="Reserved inventory is unavailable for this dispense step.")
    cell = db.scalar(
        select(InventoryCell).where(
            InventoryCell.inventory_id == inventory.id,
            InventoryCell.row_number == progress.row_number,
            InventoryCell.column_number == progress.column_number,
        ).with_for_update()
    )
    if cell is None or not cell.is_occupied:
        raise HTTPException(status_code=409, detail="The confirmed rack cell is already empty.")
    cell.is_occupied = False
    inventory.quantity -= 1
    inventory.reserved_quantity -= 1
    db.add(InventoryMovement(
        inventory_id=inventory.id,
        movement_type="MACHINE_DISPENSE",
        quantity_changed=-1,
        row_number=progress.row_number,
        column_number=progress.column_number,
        reference=job.command_id,
        notes="Delivery sensor confirmed this exact rack cell.",
    ))
    delivered.append(position)
    job.delivered_positions = delivered
    job.sensor_event_id = progress.sensor_event_id
    item = db.get(OrderItem, job.order_item_id)
    if item is not None and len(delivered) == item.quantity:
        job.status = "COMPLETED"
        job.sensor_confirmed = True
        job.completed_at = now
    _record_machine_event(
        db,
        machine_id=machine_id,
        severity="INFO",
        event_code="DISPENSE_ITEM_CONFIRMED",
        message=f"Sensor confirmed item {progress.delivered} of {progress.total} from row {progress.row_number}, column {progress.column_number}.",
        event_data={
            "job_id": str(job.id),
            "command_id": job.command_id,
            "delivered": progress.delivered,
            "total": progress.total,
            "row_number": progress.row_number,
            "column_number": progress.column_number,
            "sensor_event_id": progress.sensor_event_id,
        },
        event_type="DISPENSE_PROGRESS",
    )
    if job.status == "COMPLETED":
        reconcile_terminal_order(db, job.order_id, now)
    db.commit()
    db.refresh(job)
    return DispenseJobResponse.model_validate(job)


@router.post(
    "/{machine_id}/dispense/{job_id}/result",
    response_model=DispenseJobResponse,
)
def report_dispense_result(
    machine_id: UUID,
    job_id: UUID,
    result: McuDispenseResult,
    x_machine_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> DispenseJobResponse:
    """Accept a motor result only when the physical sensor confirms delivery."""
    machine = _machine_or_404(db, machine_id)
    _authenticate(machine, x_machine_token)
    order_id = db.scalar(
        select(DispenseJob.order_id).where(
            DispenseJob.id == job_id,
            DispenseJob.machine_id == machine_id,
        )
    )
    if order_id is None:
        raise HTTPException(status_code=404, detail="Dispense job not found.")
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found for dispense job.")
    job = db.scalar(
        select(DispenseJob).where(
            DispenseJob.id == job_id,
            DispenseJob.machine_id == machine_id,
        ).with_for_update()
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Dispense job not found.")
    if job.command_id != result.command_id:
        _record_machine_event(
            db,
            machine_id=machine_id,
            severity="ERROR",
            event_code="DISPENSE_COMMAND_MISMATCH",
            message="Machine returned a result for an unknown command ID.",
            event_data={
                "job_id": str(job.id),
                "expected_command_id": job.command_id,
                "received_command_id": result.command_id,
            },
        )
        db.commit()
        raise HTTPException(status_code=409, detail="Command ID does not match the job.")
    if job.status in {"COMPLETED", "FAILED"}:
        _record_machine_event(
            db,
            machine_id=machine_id,
            severity="WARNING",
            event_code="DISPENSE_RESULT_REPLAY",
            message="Duplicate terminal dispense result ignored.",
            event_data={
                "job_id": str(job.id),
                "command_id": job.command_id,
                "existing_status": job.status,
                "received_status": result.status,
            },
        )
        db.commit()
        return DispenseJobResponse.model_validate(job)
    if job.status != "IN_PROGRESS":
        raise HTTPException(status_code=409, detail="Dispense job is not in progress.")

    received_at = _utc_now()
    if order.status == "PAID" and confirmation_deadline_passed(order, received_at):
        expire_paid_order(db, order.id, received_at)
        db.commit()
        db.refresh(job)
        return DispenseJobResponse.model_validate(job)

    now = received_at
    item = db.get(OrderItem, job.order_item_id)
    inventory = db.scalar(
        select(Inventory).where(Inventory.machine_slot_id == job.machine_slot_id).with_for_update()
    )
    assigned = job.rack_positions or []
    confirmed_before = list(job.delivered_positions or [])
    serial_positions = [
        {"row_number": position.row_number, "column_number": position.column_number}
        for position in result.delivered_positions
    ]
    if serial_positions:
        reported_positions = serial_positions
    elif result.status.strip().upper() == "COMPLETED" and result.sensor_confirmed:
        reported_positions = [
            {"row_number": position["row_number"], "column_number": position["column_number"]}
            for position in assigned
        ]
    else:
        reported_positions = confirmed_before
    assigned_set = {(position["row_number"], position["column_number"]) for position in assigned}
    reported_set = {(position["row_number"], position["column_number"]) for position in reported_positions}
    if len(reported_set) != len(reported_positions) or not reported_set.issubset(assigned_set):
        raise HTTPException(status_code=409, detail="Arduino reported a rack cell outside this dispense command.")
    if serial_positions and result.delivered_quantity is not None and result.delivered_quantity != len(serial_positions):
        raise HTTPException(status_code=409, detail="Arduino delivered quantity does not match its confirmed cell list.")
    if reported_positions[:len(confirmed_before)] != confirmed_before:
        raise HTTPException(status_code=409, detail="Final dispense report conflicts with previously confirmed rack cells.")
    new_positions = reported_positions[len(confirmed_before):]

    job.sensor_confirmed = False
    job.sensor_event_id = result.sensor_event_id
    job.completed_at = now
    cells = db.scalars(
        select(InventoryCell)
        .where(InventoryCell.inventory_id == inventory.id if inventory is not None and new_positions else False)
        .with_for_update()
    ).all()
    cells_by_position = {(cell.row_number, cell.column_number): cell for cell in cells}
    selected = [
        cells_by_position.get((position["row_number"], position["column_number"]))
        for position in new_positions
    ]
    physically_valid = (
        inventory is not None
        and item is not None
        and inventory.quantity >= len(new_positions)
        and all(cell is not None and cell.is_occupied for cell in selected)
    )
    if physically_valid:
        for cell in selected:
            cell.is_occupied = False
        for position in new_positions:
            db.add(InventoryMovement(
                inventory_id=inventory.id,
                movement_type="MACHINE_DISPENSE",
                quantity_changed=-1,
                row_number=position["row_number"],
                column_number=position["column_number"],
                reference=job.command_id,
                notes="Delivery sensor confirmed this exact rack cell.",
            ))
        inventory.quantity -= len(new_positions)
        remaining_reservation = max(0, item.quantity - len(reported_positions))
        inventory.reserved_quantity = max(0, inventory.reserved_quantity - len(new_positions) - remaining_reservation)
    else:
        if inventory is not None and item is not None:
            remaining_reservation = max(0, item.quantity - len(confirmed_before))
            inventory.reserved_quantity = max(0, inventory.reserved_quantity - remaining_reservation)
        job.error_code = "RACK_POSITION_MISMATCH"
        job.error_message = "Reported delivery cells were empty or did not match available inventory."
    job.delivered_positions = reported_positions if physically_valid else confirmed_before

    delivered = physically_valid and item is not None and len(reported_positions) == item.quantity
    if delivered:
        job.status = "COMPLETED"
        job.sensor_confirmed = True
        job.error_code = None
        job.error_message = None
        event_severity = "INFO"
        event_code = "DISPENSE_CONFIRMED"
        event_message = "Product delivery confirmed by sensor."
    else:
        job.status = "FAILED"
        job.error_code = job.error_code or result.error_code or (
            "PARTIAL_DELIVERY" if reported_positions and item is not None and len(reported_positions) < item.quantity
            else "SENSOR_NOT_CONFIRMED"
        )
        job.error_message = job.error_message or result.error_message or (
            f"The delivery sensor confirmed {len(reported_positions)} of {item.quantity} items."
            if item is not None else "The delivery sensor did not confirm the product."
        )
        event_severity = "WARNING"
        event_code = job.error_code
        event_message = job.error_message

    _record_machine_event(
        db,
        machine_id=machine_id,
        severity=event_severity,
        event_code=event_code,
        message=event_message,
        event_data={
            "job_id": str(job.id),
            "command_id": job.command_id,
            "received_status": result.status,
            "sensor_confirmed": result.sensor_confirmed,
            "sensor_event_id": result.sensor_event_id,
            "error_code": result.error_code,
        },
        event_type="DISPENSE_RESULT",
        occurred_at=now,
    )
    reconcile_terminal_order(db, job.order_id, now)
    db.commit()
    db.refresh(job)
    return DispenseJobResponse.model_validate(job)
