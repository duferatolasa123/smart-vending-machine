import secrets
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.admins import Admin
from app.models.orders import Order
from app.models.support_tickets import SupportTicket
from app.schemas.support_ticket import SupportTicketCreate, SupportTicketResponse, SupportTicketUpdate
from app.security.dependencies import require_company_admin, require_company_viewer


router = APIRouter(prefix="/api", tags=["Customer Support"])
OPEN_STATUSES = {"OPEN", "UNDER_REVIEW", "REFUND_PENDING"}
ADMIN_STATUSES = OPEN_STATUSES | {"RESOLVED", "REFUNDED", "REJECTED"}


def _ticket_number() -> str:
    return f"SUP-{secrets.token_hex(5).upper()}"


@router.post("/support/tickets", response_model=SupportTicketResponse, status_code=status.HTTP_201_CREATED)
def create_support_ticket(
    ticket_data: SupportTicketCreate,
    db: Session = Depends(get_db),
) -> SupportTicketResponse:
    order = db.get(Order, ticket_data.order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")
    if order.status not in {"PAID", "COMPLETED", "PAYMENT_REVIEW", "REFUND_PENDING", "REFUNDED"}:
        raise HTTPException(status_code=409, detail="A support report can only be opened for a paid order.")
    existing = db.scalar(
        select(SupportTicket).where(
            SupportTicket.order_id == order.id,
            SupportTicket.status.in_(OPEN_STATUSES),
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail=f"A support ticket already exists: {existing.ticket_number}")

    ticket = SupportTicket(
        ticket_number=_ticket_number(),
        order_id=order.id,
        customer_name=(
            order.customer_name
            or (ticket_data.customer_name.strip() if ticket_data.customer_name else None)
        ),
        customer_email=(
            order.customer_email
            or (str(ticket_data.customer_email).lower() if ticket_data.customer_email else None)
        ),
        customer_phone=(
            order.customer_phone
            or (ticket_data.customer_phone.strip() if ticket_data.customer_phone else None)
        ),
        issue_type=ticket_data.issue_type.strip().upper(),
        description=(
            ticket_data.description.strip()
            if ticket_data.description
            else f"Kiosk support report: {ticket_data.issue_type.strip().upper().replace('_', ' ')}."
        ),
        requested_amount=order.total_amount,
        currency=order.currency,
        status="OPEN",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return SupportTicketResponse.model_validate(ticket)


@router.get("/company/support/tickets", response_model=list[SupportTicketResponse])
def list_support_tickets(
    db: Session = Depends(get_db),
    _admin: Admin = Depends(require_company_viewer),
) -> list[SupportTicketResponse]:
    tickets = db.scalars(select(SupportTicket).order_by(SupportTicket.created_at.desc())).all()
    return [SupportTicketResponse.model_validate(ticket) for ticket in tickets]


@router.patch("/company/support/tickets/{ticket_id}", response_model=SupportTicketResponse)
def update_support_ticket(
    ticket_id: UUID,
    update: SupportTicketUpdate,
    db: Session = Depends(get_db),
    admin: Admin = Depends(require_company_admin),
) -> SupportTicketResponse:
    ticket = db.get(SupportTicket, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Support ticket not found.")
    new_status = update.status.strip().upper()
    if new_status not in ADMIN_STATUSES:
        raise HTTPException(status_code=422, detail="Unsupported support ticket status.")
    if new_status == "REFUNDED" and not (update.refund_reference or ticket.refund_reference):
        raise HTTPException(status_code=422, detail="A refund provider reference is required before marking refunded.")
    ticket.status = new_status
    ticket.admin_note = update.admin_note.strip() if update.admin_note else None
    ticket.refund_reference = update.refund_reference.strip() if update.refund_reference else ticket.refund_reference
    ticket.resolved_by_admin_id = admin.id if new_status in {"RESOLVED", "REFUNDED", "REJECTED"} else None
    db.commit()
    db.refresh(ticket)
    return SupportTicketResponse.model_validate(ticket)
