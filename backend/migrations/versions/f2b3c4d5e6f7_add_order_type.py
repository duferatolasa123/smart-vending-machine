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
    # Batch mode keeps this migration compatible with SQLite development
    # databases while remaining valid for PostgreSQL production databases.
    bind = op.get_bind()
    order_columns = {
        column["name"] for column in sa.inspect(bind).get_columns("orders")
    }
    if "order_type" not in order_columns:
        op.add_column(
            "orders",
            sa.Column(
                "order_type",
                sa.String(length=30),
                nullable=True if bind.dialect.name == "sqlite" else False,
                server_default=None if bind.dialect.name == "sqlite" else "PRODUCT",
            ),
        )
    op.execute("UPDATE orders SET order_type = 'PRODUCT' WHERE order_type IS NULL")
    if bind.dialect.name != "sqlite":
        op.alter_column("orders", "order_type", server_default=None)


def downgrade() -> None:
    op.drop_column("orders", "order_type")
