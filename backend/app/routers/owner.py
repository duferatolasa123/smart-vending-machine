from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models.admins import Admin
from app.models.categories import Category
from app.models.inventory import Inventory
from app.models.inventory_movements import InventoryMovement
from app.models.machine_admin_assignments import MachineAdminAssignment
from app.models.machine_products import MachineProduct
from app.models.machine_slots import MachineSlot
from app.models.machine_events import MachineEvent
from app.models.dispense_jobs import DispenseJob
from app.models.machines import Machine
from app.models.machine_ownerships import MachineOwnership
from app.models.order_items import OrderItem
from app.models.orders import Order
from app.models.payments import Payment
from app.models.products import Product
from app.models.support_tickets import SupportTicket
from app.schemas.machine_slot import MachineSlotResponse
from app.schemas.inventory import InventoryAdjustment, InventoryCellAdjustment, InventoryResponse
from app.schemas.order import OrderResponse
from app.schemas.support_ticket import OwnerSupportTicketUpdate, SupportTicketResponse
from app.schemas.owner import (
    OwnerCatalogProductResponse,
    OwnerCatalogProductCreate,
    OwnerCatalogProductUpdate,
    OwnerMachineStatusResponse,
    OwnerMachineOperationalStatusUpdate,
    OwnerMachineTimelineEntry,
    OwnerSalesSummaryResponse,
    MachineAdminAssignmentResponse,
    MachineAdminInviteRequest,
    OwnerTransferRequest,
    OwnerTransferResponse,
)
from app.security.dependencies import (
    get_current_admin,
    require_roles,
    require_machine_owner,
    require_machine_operator,
    require_machine_viewer,
)
from app.services.ownership_activation_service import (
    OwnershipActivationError,
    provision_activation_account,
    transfer_machine_ownership,
)
from app.services.owner_activation_email_service import (
    OwnerActivationEmailError,
    send_owner_activation_email,
)
from app.services.inventory_rack import apply_quantity_change, ensure_rack_cells, set_cell_occupancy


router = APIRouter(
    prefix="/api/owner",
    tags=["Owner Machine Access"],
)


def _owned_support_ticket_response(ticket: SupportTicket, order: Order, machine: Machine) -> SupportTicketResponse:
    payload = SupportTicketResponse.model_validate(ticket).model_dump()
    payload.update(
        order_number=order.order_number,
        machine_id=machine.id,
        machine_name=machine.name,
    )
    return SupportTicketResponse.model_validate(payload)


@router.get(
    "/support/tickets",
    response_model=list[SupportTicketResponse],
)
def list_owned_support_tickets(
    current_owner: Admin = Depends(require_roles("MACHINE_OWNER")),
    db: Session = Depends(get_db),
) -> list[SupportTicketResponse]:
    """List support reports for machines actively owned by this account."""
    rows = db.execute(
        select(SupportTicket, Order, Machine)
        .join(Order, Order.id == SupportTicket.order_id)
        .join(Machine, Machine.id == Order.machine_id)
        .join(MachineOwnership, MachineOwnership.machine_id == Machine.id)
        .where(
            MachineOwnership.owner_admin_id == current_owner.id,
            MachineOwnership.status == "ACTIVE",
        )
        .order_by(SupportTicket.created_at.desc())
    ).all()
    return [_owned_support_ticket_response(ticket, order, machine) for ticket, order, machine in rows]


