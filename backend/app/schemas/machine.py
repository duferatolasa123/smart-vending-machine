
from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.schemas.common import BaseSchema, TimestampSchema


class MachineCreate(BaseSchema):
    machine_code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=2, max_length=150)
    location_description: str | None = None
    serial_number: str | None = Field(default=None, max_length=100)
    firmware_version: str | None = Field(default=None, max_length=50)
    is_active: bool = True


class MachineUpdate(BaseSchema):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    location_description: str | None = None
    firmware_version: str | None = Field(default=None, max_length=50)
    is_active: bool | None = None


class MachineHeartbeat(BaseSchema):
    firmware_version: str | None = Field(default=None, max_length=50)


class MachineResponse(TimestampSchema):
    id: UUID
    machine_code: str
    name: str
    location_description: str | None
    serial_number: str | None
    status: str
    is_active: bool
    is_for_sale: bool = True
    firmware_version: str | None
    last_seen_at: datetime | None


class CompanyMachineStatusResponse(TimestampSchema):
    """Technical machine data available to company status viewers."""

    id: UUID
    machine_code: str
    name: str
    status: str
    lifecycle_status: str
    is_active: bool
    firmware_version: str | None
    last_seen_at: datetime | None


class MachineCredentialResponse(BaseSchema):
    """One-time machine credential provisioning response."""

    machine_id: UUID
    machine_token: str


class CompanyAvailableMachineResponse(TimestampSchema):
    id: UUID
    machine_code: str
    name: str
    status: str
    lifecycle_status: str


class CompanyAdminResponse(TimestampSchema):
    id: UUID
    full_name: str
    email: str
    is_active: bool
    machine_id: UUID | None = None
    machine_name: str | None = None
    assignment_status: str | None = None


class CompanyMachineOwnerRequest(BaseSchema):
    owner_name: str = Field(min_length=2, max_length=150)
    owner_email: str = Field(min_length=3, max_length=255)


class CompanyMachineOwnerResponse(TimestampSchema):
    machine_id: UUID
    machine_code: str
    machine_name: str
    owner_admin_id: UUID | None = None
    owner_name: str | None = None
    owner_email: str | None = None
    ownership_status: str
    activation_token: str | None = None
