from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import EmailStr, Field

from app.schemas.common import BaseSchema, TimestampSchema


class SupportTicketCreate(BaseSchema):
    order_id: UUID
    customer_name: str | None = Field(default=None, min_length=2, max_length=150)
    customer_email: EmailStr | None = None
    customer_phone: str | None = Field(default=None, min_length=7, max_length=30)
    issue_type: str = Field(min_length=3, max_length=40)
    description: str | None = Field(default=None, min_length=10, max_length=2000)


class SupportTicketUpdate(BaseSchema):
    status: str = Field(min_length=3, max_length=30)
    admin_note: str | None = Field(default=None, max_length=2000)
    refund_reference: str | None = Field(default=None, max_length=150)


class SupportTicketResponse(TimestampSchema):
    id: UUID
    ticket_number: str
    order_id: UUID
    customer_name: str | None
    customer_email: EmailStr | None
    customer_phone: str | None
    issue_type: str
    description: str
    requested_amount: Decimal
    currency: str
    status: str
    admin_note: str | None
    refund_reference: str | None
    resolved_by_admin_id: UUID | None
    order_number: str | None = None
    machine_id: UUID | None = None
    machine_name: str | None = None


class OwnerSupportTicketUpdate(BaseSchema):
    """Status and resolution note an owner may record for their own machine."""

    status: Literal["OPEN", "UNDER_REVIEW", "REFUND_PENDING", "RESOLVED", "REFUNDED", "REJECTED"]
    admin_note: str | None = Field(default=None, max_length=2000)
