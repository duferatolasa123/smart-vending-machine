"""use optional verified payer contact for support reports

Revision ID: c6d7e8f901a2
Revises: b5c6d7e8f901
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "c6d7e8f901a2"
down_revision: Union[str, Sequence[str], None] = "b5c6d7e8f901"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {
        column["name"]: column
        for column in sa.inspect(bind).get_columns("support_tickets")
    }

    with op.batch_alter_table("support_tickets") as batch_op:
        if "customer_phone" not in columns:
            batch_op.add_column(
                sa.Column("customer_phone", sa.String(length=30), nullable=True)
            )
        for name, length in (
            ("customer_name", 150),
            ("customer_email", 255),
            ("customer_phone", 30),
        ):
            if name in columns and not columns[name]["nullable"]:
                batch_op.alter_column(
                    name,
                    existing_type=sa.String(length=length),
                    nullable=True,
                )


def downgrade() -> None:
    bind = op.get_bind()
    columns = {
        column["name"]: column
        for column in sa.inspect(bind).get_columns("support_tickets")
    }
    if not columns:
        return

    # Older application versions expect contact fields to be non-null.
    op.execute(
        "UPDATE support_tickets SET customer_name = 'Customer' "
        "WHERE customer_name IS NULL"
    )
    op.execute(
        "UPDATE support_tickets SET customer_email = 'unknown@invalid.example' "
        "WHERE customer_email IS NULL"
    )
    if "customer_phone" in columns:
        op.execute(
            "UPDATE support_tickets SET customer_phone = 'Not provided' "
            "WHERE customer_phone IS NULL"
        )

    with op.batch_alter_table("support_tickets") as batch_op:
        for name, length in (
            ("customer_name", 150),
            ("customer_email", 255),
            ("customer_phone", 30),
        ):
            if name in columns:
                batch_op.alter_column(
                    name,
                    existing_type=sa.String(length=length),
                    nullable=False,
                )
