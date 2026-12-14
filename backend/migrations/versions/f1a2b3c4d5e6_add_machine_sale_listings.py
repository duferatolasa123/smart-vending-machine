"""add public vending machine sale listings

Revision ID: f1a2b3c4d5e6
Revises: e9f0a1b2c3d4
"""

from datetime import datetime, timezone
import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "e9f0a1b2c3d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "machine_sale_listings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("model_code", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("image_key", sa.String(length=100), nullable=False),
        sa.Column("specifications", sa.JSON(), nullable=False),
        sa.Column("is_published", sa.Boolean(), nullable=False),
        sa.Column("created_by_admin_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["created_by_admin_id"], ["admins.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("model_code"),
    )
    op.create_index("ix_machine_sale_listings_model_code", "machine_sale_listings", ["model_code"], unique=True)
    now = datetime.now(timezone.utc)
    op.bulk_insert(
        sa.table(
            "machine_sale_listings",
            sa.column("id", sa.Uuid()), sa.column("created_at", sa.DateTime(timezone=True)),
            sa.column("updated_at", sa.DateTime(timezone=True)), sa.column("model_code", sa.String()),
            sa.column("name", sa.String()), sa.column("description", sa.Text()), sa.column("price", sa.Numeric()),
            sa.column("currency", sa.String()), sa.column("image_key", sa.String()), sa.column("specifications", sa.JSON()),
            sa.column("is_published", sa.Boolean()),
        ),
        [{
            "id": uuid.uuid4(), "created_at": now, "updated_at": now,
            "model_code": "SMARTVEND-COMPACT", "name": "SMARTVEND Compact",
            "description": "A compact cashless vending machine for offices, campuses, shops, and focused retail spaces.",
            "price": 50000, "currency": "ETB", "image_key": "smartvend-compact",
            "specifications": {
                "Payment": "Cashless checkout ready", "Capacity": "Configurable product layout",
                "Monitoring": "Remote machine monitoring", "Control": "Arduino-compatible dispense control",
                "Support": "Company setup and quotation support",
            }, "is_published": True,
        }],
    )


def downgrade() -> None:
    op.drop_index("ix_machine_sale_listings_model_code", table_name="machine_sale_listings")
    op.drop_table("machine_sale_listings")
