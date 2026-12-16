"""add machine sale visibility

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
"""

from alembic import op
import sqlalchemy as sa


revision = "c3d4e5f6a7b8"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "machines",
        sa.Column("is_for_sale", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.alter_column("machines", "is_for_sale", server_default=None)


def downgrade() -> None:
    op.drop_column("machines", "is_for_sale")