@router.patch(
    "/support/tickets/{ticket_id}",
    response_model=SupportTicketResponse,
)
def update_owned_support_ticket(
    ticket_id: UUID,
    update: OwnerSupportTicketUpdate,
    current_owner: Admin = Depends(require_roles("MACHINE_OWNER")),
    db: Session = Depends(get_db),
) -> SupportTicketResponse:
    """Record progress and a resolution note for an actively owned machine."""
    row = db.execute(
        select(SupportTicket, Order, Machine)
        .join(Order, Order.id == SupportTicket.order_id)
        .join(Machine, Machine.id == Order.machine_id)
        .join(MachineOwnership, MachineOwnership.machine_id == Machine.id)
        .where(
            SupportTicket.id == ticket_id,
            MachineOwnership.owner_admin_id == current_owner.id,
            MachineOwnership.status == "ACTIVE",
        )
        .with_for_update(of=SupportTicket)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Support ticket not found.")
    ticket, order, machine = row
    if ticket.status == "REFUND_PENDING" and update.status != "REFUND_PENDING":
        raise HTTPException(
            status_code=409,
            detail="This ticket is awaiting a payment refund update and cannot be moved by the owner.",
        )
    if ticket.status in {"RESOLVED", "REFUNDED", "REJECTED"} and update.status != ticket.status:
        raise HTTPException(status_code=409, detail="This closed ticket cannot be reopened by the owner.")
    if update.status in {"REFUNDED", "REJECTED"} and update.status != ticket.status:
        raise HTTPException(status_code=403, detail="Only company support can close a ticket or confirm a refund.")
    if update.status == "RESOLVED" and not (update.admin_note or "").strip():
        raise HTTPException(status_code=422, detail="Add a resolution note before marking the ticket resolved.")
    ticket.status = update.status
    ticket.admin_note = update.admin_note.strip() if update.admin_note else None
    ticket.resolved_by_admin_id = current_owner.id if update.status == "RESOLVED" else None
    try:
        db.commit()
        db.refresh(ticket)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Support ticket update conflicted with another update.") from exc
    return _owned_support_ticket_response(ticket, order, machine)


@router.get(
    "/machines",
    response_model=list[OwnerMachineStatusResponse],
)
def list_owned_machines(
    current_owner: Admin = Depends(require_roles("MACHINE_OWNER")),
    db: Session = Depends(get_db),
) -> list[OwnerMachineStatusResponse]:
    """List only machines with active ownership for the current owner."""

    machines = db.scalars(
        select(Machine)
        .join(MachineOwnership, MachineOwnership.machine_id == Machine.id)
        .where(
            MachineOwnership.owner_admin_id == current_owner.id,
            MachineOwnership.status == "ACTIVE",
        )
        .order_by(Machine.name.asc())
    ).all()

    return [OwnerMachineStatusResponse.model_validate(machine) for machine in machines]

ALLOWED_MACHINE_ADMIN_PERMISSIONS = {
    "machine:read",
    "catalog:read",
    "catalog:write",
    "inventory:read",
    "inventory:write",
    "orders:read",
}


def _assignment_response(
    assignment: MachineAdminAssignment,
    activation_token: str | None = None,
) -> MachineAdminAssignmentResponse:
    return MachineAdminAssignmentResponse(
        id=assignment.id,
        machine_id=assignment.machine_id,
        admin_id=assignment.admin_id,
        admin_full_name=assignment.admin.full_name,
        admin_email=assignment.admin.email,
        status=assignment.status,
        permissions=assignment.permissions,
        invited_at=assignment.invited_at,
        accepted_at=assignment.accepted_at,
        revoked_at=assignment.revoked_at,
        activation_token=activation_token,
        created_at=assignment.created_at,
        updated_at=assignment.updated_at,
    )


@router.get(
    "/machines/{machine_id}",
    response_model=OwnerMachineStatusResponse,
)
def get_owned_machine_status(
    machine: Machine = Depends(require_machine_viewer("machine:read")),
) -> OwnerMachineStatusResponse:
    """Return status only for an owned or explicitly assigned machine."""

    return OwnerMachineStatusResponse.model_validate(machine)


@router.get(
    "/machines/{machine_id}/timeline",
    response_model=list[OwnerMachineTimelineEntry],
)
def get_owned_machine_timeline(
    machine: Machine = Depends(require_machine_viewer("orders:read")),
    db: Session = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[OwnerMachineTimelineEntry]:
    """Return a time-ordered activity history for an accessible machine."""

    events = db.scalars(
        select(MachineEvent)
        .where(MachineEvent.machine_id == machine.id)
        .order_by(MachineEvent.occurred_at.desc())
        .limit(limit)
    ).all()
    jobs = db.scalars(
        select(DispenseJob)
        .where(DispenseJob.machine_id == machine.id)
        .order_by(DispenseJob.created_at.desc())
        .limit(limit)
    ).all()
    orders = db.scalars(
        select(Order)
        .where(Order.machine_id == machine.id)
        .order_by(Order.created_at.desc())
        .limit(limit)
    ).all()

    order_ids = {order.id for order in orders}
    order_ids.update(job.order_id for job in jobs)
    orders_by_id = {order.id: order for order in orders}
    products_by_item: dict[UUID, str] = {}
    products_by_order: dict[UUID, list[str]] = {}
    payments_by_order: dict[UUID, Payment] = {}
    if order_ids:
        missing_order_ids = order_ids.difference(orders_by_id)
        if missing_order_ids:
            older_orders = db.scalars(
                select(Order).where(Order.id.in_(missing_order_ids))
            ).all()
            orders_by_id.update({order.id: order for order in older_orders})

        order_item_rows = db.execute(
            select(
                OrderItem.id,
                OrderItem.order_id,
                OrderItem.quantity,
                Product.name,
            )
            .join(Product, Product.id == OrderItem.product_id)
            .where(OrderItem.order_id.in_(order_ids))
            .order_by(OrderItem.created_at)
        ).all()
        for item_id, order_id, quantity, product_name in order_item_rows:
            item_summary = f"{product_name} × {quantity}"
            products_by_item[item_id] = item_summary
            products_by_order.setdefault(order_id, []).append(item_summary)

        payments = db.scalars(
            select(Payment)
            .where(Payment.order_id.in_(order_ids))
            .order_by(Payment.created_at.desc())
        ).all()
        for payment in payments:
            payments_by_order.setdefault(payment.order_id, payment)

    entries = [
        OwnerMachineTimelineEntry(
            id=f"event:{event.id}", kind="event", event_type=event.event_type,
            severity=event.severity, title=event.event_code or event.event_type,
            detail=event.message, occurred_at=event.occurred_at,
        )
        for event in events
    ]
    for job in jobs:
        order = orders_by_id.get(job.order_id)
        item_summary = products_by_item.get(job.order_item_id, "Product details unavailable")
        detail_parts = [item_summary]
        if order is not None:
            detail_parts.insert(0, order.order_number)
        detail_parts.append(
            "delivery sensor confirmed" if job.sensor_confirmed
            else "delivery sensor not confirmed"
        )
        if job.sensor_event_id:
            detail_parts.append(f"sensor event {job.sensor_event_id}")
        if job.error_code:
            detail_parts.append(f"error {job.error_code}")
        if job.error_message:
            detail_parts.append(job.error_message)
        entries.append(
            OwnerMachineTimelineEntry(
                id=f"job:{job.id}", kind="dispense", event_type="DISPENSE_JOB",
                severity="ERROR" if job.status == "FAILED" else "INFO",
                title=f"Dispense {job.status.lower().replace('_', ' ')}",
                detail=" · ".join(detail_parts),
                occurred_at=job.completed_at or job.started_at or job.created_at,
            )
        )

    for order in orders:
        contact_parts = [
            value for value in (
                order.customer_name,
                order.customer_phone,
                order.customer_email,
            ) if value
        ]
        payment = payments_by_order.get(order.id)
        detail_parts = [
            order.order_number,
            f"{str(order.order_type).replace('_', ' ').title()} order",
            "Products: " + ("; ".join(products_by_order.get(order.id, [])) or "none listed"),
            "Payer contact: " + (" · ".join(contact_parts) if contact_parts else "not returned by payment provider"),
        ]
        if payment is not None:
            detail_parts.append(f"Payment reference: {payment.merchant_order_id}")
            if payment.transaction_id:
                detail_parts.append(f"Chapa reference: {payment.transaction_id}")
            if payment.refund_status:
                detail_parts.append(
                    f"Refund {payment.refund_status.lower()}"
                    + (
                        f" for {payment.refund_amount} {order.currency}"
                        if payment.refund_amount is not None else ""
                    )
                )
        entries.append(
            OwnerMachineTimelineEntry(
                id=f"order:{order.id}", kind="order", event_type="ORDER",
                severity="WARNING" if order.status in {"PAYMENT_REVIEW", "REFUND_PENDING"} else "INFO",
                title=f"Order {order.status.lower().replace('_', ' ')}",
                detail=" · ".join(detail_parts),
                occurred_at=order.updated_at or order.created_at,
            )
        )
    return sorted(entries, key=lambda entry: entry.occurred_at, reverse=True)[:limit]


@router.patch(
    "/machines/{machine_id}/operational-status",
    response_model=OwnerMachineStatusResponse,
)
def update_owned_machine_operational_status(
    update_data: OwnerMachineOperationalStatusUpdate,
    machine: Machine = Depends(require_machine_owner),
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> OwnerMachineStatusResponse:
    """Pause sales, resume sales, or place an owned machine out of service."""

    next_status = update_data.operational_status
    previous_status = machine.operational_status
    if next_status != previous_status:
        machine.operational_status = next_status
        db.add(MachineEvent(
            machine_id=machine.id,
            event_type="OWNER_CONTROL",
            severity="WARNING" if next_status == "OUT_OF_SERVICE" else "INFO",
            event_code=f"MACHINE_{next_status}",
            message=f"Machine operational status changed from {previous_status} to {next_status}.",
            event_data={
                "previous_status": previous_status,
                "operational_status": next_status,
                "performed_by_admin_id": str(current_admin.id),
            },
            occurred_at=datetime.now(timezone.utc),
        ))
        db.commit()
        db.refresh(machine)
    return OwnerMachineStatusResponse.model_validate(machine)


@router.get(
    "/machines/{machine_id}/slots",
    response_model=list[MachineSlotResponse],
)
def get_owned_machine_slots(
    machine_id: UUID,
    db: Session = Depends(get_db),
    machine: Machine = Depends(require_machine_viewer("machine:read")),
) -> list[MachineSlotResponse]:
    """Return active slot configuration for an accessible machine."""

    slots = db.scalars(
        select(MachineSlot)
        .where(
            MachineSlot.machine_id == machine.id,
            MachineSlot.is_active.is_(True),
        )
        .order_by(MachineSlot.slot_number)
    ).all()

    return [MachineSlotResponse.model_validate(slot) for slot in slots]


@router.get(
    "/machines/{machine_id}/catalog",
    response_model=list[OwnerCatalogProductResponse],
)
def get_owned_machine_catalog(
    machine: Machine = Depends(require_machine_viewer("machine:read")),
    db: Session = Depends(get_db),
) -> list[OwnerCatalogProductResponse]:
    """Return the machine-specific catalog and prices."""

    rows = db.execute(
        select(MachineSlot, Product, MachineProduct, Inventory)
        .join(Product, Product.id == MachineSlot.product_id)
        .join(MachineProduct, (MachineProduct.product_id == Product.id) & (MachineProduct.machine_id == machine.id))
        .outerjoin(Inventory, Inventory.machine_slot_id == MachineSlot.id)
        .where(MachineProduct.machine_id == machine.id)
        .where(MachineSlot.machine_id == machine.id, MachineSlot.is_active.is_(True))
        .order_by(Product.name.asc())
    ).all()

    return [
        OwnerCatalogProductResponse(
            machine_id=machine.id,
            product_id=product.id,
            slot_id=slot.id,
            category_id=product.category_id,
            name=product.name,
            sku=product.sku,
            description=product.description,
            price=machine_product.price,
            image_path=product.image_path,
            image_data=product.image_data,
            available_quantity=inventory.available_quantity if inventory else 0,
            capacity=15,
            is_active=machine_product.is_active and product.is_active,
            created_at=machine_product.created_at,
            updated_at=machine_product.updated_at,
        )
        for slot, product, machine_product, inventory in rows
    ]


@router.post(
    "/machines/{machine_id}/catalog",
    response_model=OwnerCatalogProductResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_owned_machine_catalog_product(
    machine_id: UUID,
    product_data: OwnerCatalogProductCreate,
    machine: Machine = Depends(require_machine_operator("catalog:write")),
    db: Session = Depends(get_db),
) -> OwnerCatalogProductResponse:
    slot = db.scalar(select(MachineSlot).where(
        MachineSlot.id == product_data.slot_id,
        MachineSlot.machine_id == machine.id,
        MachineSlot.is_active.is_(True),
    ))
    category = db.scalar(select(Category).where(
        Category.id == product_data.category_id,
        Category.is_active.is_(True),
    ))
    if slot is None:
        raise HTTPException(status_code=404, detail="An active empty machine slot is required.")
    if slot.product_id is not None:
        raise HTTPException(status_code=409, detail="That slot already has a product assigned.")
    if category is None:
        raise HTTPException(status_code=400, detail="The selected product category is inactive or missing.")
    if db.scalar(select(Product.id).where(Product.sku == product_data.sku.strip())) is not None:
        raise HTTPException(status_code=409, detail="A product with this SKU already exists.")
    product = Product(
        category_id=category.id,
        name=product_data.name.strip(),
        sku=product_data.sku.strip(),
        description=product_data.description,
        price=product_data.price,
        image_path=product_data.image_path,
        image_data=product_data.image_data,
        is_active=True,
    )
    db.add(product)
    db.flush()
    slot.product_id = product.id
    slot.capacity = 15
    machine_product = MachineProduct(machine_id=machine.id, product_id=product.id, price=product_data.price, is_active=True)
    db.add(machine_product)
    inventory = db.scalar(select(Inventory).where(Inventory.machine_slot_id == slot.id))
    if inventory is None:
        inventory = Inventory(machine_slot_id=slot.id, quantity=0, reserved_quantity=0)
        db.add(inventory)
        db.flush()
    cells = ensure_rack_cells(db, inventory)
    if inventory.quantity > 0 or inventory.reserved_quantity > 0 or any(cell.is_occupied for cell in cells):
        raise HTTPException(status_code=409, detail="Empty and reconcile this product rack before assigning a different product.")
    for cell in cells:
        cell.is_occupied = False
    try:
        db.commit()
        db.refresh(machine_product)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="The product could not be added to this machine.") from exc
    return OwnerCatalogProductResponse(
        machine_id=machine.id, product_id=product.id, slot_id=slot.id, category_id=product.category_id,
        name=product.name, sku=product.sku, description=product.description, price=machine_product.price,
        image_path=product.image_path, image_data=product.image_data, available_quantity=0, capacity=15,
        is_active=True, created_at=machine_product.created_at, updated_at=machine_product.updated_at,
    )


@router.patch(
    "/machines/{machine_id}/catalog/{product_id}",
    response_model=OwnerCatalogProductResponse,
)
def update_owned_machine_catalog_product(
    machine_id: UUID,
    product_id: UUID,
    update_data: OwnerCatalogProductUpdate,
    machine: Machine = Depends(require_machine_operator("catalog:write")),
    db: Session = Depends(get_db),
) -> OwnerCatalogProductResponse:
    """Update price or availability for a product on an owned machine."""

    machine_product = db.scalar(
        select(MachineProduct).where(
            MachineProduct.machine_id == machine.id,
            MachineProduct.product_id == product_id,
        )
    )
    product = db.get(Product, product_id)

    if machine_product is None or product is None:
        raise HTTPException(status_code=404, detail="Machine product not found.")

    update_values = update_data.model_dump(exclude_unset=True)
    for field in ("category_id", "name", "sku", "description", "image_data"):
        if field in update_values:
            if field == "category_id":
                category = db.scalar(select(Category).where(Category.id == update_values[field], Category.is_active.is_(True)))
                if category is None:
                    raise HTTPException(status_code=400, detail="The selected product category is inactive or missing.")
            if field == "sku":
                update_values[field] = update_values[field].strip()
                duplicate = db.scalar(select(Product.id).where(Product.sku == update_values[field], Product.id != product.id))
                if duplicate is not None:
                    raise HTTPException(status_code=409, detail="A product with this SKU already exists.")
            if field == "name":
                update_values[field] = update_values[field].strip()
            setattr(product, field, update_values[field])
    if "price" in update_values:
        machine_product.price = update_values["price"]
    if "is_active" in update_values:
        machine_product.is_active = update_values["is_active"]

    db.commit()
    db.refresh(machine_product)

    slot = db.scalar(select(MachineSlot).where(MachineSlot.machine_id == machine.id, MachineSlot.product_id == product.id, MachineSlot.is_active.is_(True)))
    inventory = db.scalar(select(Inventory).where(Inventory.machine_slot_id == slot.id)) if slot else None
    return OwnerCatalogProductResponse(
        machine_id=machine.id,
        product_id=machine_product.product_id,
        slot_id=slot.id if slot else None,
        category_id=product.category_id,
        name=product.name,
        sku=product.sku,
        description=product.description,
        price=machine_product.price,
        image_path=product.image_path,
        image_data=product.image_data,
        available_quantity=inventory.available_quantity if inventory else 0,
        capacity=15 if slot else 0,
        is_active=machine_product.is_active and product.is_active,
        created_at=machine_product.created_at,
        updated_at=machine_product.updated_at,
    )


@router.delete("/machines/{machine_id}/catalog/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_owned_machine_catalog_product(
    machine_id: UUID,
    product_id: UUID,
    machine: Machine = Depends(require_machine_operator("catalog:write")),
    db: Session = Depends(get_db),
) -> None:
    machine_product = db.scalar(select(MachineProduct).where(MachineProduct.machine_id == machine.id, MachineProduct.product_id == product_id))
    if machine_product is None:
        raise HTTPException(status_code=404, detail="Machine product not found.")
    slots = db.scalars(select(MachineSlot).where(MachineSlot.machine_id == machine.id, MachineSlot.product_id == product_id)).all()
    for slot in slots:
        inventory = db.scalar(select(Inventory).where(Inventory.machine_slot_id == slot.id))
        cells = ensure_rack_cells(db, inventory) if inventory is not None else []
        if inventory is not None and (
            inventory.quantity > 0
            or inventory.reserved_quantity > 0
            or any(cell.is_occupied for cell in cells)
        ):
            raise HTTPException(status_code=409, detail="Remove all stocked and reserved rack items before removing this product.")
        slot.product_id = None
    machine_product.is_active = False
    db.commit()


@router.get(
    "/machines/{machine_id}/inventory",
    response_model=list[InventoryResponse],
)
def get_owned_machine_inventory(
    machine: Machine = Depends(require_machine_operator("inventory:read")),
    db: Session = Depends(get_db),
) -> list[InventoryResponse]:
    """Return stock records with their product rack cells."""

    records = db.scalars(
        select(Inventory)
        .join(MachineSlot, MachineSlot.id == Inventory.machine_slot_id)
        .join(Product, Product.id == MachineSlot.product_id)
        .where(MachineSlot.machine_id == machine.id, MachineSlot.is_active.is_(True))
        .order_by(Product.name.asc())
    ).all()

    return [InventoryResponse.model_validate(record) for record in records]


@router.post(
    "/machines/{machine_id}/slots/{slot_id}/inventory/initialize",
    response_model=InventoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def initialize_owned_machine_inventory(
    machine_id: UUID,
    slot_id: UUID,
    machine: Machine = Depends(require_machine_operator("inventory:write")),
    db: Session = Depends(get_db),
) -> InventoryResponse:
    """Initialize inventory only for an active slot on the owned machine."""

    slot = db.scalar(
        select(MachineSlot).where(
            MachineSlot.id == slot_id,
            MachineSlot.machine_id == machine.id,
            MachineSlot.is_active.is_(True),
        )
    )

    if slot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Machine slot not found.",
        )

    existing_inventory = db.scalar(
        select(Inventory).where(Inventory.machine_slot_id == slot.id)
    )
    if existing_inventory is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inventory has already been initialized for this slot.",
        )

    inventory = Inventory(
        machine_slot_id=slot.id,
        quantity=0,
        reserved_quantity=0,
    )
    db.add(inventory)
    db.flush()
    ensure_rack_cells(db, inventory)
    db.commit()
    db.refresh(inventory)
    return InventoryResponse.model_validate(inventory)


@router.patch(
    "/machines/{machine_id}/inventory/{inventory_id}/cells/{row_number}/{column_number}",
    response_model=InventoryResponse,
)
def adjust_owned_inventory_cell(
    machine_id: UUID,
    inventory_id: UUID,
    row_number: int,
    column_number: int,
    adjustment: InventoryCellAdjustment,
    machine: Machine = Depends(require_machine_operator("inventory:write")),
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> InventoryResponse:
    """Mark one exact row/column rack position stocked or empty."""
    if row_number not in range(1, 4) or column_number not in range(1, 6):
        raise HTTPException(status_code=404, detail="Rack position must be within rows 1–3 and columns 1–5.")
    inventory = db.scalar(
        select(Inventory)
        .join(MachineSlot, MachineSlot.id == Inventory.machine_slot_id)
        .where(Inventory.id == inventory_id, MachineSlot.machine_id == machine.id)
        .with_for_update()
    )
    if inventory is None:
        raise HTTPException(status_code=404, detail="Product rack not found.")
    change = set_cell_occupancy(
        db, inventory, row_number=row_number, column_number=column_number,
        is_occupied=adjustment.is_occupied,
    )
    db.add(InventoryMovement(
        inventory_id=inventory.id,
        movement_type=adjustment.movement_type.strip(),
        quantity_changed=change,
        row_number=row_number,
        column_number=column_number,
        notes=adjustment.notes or f"Rack cell row {row_number}, column {column_number} updated.",
        performed_by_admin_id=current_admin.id,
    ))
    try:
        db.commit()
        db.refresh(inventory)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Rack adjustment conflicted with another inventory update.") from exc
    return InventoryResponse.model_validate(inventory)


@router.post(
    "/machines/{machine_id}/inventory/{inventory_id}/adjustments",
    response_model=InventoryResponse,
)
def adjust_owned_machine_inventory(
    machine_id: UUID,
    inventory_id: UUID,
    adjustment: InventoryAdjustment,
    machine: Machine = Depends(require_machine_operator("inventory:write")),
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> InventoryResponse:
    """Adjust stock only for inventory belonging to the owned machine."""

    if adjustment.quantity_changed == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quantity change must not be zero.",
        )

    inventory = db.scalar(
        select(Inventory)
        .join(MachineSlot, MachineSlot.id == Inventory.machine_slot_id)
        .where(
            Inventory.id == inventory_id,
            MachineSlot.machine_id == machine.id,
        )
        .with_for_update()
    )

    if inventory is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory record not found.",
        )

    slot = db.get(MachineSlot, inventory.machine_slot_id)
    if slot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated machine slot not found.",
        )

    apply_quantity_change(db, inventory, adjustment.quantity_changed)

    movement = InventoryMovement(
        inventory_id=inventory.id,
        movement_type=adjustment.movement_type.strip(),
        quantity_changed=adjustment.quantity_changed,
        unit_cost=(
            Decimal(str(adjustment.unit_cost))
            if adjustment.unit_cost is not None
            else None
        ),
        reference=adjustment.reference,
        notes=adjustment.notes,
        performed_by_admin_id=current_admin.id,
    )
    try:
        db.add(movement)
        db.commit()
        db.refresh(inventory)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inventory adjustment violates a database constraint.",
        )

    return InventoryResponse.model_validate(inventory)


