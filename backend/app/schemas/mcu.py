from datetime import datetime
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.common import BaseSchema


class RackPosition(BaseSchema):
    row_number: int = Field(ge=1, le=3)
    column_number: int = Field(ge=1, le=5)


class McuDispenseCommand(BaseSchema):
    job_id: UUID
    command_id: str
    machine_slot_id: UUID
    slot_code: str
    quantity: int = Field(gt=0)
    rack_positions: list[RackPosition] = Field(min_length=1, max_length=15)
    gantry_profile: str = "XY_GRAB_RELEASE_V1"
    x_position_mm: int = Field(ge=0, le=2000)
    y_position_mm: int = Field(ge=0, le=2000)
    pickup_height_mm: int = Field(ge=0, le=1000)
    sensor_timeout_seconds: int = Field(
        default=60,
        ge=1,
        le=60,
        description="Remaining total order-level window for sensor confirmation, not a per-item timeout.",
    )

    @model_validator(mode="after")
    def validate_rack_positions(self):
        if len(self.rack_positions) != self.quantity:
            raise ValueError("rack_positions must contain one exact cell per dispensed item.")
        positions = [(cell.row_number, cell.column_number) for cell in self.rack_positions]
        if len(set(positions)) != len(positions):
            raise ValueError("rack_positions must not contain duplicate cells.")
        return self


class McuDispenseResult(BaseSchema):
    command_id: str = Field(min_length=1, max_length=100)
    status: str = Field(min_length=1, max_length=30)
    sensor_confirmed: bool = False
    delivered_quantity: int | None = Field(default=None, ge=0, le=15)
    delivered_positions: list[RackPosition] = Field(default_factory=list, max_length=15)
    sensor_event_id: str | None = Field(default=None, max_length=100)
    error_code: str | None = Field(default=None, max_length=100)
    error_message: str | None = None
    completed_at: datetime | None = None


class McuDispenseProgress(BaseSchema):
    command_id: str = Field(min_length=1, max_length=100)
    delivered: int = Field(gt=0, le=15)
    total: int = Field(gt=0, le=15)
    row_number: int = Field(ge=1, le=3)
    column_number: int = Field(ge=1, le=5)
    sensor_event_id: str | None = Field(default=None, max_length=100)


class McuHeartbeatResponse(BaseSchema):
    machine_id: UUID
    status: str
    firmware_version: str | None
    last_seen_at: datetime
