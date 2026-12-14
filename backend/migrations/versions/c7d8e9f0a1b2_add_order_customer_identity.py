"""add purchaser identity to orders

Revision ID: c7d8e9f0a1b2
Revises: a1b2c3d4e5f6
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c7d8e9f0a1b2"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("customer_name", sa.String(150), nullable=True))
    op.add_column("orders", sa.Column("customer_email", sa.String(255), nullable=True))
    op.create_index("ix_orders_customer_email", "orders", ["customer_email"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_orders_customer_email", table_name="orders")
    op.drop_column("orders", "customer_email")
    op.drop_column("orders", "customer_name")