@router.get(
    "/machines/{machine_id}/orders",
    response_model=list[OrderResponse],
)
def get_owned_machine_orders(
    machine: Machine = Depends(require_machine_viewer("orders:read")),
    db: Session = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[OrderResponse]:
    """Return orders for the owned machine without payment provider data."""

    orders = db.scalars(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.machine_id == machine.id)
        .order_by(Order.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    return [OrderResponse.model_validate(order) for order in orders]


@router.get(
    "/machines/{machine_id}/orders/{order_id}",
    response_model=OrderResponse,
)
def get_owned_machine_order(
    order_id: UUID,
    machine: Machine = Depends(require_machine_owner),
    db: Session = Depends(get_db),
) -> OrderResponse:
    """Return one order only when it belongs to the owned machine."""

    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items))
        .where(
            Order.id == order_id,
            Order.machine_id == machine.id,
        )
    )

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    return OrderResponse.model_validate(order)


@router.get(
    "/machines/{machine_id}/sales/summary",
    response_model=OwnerSalesSummaryResponse,
)
def get_owned_machine_sales_summary(
    machine: Machine = Depends(require_machine_owner),
    db: Session = Depends(get_db),
) -> OwnerSalesSummaryResponse:
    """Return paid/completed sales totals for the owned machine."""

    paid_statuses = ("PAID", "COMPLETED")
    order_count = db.scalar(
        select(func.count(Order.id)).where(Order.machine_id == machine.id)
    ) or 0
    paid_order_count = db.scalar(
        select(func.count(Order.id)).where(
            Order.machine_id == machine.id,
            Order.status.in_(paid_statuses),
        )
    ) or 0
    gross_revenue = db.scalar(
        select(func.coalesce(func.sum(Order.total_amount), 0)).where(
            Order.machine_id == machine.id,
            Order.status.in_(paid_statuses),
        )
    ) or Decimal("0.00")

    return OwnerSalesSummaryResponse(
        machine_id=machine.id,
        order_count=int(order_count),
        paid_order_count=int(paid_order_count),
        gross_revenue=Decimal(gross_revenue),
        currency="ETB",
    )


