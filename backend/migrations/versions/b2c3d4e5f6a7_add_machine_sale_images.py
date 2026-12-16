"""add uploaded images to machine sale listings

Revision ID: b2c3d4e5f6a7
Revises: a6b7c8d9e0f1
"""

from alembic import op
import sqlalchemy as sa


revision = "b2c3d4e5f6a7"
down_revision = "a6b7c8d9e0f1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "machine_sale_listings",
        sa.Column("image_data", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("machine_sale_listings", "image_data")
