from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.dispense_jobs import DispenseJob
from app.models.inventory import Inventory
from app.models.machine_events import MachineEvent
from app.models.order_items import OrderItem
from app.models.orders import Order
from app.models.payments import Payment
from app.models.support_tickets import SupportTicket
from app.services.chapa_refund_service import (
    ChapaRefundError,
    request_chapa_refund,
    verify_chapa_refund,
)


logger = logging.getLogger("smartvend.dispense_watchdog")
DISPENSE_CONFIRMATION_WINDOW = timedelta(seconds=60)
REFUND_RETRY_DELAY = timedelta(seconds=30)
MAX_REFUND_ATTEMPTS = 5
TERMINAL_JOB_STATES = {"COMPLETED", "FAILED"}
OPEN_TICKET_STATES = {"OPEN", "UNDER_REVIEW", "REFUND_PENDING"}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def order_confirmation_deadline(order: Order) -> datetime | None:
    paid_at = order.paid_at
    if paid_at is None:
        return None
    if paid_at.tzinfo is None:
        paid_at = paid_at.replace(tzinfo=timezone.utc)
    return paid_at + DISPENSE_CONFIRMATION_WINDOW


def confirmation_deadline_passed(order: Order, now: datetime | None = None) -> bool:
    deadline = order_confirmation_deadline(order)
    return deadline is not None and (now or utc_now()) >= deadline


def _delivered_quantity(job: DispenseJob, item: OrderItem) -> int:
    positions = job.delivered_positions or []
    if job.status == "COMPLETED" or (job.sensor_confirmed and not positions):
        return item.quantity
    return min(len(positions), item.quantity)


def _record_timeout_event(db: Session, job: DispenseJob, order: Order, now: datetime) -> None:
    db.add(MachineEvent(
        machine_id=job.machine_id,
        event_type="DISPENSE_TIMEOUT",
        severity="ERROR",
        event_code="SENSOR_CONFIRMATION_TIMEOUT",
        message="No complete delivery-sensor confirmation was received within 60 seconds of verified payment.",
        event_data={
            "order_id": str(order.id),
            "order_number": order.order_number,
            "job_id": str(job.id),
            "command_id": job.command_id,
            "delivered_quantity": len(job.delivered_positions or []),
            "deadline_seconds": 60,
        },
        occurred_at=now,
    ))


def _support_ticket_for_order(db: Session, order: Order) -> SupportTicket | None:
    return db.scalar(
        select(SupportTicket)
        .where(
            SupportTicket.order_id == order.id,
            SupportTicket.status.in_(OPEN_TICKET_STATES),
        )
        .order_by(SupportTicket.created_at)
        .limit(1)
        .with_for_update()
    )


def _set_order_refund_state(
    db: Session,
    order: Order,
    payment: Payment | None,
    *,
    missing_amount: Decimal,
    confirmed_quantity: int,
    ordered_quantity: int,
    now: datetime,
) -> None:
    ticket = _support_ticket_for_order(db, order)
    if ticket is None:
        ticket = SupportTicket(
            ticket_number=f"SUP-{secrets.token_hex(5).upper()}",
            order_id=order.id,
            customer_name=(payment.payer_name if payment else None) or order.customer_name,
            customer_email=(payment.payer_email if payment else None) or order.customer_email,
            customer_phone=(payment.payer_phone if payment else None) or order.customer_phone,
            issue_type="PARTIAL_DISPENSE" if confirmed_quantity else "DISPENSE_FAILURE",
            description="",
            requested_amount=missing_amount,
            currency=order.currency,
            status="REFUND_PENDING" if payment is not None else "OPEN",
        )
        db.add(ticket)

    ticket.issue_type = "PARTIAL_DISPENSE" if confirmed_quantity else "DISPENSE_FAILURE"
    ticket.customer_name = (payment.payer_name if payment else None) or order.customer_name
    ticket.customer_email = (payment.payer_email if payment else None) or order.customer_email
    ticket.customer_phone = (payment.payer_phone if payment else None) or order.customer_phone
    ticket.requested_amount = missing_amount
    ticket.currency = order.currency
    ticket.description = (
        "Automatic dispense monitoring found that the order did not receive complete "
        f"sensor confirmation within 60 seconds. Sensor-confirmed items: "
        f"{confirmed_quantity}/{ordered_quantity}. The undelivered portion is "
        f"{missing_amount:.2f} {order.currency}. Payer contact was captured from the "
        "verified Chapa transaction when available."
    )

    if payment is None or not payment.transaction_id:
        order.status = "PAYMENT_REVIEW"
        ticket.status = "OPEN"
        ticket.admin_note = "Automatic refund could not be started because the verified Chapa transaction reference is unavailable."
        return

    if payment.refund_status is None:
        payment.refund_status = "PENDING"
        payment.refund_amount = missing_amount
        payment.refund_request_reference = f"SV-REF-{payment.id.hex.upper()}"
        payment.refund_reason = "Machine did not confirm all paid items within 60 seconds."
        payment.refund_requested_at = now
        payment.refund_attempt_count = 0
        payment.refund_error = None
    elif payment.refund_amount is None:
        payment.refund_amount = missing_amount

    if payment.refund_status == "REFUNDED":
        order.status = "REFUNDED"
        ticket.status = "REFUNDED"
        ticket.refund_reference = payment.refund_reference
        ticket.admin_note = "Chapa confirmed that the undelivered amount was refunded to the original payment method."
    elif payment.refund_status in {"FAILED", "REVERSED"}:
        order.status = "PAYMENT_REVIEW"
        ticket.status = "UNDER_REVIEW"
        ticket.refund_reference = payment.refund_reference
        ticket.admin_note = payment.refund_error or "Chapa did not complete the automatic refund; company review is required."
    else:
        order.status = "REFUND_PENDING"
        ticket.status = "REFUND_PENDING"
        ticket.refund_reference = payment.refund_reference
        ticket.admin_note = "An automatic refund was requested from Chapa for the undelivered amount."


