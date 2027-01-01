
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from app.schemas.mcu import RackPosition


class DispenseCommand(BaseModel):
    """
    Authorized command sent from the backend
    through the Raspberry Pi to the motor controller.

    The gantry coordinates and quantity come from the machine-slot
    and order configuration, never from customer-supplied commands.
    """

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    protocol_version: Literal["1.0", "2.0"] = "2.0"

    command_id: str = Field(
        min_length=1,
        max_length=100,
    )

    dispense_job_id: UUID

    machine_id: UUID

    order_item_id: UUID

    machine_slot_id: UUID

    slot_code: str = Field(
        min_length=1,
        max_length=50,
    )

    quantity: int = Field(
        gt=0,
    )

    rack_positions: list[RackPosition] = Field(min_length=1, max_length=15)

    gantry_profile: Literal["XY_GRAB_RELEASE_V1"] = "XY_GRAB_RELEASE_V1"
    x_position_mm: int = Field(ge=0, le=2000)
    y_position_mm: int = Field(ge=0, le=2000)
    pickup_height_mm: int = Field(ge=0, le=1000)

    issued_at: datetime

    expires_at: datetime

    @model_validator(mode="after")
    def validate_rack_positions(self):
        if len(self.rack_positions) != self.quantity:
            raise ValueError("rack_positions must contain one exact cell per dispensed item.")
        positions = [(cell.row_number, cell.column_number) for cell in self.rack_positions]
        if len(set(positions)) != len(positions):
            raise ValueError("rack_positions must not contain duplicate cells.")
        return self

    @model_validator(mode="after")
    def validate_command_timestamps(self):
        if (
            self.issued_at.tzinfo is None
            or self.issued_at.utcoffset() is None
        ):
            raise ValueError(
                "issued_at must include a timezone."
            )

        if (
            self.expires_at.tzinfo is None
            or self.expires_at.utcoffset() is None
        ):
            raise ValueError(
                "expires_at must include a timezone."
            )

        if self.expires_at <= self.issued_at:
            raise ValueError(
                "expires_at must be later than issued_at."
            )

        return self
