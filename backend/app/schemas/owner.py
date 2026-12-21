from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import EmailStr, Field

from app.schemas.common import BaseSchema, TimestampSchema


class OwnerMachineStatusResponse(TimestampSchema):
    """Machine status visible to an owner or assigned machine viewer."""

    id: UUID
    machine_code: str
    name: str
    location_description: str | None
    serial_number: str | None
    status: str
    operational_status: str = "ACTIVE"
    lifecycle_status: str
    is_active: bool
    firmware_version: str | None
    last_seen_at: datetime | None


class OwnerMachineOperationalStatusUpdate(BaseSchema):
    operational_status: str = Field(pattern="^(ACTIVE|PAUSED|OUT_OF_SERVICE)$")


class OwnerMachineTimelineEntry(BaseSchema):
    id: str
    kind: str
    event_type: str
    severity: str
    title: str
    detail: str | None = None
    occurred_at: datetime


class OwnerCatalogProductResponse(TimestampSchema):
    """A product configured for one machine."""

    machine_id: UUID
    product_id: UUID
    slot_id: UUID | None = None
    category_id: UUID
    name: str
    sku: str
    description: str | None
    price: Decimal
    image_path: str | None
    image_data: str | None = None
    available_quantity: int = 0
    capacity: int = 0
    is_active: bool


class OwnerCatalogProductUpdate(BaseSchema):
    category_id: UUID | None = None
    name: str | None = Field(default=None, min_length=2, max_length=150)
    sku: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = None
    price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
    )
    is_active: bool | None = None
    image_data: str | None = Field(default=None, max_length=2_000_000)


class OwnerCatalogProductCreate(BaseSchema):
    slot_id: UUID
    category_id: UUID
    name: str = Field(min_length=2, max_length=150)
    sku: str = Field(min_length=1, max_length=80)
    description: str | None = None
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    image_data: str | None = Field(default=None, max_length=2_000_000)
    image_path: str | None = Field(default=None, max_length=500)


class OwnerSalesSummaryResponse(BaseSchema):
    machine_id: UUID
    order_count: int
    paid_order_count: int
    gross_revenue: Decimal
    currency: str


class MachineAdminInviteRequest(BaseSchema):
    admin_email: EmailStr
    permissions: list[str] = Field(min_length=1)


class OwnerTransferRequest(BaseSchema):
    owner_name: str = Field(min_length=1, max_length=150)
    owner_email: EmailStr


class OwnerTransferResponse(BaseSchema):
    machine_id: UUID
    owner_admin_id: UUID
    owner_email: EmailStr
    ownership_status: str
    activation_token: str | None = None


class MachineAdminAssignmentResponse(TimestampSchema):
    id: UUID
    machine_id: UUID
    admin_id: UUID
    admin_full_name: str
    admin_email: EmailStr
    status: str
    permissions: list[str]
    invited_at: datetime | None
    accepted_at: datetime | None
    revoked_at: datetime | None
    activation_token: str | None = None
