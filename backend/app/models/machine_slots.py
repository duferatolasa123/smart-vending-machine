
from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.common import UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.machines import Machine
    from app.models.products import Product


class MachineSlot(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "machine_slots"

    __table_args__ = (
        # Preserve original uniqueness rules.
        UniqueConstraint(
            "machine_id",
            "slot_code",
            name="uq_machine_slot_code",
        ),
        UniqueConstraint(
            "machine_id",
            "slot_number",
            name="uq_machine_slot_number",
        ),

        CheckConstraint(
            "slot_number > 0",
            name="ck_machine_slot_number_positive",
        ),
        CheckConstraint(
            "capacity > 0",
            name="ck_machine_slot_capacity_positive",
        ),
        CheckConstraint(
            "x_position_mm >= 0 AND y_position_mm >= 0 AND pickup_height_mm >= 0",
            name="ck_machine_slots_gantry_coordinates_nonnegative",
        ),
    )

    machine_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("machines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    slot_code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    slot_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Calibrated machine coordinates, in millimetres, for the XYZ gantry.
    x_position_mm: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    y_position_mm: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pickup_height_mm: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    product_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    capacity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    machine: Mapped["Machine"] = relationship(
        "Machine",
        back_populates="slots",
    )

    product: Mapped["Product | None"] = relationship(
        "Product",
    )

    def __repr__(self) -> str:
        return (
            f"<MachineSlot("
            f"slot_code={self.slot_code!r}, "
            f"slot_number={self.slot_number})>"
        )
