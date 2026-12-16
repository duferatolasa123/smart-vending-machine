"""add uploaded images to machine sale listings

Revision ID: a1b2c3d4e5f6
Revises: f3c4d5e6f7a8
"""

from alembic import op
import sqlalchemy as sa


revision = "a1b2c3d4e5f6"
down_revision = "f3c4d5e6f7a8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "machine_sale_listings",
        sa.Column("image_data", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("machine_sale_listings", "image_data")
