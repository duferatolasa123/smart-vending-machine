"""remove per-slot motor channel for XYZ gantry dispensing

Revision ID: b5c6d7e8f901
Revises: d4e5f6a7b8c9
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "b5c6d7e8f901"
down_revision: Union[str, Sequence[str], None] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS trg_machine_slots_motor_channel_insert")
        op.execute("DROP TRIGGER IF EXISTS trg_machine_slots_motor_channel_update")

    inspector = sa.inspect(bind)
    indexes = {
        index["name"]
        for index in inspector.get_indexes("machine_slots")
        if index.get("name")
    }
    checks = {
        constraint.get("name")
        for constraint in inspector.get_check_constraints("machine_slots")
    }

    if "uq_machine_slots_machine_motor_channel" in indexes:
        op.drop_index(
            "uq_machine_slots_machine_motor_channel",
            table_name="machine_slots",
        )

    with op.batch_alter_table("machine_slots") as batch_op:
        if "ck_machine_slots_motor_channel" in checks:
            batch_op.drop_constraint(
                "ck_machine_slots_motor_channel",
                type_="check",
            )
        batch_op.drop_column("motor_channel")


def downgrade() -> None:
    with op.batch_alter_table("machine_slots") as batch_op:
        batch_op.add_column(sa.Column("motor_channel", sa.Integer(), nullable=True))
        batch_op.create_check_constraint(
            "ck_machine_slots_motor_channel",
            "motor_channel IS NULL OR (motor_channel >= 1 AND motor_channel <= 6)",
        )

    op.create_index(
        "uq_machine_slots_machine_motor_channel",
        "machine_slots",
        ["machine_id", "motor_channel"],
        unique=True,
    )
