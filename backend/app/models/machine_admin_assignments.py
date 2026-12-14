from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    JSON,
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


class MachineAdminAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "machine_admin_assignments"

    __table_args__ = (
        CheckConstraint(
            "status IN ('INVITED', 'ACTIVE', 'REVOKED', 'EXPIRED')",
            name="ck_machine_admin_assignments_status_valid",
        ),
        Index(
            "uq_machine_admin_assignments_current_admin",
            "machine_id",
            "admin_id",
            unique=True,
            sqlite_where=text("status IN ('INVITED', 'ACTIVE')"),
            postgresql_where=text("status IN ('INVITED', 'ACTIVE')"),
        ),
    )

    machine_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("machines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    admin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("admins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    assigned_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("admins.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="INVITED",
        nullable=False,
        index=True,
    )

    permissions: Mapped[list[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )

    invited_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    machine: Mapped["Machine"] = relationship(
        "Machine",
        foreign_keys=[machine_id],
        back_populates="admin_assignments",
    )

    admin: Mapped["Admin"] = relationship(
        "Admin",
        foreign_keys=[admin_id],
    )

    assigned_by: Mapped["Admin | None"] = relationship(
        "Admin",
        foreign_keys=[assigned_by_admin_id],
    )
