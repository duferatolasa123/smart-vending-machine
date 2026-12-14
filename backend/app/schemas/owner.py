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
    lifecycle_status: str
    is_active: bool
    firmware_version: str | None
    last_seen_at: datetime | None


class OwnerCatalogProductResponse(TimestampSchema):
    """A product configured for one machine."""

    machine_id: UUID
    product_id: UUID
    name: str
    sku: str
    description: str | None
    price: Decimal
    image_path: str | None
    is_active: bool


class OwnerCatalogProductUpdate(BaseSchema):
    price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
    )
    is_active: bool | None = None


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