@router.get(
    "/machines/{machine_id}/admins",
    response_model=list[MachineAdminAssignmentResponse],
)
def list_owned_machine_admins(
    machine: Machine = Depends(require_machine_owner),
    db: Session = Depends(get_db),
) -> list[MachineAdminAssignmentResponse]:
    """List machine-admin assignments for the owned machine."""

    assignments = db.scalars(
        select(MachineAdminAssignment)
        .options(selectinload(MachineAdminAssignment.admin))
        .where(MachineAdminAssignment.machine_id == machine.id)
        .order_by(MachineAdminAssignment.created_at.desc())
    ).all()

    return [_assignment_response(assignment) for assignment in assignments]


@router.post(
    "/machines/{machine_id}/admins",
    response_model=MachineAdminAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def invite_machine_admin(
    invite: MachineAdminInviteRequest,
    machine: Machine = Depends(require_machine_owner),
    current_owner: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MachineAdminAssignmentResponse:
    """Invite an existing machine-admin account to the owned machine."""

    permissions = {
        permission.strip().lower() for permission in invite.permissions
    }
    unknown_permissions = permissions - ALLOWED_MACHINE_ADMIN_PERMISSIONS
    if unknown_permissions or "machine:read" not in permissions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Permissions must be supported machine permissions and must "
                "include machine:read."
            ),
        )

    target = db.scalar(
        select(Admin)
        .options(selectinload(Admin.roles))
        .where(Admin.email == str(invite.admin_email).strip().lower())
    )
    activation_token = None
    if target is None:
        try:
            target, activation_token = provision_activation_account(
                db,
                full_name=str(invite.admin_email).split("@", 1)[0],
                email=str(invite.admin_email),
                role_code="MACHINE_ADMIN",
                role_name="Machine Administrator",
                role_description="Delegated control of assigned machines.",
            )
        except OwnershipActivationError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
    elif not target.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The invited administrator account was not found.",
        )
    if target.id == current_owner.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The machine owner does not need a machine-admin invitation.",
        )
    if "MACHINE_ADMIN" not in {role.code.upper() for role in target.roles}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The account is not provisioned as a machine administrator.",
        )

    existing = db.scalar(
        select(MachineAdminAssignment).where(
            MachineAdminAssignment.machine_id == machine.id,
            MachineAdminAssignment.admin_id == target.id,
            MachineAdminAssignment.status.in_(("INVITED", "ACTIVE")),
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This administrator already has an active invitation or assignment.",
        )

    assignment = MachineAdminAssignment(
        machine_id=machine.id,
        admin_id=target.id,
        assigned_by_admin_id=current_owner.id,
        status="INVITED",
        permissions=sorted(permissions),
        invited_at=datetime.now(timezone.utc),
    )

    try:
        db.add(assignment)
        db.commit()
        db.refresh(assignment)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The machine-admin invitation could not be created.",
        )

    return _assignment_response(assignment, activation_token=activation_token)


