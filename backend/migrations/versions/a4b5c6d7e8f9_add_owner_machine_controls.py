"""add owner machine operational controls

Revision ID: a4b5c6d7e8f9
Revises: f3c4d5e6f7a8
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "a4b5c6d7e8f9"
down_revision: Union[str, Sequence[str], None] = "f3c4d5e6f7a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("machines") as batch_op:
        batch_op.add_column(
            sa.Column("operational_status", sa.String(length=30), nullable=False, server_default="ACTIVE")
        )
        batch_op.create_check_constraint(
            "ck_machines_operational_status_valid",
            "operational_status IN ('ACTIVE', 'PAUSED', 'OUT_OF_SERVICE')",
        )


def downgrade() -> None:
    with op.batch_alter_table("machines") as batch_op:
        batch_op.drop_constraint("ck_machines_operational_status_valid", type_="check")
        batch_op.drop_column("operational_status")
