"""add customer phone to orders

Revision ID: a6b7c8d9e0f1
Revises: f3c4d5e6f7a8
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "a6b7c8d9e0f1"
down_revision: Union[str, Sequence[str], None] = "f3c4d5e6f7a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("customer_phone", sa.String(length=30), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("orders", "customer_phone")