@router.post(
    "/machine-admin/assignments/{assignment_id}/accept",
    response_model=MachineAdminAssignmentResponse,
)
def accept_machine_admin_invitation(
    assignment_id: UUID,
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MachineAdminAssignmentResponse:
    """Accept an invitation belonging to the authenticated administrator."""

    assignment = db.scalar(
        select(MachineAdminAssignment)
        .options(selectinload(MachineAdminAssignment.admin))
        .where(
            MachineAdminAssignment.id == assignment_id,
            MachineAdminAssignment.admin_id == current_admin.id,
        )
    )
    if assignment is None:
        raise HTTPException(status_code=404, detail="Invitation not found.")
    if assignment.status != "INVITED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This invitation is no longer available.",
        )

    ownership = db.scalar(
        select(MachineOwnership).where(
            MachineOwnership.machine_id == assignment.machine_id,
            MachineOwnership.status == "ACTIVE",
        )
    )
    if ownership is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The machine does not have active ownership.",
        )

    assignment.status = "ACTIVE"
    assignment.accepted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(assignment)
    return _assignment_response(assignment)


@router.delete(
    "/machines/{machine_id}/admins/{admin_id}",
    response_model=MachineAdminAssignmentResponse,
)
def revoke_machine_admin(
    admin_id: UUID,
    machine: Machine = Depends(require_machine_owner),
    db: Session = Depends(get_db),
) -> MachineAdminAssignmentResponse:
    """Revoke an invited or active machine-admin assignment."""

    assignment = db.scalar(
        select(MachineAdminAssignment)
        .options(selectinload(MachineAdminAssignment.admin))
        .where(
            MachineAdminAssignment.machine_id == machine.id,
            MachineAdminAssignment.admin_id == admin_id,
            MachineAdminAssignment.status.in_(("INVITED", "ACTIVE")),
        )
    )
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found.")

    assignment.status = "REVOKED"
    assignment.revoked_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(assignment)
    return _assignment_response(assignment)


