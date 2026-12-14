from __future__ import annotations

import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Numeric,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.common import UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.machines import Machine
    from app.models.products import Product


class MachineProduct(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Machine-specific catalog configuration for a global product."""

    __tablename__ = "machine_products"

    __table_args__ = (
        UniqueConstraint(
            "machine_id",
            "product_id",
            name="uq_machine_products_machine_product",
        ),
        CheckConstraint(
            "price >= 0",
            name="ck_machine_products_price_nonnegative",
        ),
    )

    machine_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("machines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    machine: Mapped["Machine"] = relationship("Machine")
    product: Mapped["Product"] = relationship("Product")
