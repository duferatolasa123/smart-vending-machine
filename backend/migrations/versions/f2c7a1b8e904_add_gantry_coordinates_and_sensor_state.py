"""add XY gantry coordinates and persisted sensor state

Revision ID: f2c7a1b8e904
Revises: d281a095f1c4
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f2c7a1b8e904"
down_revision: Union[str, Sequence[str], None] = "d281a095f1c4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("machine_slots") as batch_op:
        batch_op.add_column(sa.Column("x_position_mm", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("y_position_mm", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("pickup_height_mm", sa.Integer(), nullable=False, server_default="0"))
        batch_op.create_check_constraint(
            "ck_machine_slots_gantry_coordinates_nonnegative",
            "x_position_mm >= 0 AND y_position_mm >= 0 AND pickup_height_mm >= 0",
        )
        batch_op.alter_column("x_position_mm", server_default=None)
        batch_op.alter_column("y_position_mm", server_default=None)
        batch_op.alter_column("pickup_height_mm", server_default=None)

    with op.batch_alter_table("dispense_jobs") as batch_op:
        batch_op.add_column(sa.Column("sensor_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column("sensor_event_id", sa.String(length=100), nullable=True))
        batch_op.alter_column("sensor_confirmed", server_default=None)


def downgrade() -> None:
    with op.batch_alter_table("dispense_jobs") as batch_op:
        batch_op.drop_column("sensor_event_id")
        batch_op.drop_column("sensor_confirmed")
    with op.batch_alter_table("machine_slots") as batch_op:
        batch_op.drop_constraint("ck_machine_slots_gantry_coordinates_nonnegative", type_="check")
        batch_op.drop_column("pickup_height_mm")
        batch_op.drop_column("y_position_mm")
        batch_op.drop_column("x_position_mm")
