from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.inventory import Inventory


class InventoryCell(Base):
    """One physical item position in a product's 3x5 rack matrix."""

    __tablename__ = "inventory_cells"
    __table_args__ = (
        UniqueConstraint("inventory_id", "row_number", "column_number", name="uq_inventory_cell_position"),
        CheckConstraint("row_number BETWEEN 1 AND 3", name="ck_inventory_cell_row_range"),
        CheckConstraint("column_number BETWEEN 1 AND 5", name="ck_inventory_cell_column_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    inventory_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inventory.id", ondelete="CASCADE"), nullable=False, index=True
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    column_number: Mapped[int] = mapped_column(Integer, nullable=False)
    is_occupied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    inventory: Mapped["Inventory"] = relationship("Inventory", back_populates="cells")
