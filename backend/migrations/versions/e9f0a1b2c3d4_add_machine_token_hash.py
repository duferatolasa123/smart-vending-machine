"""add per-machine credential hash

Revision ID: e9f0a1b2c3d4
Revises: d8e9f0a1b2c3
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e9f0a1b2c3d4"
down_revision: Union[str, Sequence[str], None] = "d8e9f0a1b2c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("machines", sa.Column("machine_token_hash", sa.String(64), nullable=True))
    op.create_index("ix_machines_machine_token_hash", "machines", ["machine_token_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_machines_machine_token_hash", table_name="machines")
    op.drop_column("machines", "machine_token_hash")
