"""add one-time owner activation fields

Revision ID: d8e9f0a1b2c3
Revises: c7d8e9f0a1b2
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d8e9f0a1b2c3"
down_revision: Union[str, Sequence[str], None] = "c7d8e9f0a1b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("admins", sa.Column("activation_token_hash", sa.String(64), nullable=True))
    op.add_column("admins", sa.Column("activation_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("admins", sa.Column("password_set_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_admins_activation_token_hash", "admins", ["activation_token_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_admins_activation_token_hash", table_name="admins")
    op.drop_column("admins", "password_set_at")
    op.drop_column("admins", "activation_expires_at")
    op.drop_column("admins", "activation_token_hash")
