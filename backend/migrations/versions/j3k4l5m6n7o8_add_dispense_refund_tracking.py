"""track automatic refunds after unconfirmed dispensing

Revision ID: j3k4l5m6n7o8
Revises: i2j3k4l5m6n7, g1h2i3j4k5l6
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "j3k4l5m6n7o8"
down_revision: Union[str, Sequence[str], None] = (
    "i2j3k4l5m6n7",
    "g1h2i3j4k5l6",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("payments", sa.Column("refund_status", sa.String(length=30), nullable=True))
    op.add_column("payments", sa.Column("refund_amount", sa.Numeric(12, 2), nullable=True))
    op.add_column("payments", sa.Column("payer_name", sa.String(length=150), nullable=True))
    op.add_column("payments", sa.Column("payer_email", sa.String(length=255), nullable=True))
    op.add_column("payments", sa.Column("payer_phone", sa.String(length=30), nullable=True))
    op.add_column("payments", sa.Column("refund_request_reference", sa.String(length=150), nullable=True))
    op.add_column("payments", sa.Column("refund_reference", sa.String(length=150), nullable=True))
    op.add_column("payments", sa.Column("refund_reason", sa.Text(), nullable=True))
    op.add_column("payments", sa.Column("refund_error", sa.Text(), nullable=True))
    op.add_column("payments", sa.Column("refund_attempt_count", sa.Integer(), server_default="0", nullable=False))
    op.add_column("payments", sa.Column("refund_requested_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("payments", sa.Column("refund_last_attempt_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("payments", sa.Column("refunded_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_payments_refund_status", "payments", ["refund_status"])
    op.create_index("ix_payments_payer_email", "payments", ["payer_email"])
    op.create_index("uq_payments_refund_request_reference", "payments", ["refund_request_reference"], unique=True)
    op.create_index("uq_payments_refund_reference", "payments", ["refund_reference"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_payments_refund_reference", table_name="payments")
    op.drop_index("uq_payments_refund_request_reference", table_name="payments")
    op.drop_index("ix_payments_payer_email", table_name="payments")
    op.drop_index("ix_payments_refund_status", table_name="payments")
    op.drop_column("payments", "refunded_at")
    op.drop_column("payments", "refund_last_attempt_at")
    op.drop_column("payments", "refund_requested_at")
    op.drop_column("payments", "refund_attempt_count")
    op.drop_column("payments", "refund_error")
    op.drop_column("payments", "refund_reason")
    op.drop_column("payments", "refund_reference")
    op.drop_column("payments", "refund_request_reference")
    op.drop_column("payments", "refund_amount")
    op.drop_column("payments", "refund_status")
    op.drop_column("payments", "payer_phone")
    op.drop_column("payments", "payer_email")
    op.drop_column("payments", "payer_name")
