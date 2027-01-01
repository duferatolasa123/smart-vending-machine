
from uuid import UUID

from pydantic import Field

from app.schemas.common import BaseSchema, TimestampSchema


class InventoryCellResponse(BaseSchema):
    row_number: int = Field(ge=1, le=3)
    column_number: int = Field(ge=1, le=5)
    is_occupied: bool


class InventoryResponse(TimestampSchema):
    id: UUID
    machine_slot_id: UUID
    product_id: UUID | None = None
    product_name: str | None = None
    quantity: int = Field(ge=0)
    reserved_quantity: int = Field(ge=0)
    available_quantity: int = Field(ge=0)
    capacity: int = Field(default=15, ge=0)
    cells: list[InventoryCellResponse] = Field(default_factory=list)


class InventoryAdjustment(BaseSchema):
    """Internal inventory adjustment request."""

    quantity_changed: int
    movement_type: str = Field(min_length=1, max_length=30)
    unit_cost: float | None = Field(default=None, ge=0)
    reference: str | None = Field(default=None, max_length=100)
    notes: str | None = None


class InventoryCellAdjustment(BaseSchema):
    is_occupied: bool
    movement_type: str = Field(default="OWNER_ADJUSTMENT", min_length=1, max_length=30)
    notes: str | None = None
