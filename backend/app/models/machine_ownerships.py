from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.common import UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.admins import Admin
    from app.models.machines import Machine
    from app.models.orders import Order


class MachineOwnership(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "machine_ownerships"

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'ACTIVE', 'TRANSFER_PENDING', 'ENDED')",
            name="ck_machine_ownerships_status_valid",
        ),
        Index(
            "uq_machine_ownerships_current_machine",
            "machine_id",
            unique=True,
            sqlite_where=text(
                "status IN ('PENDING', 'ACTIVE', 'TRANSFER_PENDING')"
            ),
            postgresql_where=text(
                "status IN ('PENDING', 'ACTIVE', 'TRANSFER_PENDING')"
            ),
        ),
    )

    machine_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("machines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    owner_admin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("admins.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    source_order_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("orders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="PENDING",
        nullable=False,
        index=True,
    )

    effective_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    machine: Mapped["Machine"] = relationship(
        "Machine",
        foreign_keys=[machine_id],
        back_populates="ownerships",
    )

    owner: Mapped["Admin"] = relationship(
        "Admin",
        foreign_keys=[owner_admin_id],
    )

    source_order: Mapped["Order | None"] = relationship(
        "Order",
        foreign_keys=[source_order_id],
    )
