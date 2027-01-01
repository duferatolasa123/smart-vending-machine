"""add per-product 3x5 rack cells and dispense coordinates

Revision ID: g1h2i3j4k5l6
Revises: f3c4d5e6f7a8
"""

from typing import Sequence, Union
import uuid

import sqlalchemy as sa
from alembic import op


revision: str = "g1h2i3j4k5l6"
down_revision: Union[str, Sequence[str], None] = "f3c4d5e6f7a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("dispense_jobs", sa.Column("rack_positions", sa.JSON(), nullable=True))
    op.add_column("dispense_jobs", sa.Column("delivered_positions", sa.JSON(), nullable=True))
    with op.batch_alter_table("inventory_movements") as batch_op:
        batch_op.add_column(sa.Column("row_number", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("column_number", sa.Integer(), nullable=True))
        batch_op.create_check_constraint(
            "ck_inventory_movement_rack_position",
            "(row_number IS NULL AND column_number IS NULL) OR "
            "(row_number BETWEEN 1 AND 3 AND column_number BETWEEN 1 AND 5)",
        )
    op.create_table(
        "inventory_cells",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("inventory_id", sa.Uuid(), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("column_number", sa.Integer(), nullable=False),
        sa.Column("is_occupied", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.CheckConstraint("row_number BETWEEN 1 AND 3", name="ck_inventory_cell_row_range"),
        sa.CheckConstraint("column_number BETWEEN 1 AND 5", name="ck_inventory_cell_column_range"),
        sa.ForeignKeyConstraint(["inventory_id"], ["inventory.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("inventory_id", "row_number", "column_number", name="uq_inventory_cell_position"),
    )
    op.create_index("ix_inventory_cells_inventory_id", "inventory_cells", ["inventory_id"])
    op.execute(sa.text("UPDATE machine_slots SET capacity = 15"))
    bind = op.get_bind()
    inventory_table = sa.table(
        "inventory",
        sa.column("id", sa.Uuid()),
        sa.column("quantity", sa.Integer()),
    )
    cells_table = sa.table(
        "inventory_cells",
        sa.column("id", sa.Uuid()),
        sa.column("inventory_id", sa.Uuid()),
        sa.column("row_number", sa.Integer()),
        sa.column("column_number", sa.Integer()),
        sa.column("is_occupied", sa.Boolean()),
    )
    for inventory_id, quantity in bind.execute(sa.select(inventory_table.c.id, inventory_table.c.quantity)):
        if int(quantity or 0) > 15:
            raise RuntimeError(
                f"Inventory {inventory_id} has more than 15 items; reconcile it before applying the 3x5 rack migration."
            )
        occupied_count = min(max(int(quantity or 0), 0), 15)
        bind.execute(cells_table.insert(), [
            {
                "id": uuid.uuid4(),
                "inventory_id": inventory_id,
                "row_number": row,
                "column_number": column,
                "is_occupied": ((row - 1) * 5 + column) <= occupied_count,
            }
            for row in range(1, 4)
            for column in range(1, 6)
        ])


def downgrade() -> None:
    op.drop_index("ix_inventory_cells_inventory_id", table_name="inventory_cells")
    op.drop_table("inventory_cells")
    with op.batch_alter_table("inventory_movements") as batch_op:
        batch_op.drop_constraint("ck_inventory_movement_rack_position", type_="check")
        batch_op.drop_column("column_number")
        batch_op.drop_column("row_number")
    op.drop_column("dispense_jobs", "rack_positions")
    op.drop_column("dispense_jobs", "delivered_positions")
