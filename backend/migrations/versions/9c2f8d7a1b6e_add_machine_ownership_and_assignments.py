"""add machine ownership lifecycle and admin assignments

Revision ID: 9c2f8d7a1b6e
Revises: f2c7a1b8e904
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "9c2f8d7a1b6e"
down_revision: Union[str, Sequence[str], None] = "f2c7a1b8e904"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add and backfill separately so SQLite can migrate existing rows safely.
    existing_columns = {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns("machines")
    }
    if "lifecycle_status" not in existing_columns:
        op.add_column(
            "machines",
            sa.Column(
                "lifecycle_status",
                sa.String(length=30),
                nullable=True,
                server_default="PREPARING",
            ),
        )
    op.execute(
        "UPDATE machines SET lifecycle_status = 'PREPARING' "
        "WHERE lifecycle_status IS NULL"
    )
    with op.batch_alter_table("machines") as batch_op:
        batch_op.create_check_constraint(
            "ck_machines_lifecycle_status_valid",
            (
                "lifecycle_status IN ("
                "'PREPARING', 'AVAILABLE', 'ORDERED', "
                "'PAYMENT_PENDING', 'SOLD', 'ACTIVE_OWNER_CONTROL', "
                "'TRANSFER_PENDING', 'RETIRED')"
            ),
        )
        batch_op.alter_column(
            "lifecycle_status",
            nullable=False,
            server_default=None,
        )

    op.create_table(
        "machine_ownerships",
        sa.Column("machine_id", sa.Uuid(), nullable=False),
        sa.Column("owner_admin_id", sa.Uuid(), nullable=False),
        sa.Column("source_order_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING', 'ACTIVE', 'TRANSFER_PENDING', 'ENDED')",
            name="ck_machine_ownerships_status_valid",
        ),
        sa.ForeignKeyConstraint(
            ["machine_id"], ["machines.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["owner_admin_id"], ["admins.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["source_order_id"], ["orders.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_machine_ownerships_machine_id",
        "machine_ownerships",
        ["machine_id"],
        unique=False,
    )
    op.create_index(
        "ix_machine_ownerships_owner_admin_id",
        "machine_ownerships",
        ["owner_admin_id"],
        unique=False,
    )
    op.create_index(
        "ix_machine_ownerships_source_order_id",
        "machine_ownerships",
        ["source_order_id"],
        unique=False,
    )
    op.create_index(
        "ix_machine_ownerships_status",
        "machine_ownerships",
        ["status"],
        unique=False,
    )
    op.create_index(
        "uq_machine_ownerships_current_machine",
        "machine_ownerships",
        ["machine_id"],
        unique=True,
        sqlite_where=sa.text(
            "status IN ('PENDING', 'ACTIVE', 'TRANSFER_PENDING')"
        ),
        postgresql_where=sa.text(
            "status IN ('PENDING', 'ACTIVE', 'TRANSFER_PENDING')"
        ),
    )

    op.create_table(
        "machine_admin_assignments",
        sa.Column("machine_id", sa.Uuid(), nullable=False),
        sa.Column("admin_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("permissions", sa.JSON(), nullable=False),
        sa.Column("invited_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('INVITED', 'ACTIVE', 'REVOKED', 'EXPIRED')",
            name="ck_machine_admin_assignments_status_valid",
        ),
        sa.ForeignKeyConstraint(
            ["machine_id"], ["machines.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["admin_id"], ["admins.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by_admin_id"], ["admins.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_machine_admin_assignments_machine_id",
        "machine_admin_assignments",
        ["machine_id"],
        unique=False,
    )
    op.create_index(
        "ix_machine_admin_assignments_admin_id",
        "machine_admin_assignments",
        ["admin_id"],
        unique=False,
    )
    op.create_index(
        "ix_machine_admin_assignments_assigned_by_admin_id",
        "machine_admin_assignments",
        ["assigned_by_admin_id"],
        unique=False,
    )
    op.create_index(
        "ix_machine_admin_assignments_status",
        "machine_admin_assignments",
        ["status"],
        unique=False,
    )
    op.create_index(
        "uq_machine_admin_assignments_current_admin",
        "machine_admin_assignments",
        ["machine_id", "admin_id"],
        unique=True,
        sqlite_where=sa.text("status IN ('INVITED', 'ACTIVE')"),
        postgresql_where=sa.text("status IN ('INVITED', 'ACTIVE')"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_machine_admin_assignments_current_admin",
        table_name="machine_admin_assignments",
    )
    op.drop_index(
        "ix_machine_admin_assignments_status",
        table_name="machine_admin_assignments",
    )
    op.drop_index(
        "ix_machine_admin_assignments_assigned_by_admin_id",
        table_name="machine_admin_assignments",
    )
    op.drop_index(
        "ix_machine_admin_assignments_admin_id",
        table_name="machine_admin_assignments",
    )
    op.drop_index(
        "ix_machine_admin_assignments_machine_id",
        table_name="machine_admin_assignments",
    )
    op.drop_table("machine_admin_assignments")

    op.drop_index(
        "uq_machine_ownerships_current_machine",
        table_name="machine_ownerships",
    )
    op.drop_index(
        "ix_machine_ownerships_status",
        table_name="machine_ownerships",
    )
    op.drop_index(
        "ix_machine_ownerships_source_order_id",
        table_name="machine_ownerships",
    )
    op.drop_index(
        "ix_machine_ownerships_owner_admin_id",
        table_name="machine_ownerships",
    )
    op.drop_index(
        "ix_machine_ownerships_machine_id",
        table_name="machine_ownerships",
    )
    op.drop_table("machine_ownerships")

    with op.batch_alter_table("machines") as batch_op:
        batch_op.drop_constraint(
            "ck_machines_lifecycle_status_valid",
            type_="check",
        )
        batch_op.drop_column("lifecycle_status")
