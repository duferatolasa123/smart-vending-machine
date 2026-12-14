"""separate product and machine-sale orders

Revision ID: f2b3c4d5e6f7
Revises: f1a2b3c4d5e6
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "f2b3c4d5e6f7"
down_revision: Union[str, Sequence[str], None] = "f1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column(
            "order_type",
            sa.String(length=30),
            nullable=False,
            server_default="PRODUCT",
        ),
    )
    op.alter_column("orders", "order_type", server_default=None)


def downgrade() -> None:
    op.drop_column("orders", "order_type")
