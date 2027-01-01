"""add GPS coordinates to machine locations

Revision ID: h1i2j3k4l5m6
Revises: d7e8f901a2b3
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "h1i2j3k4l5m6"
down_revision: Union[str, Sequence[str], None] = "d7e8f901a2b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("machines", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("machines", sa.Column("longitude", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("machines", "longitude")
    op.drop_column("machines", "latitude")