def reconcile_terminal_order(db: Session, order_id: UUID, now: datetime | None = None) -> None:
    """Complete an order or queue one idempotent refund after all jobs stop."""
    current_time = now or utc_now()
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        return
    jobs = db.scalars(
        select(DispenseJob)
        .where(DispenseJob.order_id == order.id)
        .order_by(DispenseJob.created_at)
        .with_for_update()
    ).all()
    if not jobs or any(job.status not in TERMINAL_JOB_STATES for job in jobs):
        return

    confirmed_quantity = 0
    ordered_quantity = 0
    missing_amount = Decimal("0.00")
    for job in jobs:
        item = db.get(OrderItem, job.order_item_id)
        if item is None:
            continue
        delivered = _delivered_quantity(job, item)
        confirmed_quantity += delivered
        ordered_quantity += item.quantity
        missing_amount += item.unit_price * max(0, item.quantity - delivered)

    if missing_amount <= 0:
        order.status = "COMPLETED"
        order.completed_at = current_time
        return

    payment = db.scalar(
        select(Payment)
        .where(Payment.order_id == order.id, Payment.status == "SUCCESS")
        .order_by(Payment.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    _set_order_refund_state(
        db,
        order,
        payment,
        missing_amount=missing_amount.quantize(Decimal("0.01")),
        confirmed_quantity=confirmed_quantity,
        ordered_quantity=ordered_quantity,
        now=current_time,
    )


def expire_paid_order(db: Session, order_id: UUID, now: datetime | None = None) -> bool:
    """Fail unconfirmed jobs at the one-minute order deadline and release stock."""
    current_time = now or utc_now()
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None or order.status != "PAID" or not confirmation_deadline_passed(order, current_time):
        return False

    jobs = db.scalars(
        select(DispenseJob)
        .where(DispenseJob.order_id == order.id)
        .order_by(DispenseJob.created_at)
        .with_for_update()
    ).all()
    for job in jobs:
        if job.status not in {"QUEUED", "IN_PROGRESS"}:
            continue
        item = db.get(OrderItem, job.order_item_id)
        delivered = _delivered_quantity(job, item) if item is not None else 0
        if item is not None:
            inventory = db.scalar(
                select(Inventory)
                .where(Inventory.machine_slot_id == job.machine_slot_id)
                .with_for_update()
            )
            if inventory is not None:
                release = max(0, item.quantity - delivered)
                inventory.reserved_quantity = max(0, inventory.reserved_quantity - release)
        job.status = "FAILED"
        job.sensor_confirmed = delivered == (item.quantity if item is not None else -1)
        job.error_code = "SENSOR_CONFIRMATION_TIMEOUT"
        job.error_message = "No complete delivery-sensor confirmation was received within 60 seconds of verified payment."
        job.completed_at = current_time
        _record_timeout_event(db, job, order, current_time)

    reconcile_terminal_order(db, order.id, current_time)
    return True


def expire_due_paid_orders(db: Session, now: datetime | None = None, limit: int = 100) -> int:
    current_time = now or utc_now()
    cutoff = current_time - DISPENSE_CONFIRMATION_WINDOW
    order_ids = db.scalars(
        select(Order.id)
        .where(Order.status == "PAID", Order.paid_at.is_not(None), Order.paid_at <= cutoff)
        .order_by(Order.paid_at)
        .limit(limit)
    ).all()
    expired = 0
    for order_id in order_ids:
        if expire_paid_order(db, order_id, current_time):
            db.commit()
            expired += 1
        else:
            db.rollback()
    return expired


def _sync_ticket_refund_result(db: Session, payment: Payment, order: Order, now: datetime) -> None:
    ticket = _support_ticket_for_order(db, order)
    if ticket is None:
        return
    ticket.refund_reference = payment.refund_reference
    if payment.refund_status == "REFUNDED":
        order.status = "REFUNDED"
        ticket.status = "REFUNDED"
        ticket.admin_note = "Chapa confirmed the refund to the original payment method."
    elif payment.refund_status == "REVERSED":
        order.status = "PAYMENT_REVIEW"
        ticket.status = "UNDER_REVIEW"
        ticket.admin_note = payment.refund_error or "Chapa reversed the refund; company review is required."
    elif payment.refund_status == "FAILED":
        order.status = "PAYMENT_REVIEW"
        ticket.status = "UNDER_REVIEW"
        ticket.admin_note = payment.refund_error or "Automatic refund attempts failed; company review is required."
    else:
        order.status = "REFUND_PENDING"
        ticket.status = "REFUND_PENDING"
        ticket.admin_note = "Chapa accepted the refund request and is processing it."


def process_pending_chapa_refunds(db: Session, now: datetime | None = None, limit: int = 20) -> int:
    """Submit queued refunds and poll accepted refunds without duplicating requests."""
    current_time = now or utc_now()
    cutoff = current_time - REFUND_RETRY_DELAY
    candidates = db.execute(
        select(Payment.id, Payment.order_id)
        .where(
            Payment.status == "SUCCESS",
            Payment.refund_status.in_(["PENDING", "INITIATED", "PROCESSING", "SUBMITTING"]),
            (Payment.refund_last_attempt_at.is_(None) | (Payment.refund_last_attempt_at <= cutoff)),
        )
        .order_by(Payment.refund_requested_at)
        .limit(limit)
    ).all()
    processed = 0
    for payment_id, order_id in candidates:
        order = db.scalar(select(Order).where(Order.id == order_id).with_for_update(skip_locked=True))
        if order is None:
            db.rollback()
            continue
        payment = db.scalar(select(Payment).where(Payment.id == payment_id).with_for_update(skip_locked=True))
        if payment is None or payment.refund_amount is None:
            db.rollback()
            continue

        should_verify = payment.refund_status in {"INITIATED", "PROCESSING"} and bool(payment.refund_reference)
        if payment.refund_status == "SUBMITTING" and payment.refund_attempt_count >= MAX_REFUND_ATTEMPTS:
            payment.refund_status = "FAILED"
            payment.refund_error = payment.refund_error or "Refund request retry limit reached."
            _sync_ticket_refund_result(db, payment, order, current_time)
            db.commit()
            processed += 1
            continue
        if not should_verify and payment.refund_attempt_count >= MAX_REFUND_ATTEMPTS:
            payment.refund_status = "FAILED"
            payment.refund_error = payment.refund_error or "Refund request retry limit reached."
            _sync_ticket_refund_result(db, payment, order, current_time)
            db.commit()
            processed += 1
            continue

        previous_status = payment.refund_status
        transaction_reference = payment.transaction_id or ""
        refund_reference = payment.refund_reference or ""
        refund_amount = payment.refund_amount
        request_reference = payment.refund_request_reference or f"SV-REF-{payment.id.hex.upper()}"
        reason = payment.refund_reason or "Machine delivery was not sensor-confirmed within 60 seconds."
        order_number = order.order_number
        payment.refund_last_attempt_at = current_time
        if not should_verify:
            payment.refund_status = "SUBMITTING"
            payment.refund_attempt_count += 1
        db.commit()

        try:
            if should_verify:
                result = verify_chapa_refund(refund_reference)
            else:
                result = request_chapa_refund(
                    transaction_reference=transaction_reference,
                    amount=refund_amount,
                    request_reference=request_reference,
                    reason=reason,
                    order_number=order_number,
                )
        except ChapaRefundError as exc:
            order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
            payment = db.scalar(select(Payment).where(Payment.id == payment_id).with_for_update())
            if payment is not None:
                payment.refund_error = str(exc)[:1000]
                if should_verify:
                    payment.refund_status = previous_status
                elif payment.refund_attempt_count >= MAX_REFUND_ATTEMPTS:
                    payment.refund_status = "FAILED"
                else:
                    payment.refund_status = "PENDING"
                if order is not None:
                    _sync_ticket_refund_result(db, payment, order, current_time)
                db.commit()
            else:
                db.rollback()
            logger.warning("Chapa refund operation failed for payment %s: %s", payment_id, exc)
            processed += 1
            continue

        order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
        payment = db.scalar(select(Payment).where(Payment.id == payment_id).with_for_update())
        if payment is None or order is None:
            db.rollback()
            continue
        payment.refund_reference = result.reference
        payment.refund_status = result.status.upper()
        payment.refund_error = None
        if result.status == "refunded":
            payment.refunded_at = current_time
        _sync_ticket_refund_result(db, payment, order, current_time)
        db.commit()
        processed += 1
    return processed


def run_dispense_watchdog_once() -> tuple[int, int]:
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        expired = expire_due_paid_orders(db)
        refunds = process_pending_chapa_refunds(db)
        return expired, refunds
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