@router.post(
    "/machines/{machine_id}/transfer",
    response_model=OwnerTransferResponse,
)
def transfer_owned_machine(
    transfer: OwnerTransferRequest,
    machine: Machine = Depends(require_machine_owner),
    current_owner: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> OwnerTransferResponse:
    """Transfer ownership and revoke delegated access to the machine."""

    try:
        result = transfer_machine_ownership(
            db,
            machine=machine,
            current_owner=current_owner,
            new_owner_name=transfer.owner_name,
            new_owner_email=str(transfer.owner_email),
        )
        activation_token = result.activation_token
        if activation_token:
            email_sent = send_owner_activation_email(
                recipient_email=result.owner.email,
                recipient_name=result.owner.full_name,
                activation_token=activation_token,
            )
            if email_sent:
                activation_token = None
        db.commit()
        db.refresh(result.ownership)
    except (OwnershipActivationError, OwnerActivationEmailError) as exc:
        db.rollback()
        response_status = 503 if isinstance(exc, OwnerActivationEmailError) else 409
        raise HTTPException(status_code=response_status, detail=str(exc)) from exc

    return OwnerTransferResponse(
        machine_id=machine.id,
        owner_admin_id=result.owner.id,
        owner_email=result.owner.email,
        ownership_status=result.ownership.status,
        activation_token=activation_token,
    )
