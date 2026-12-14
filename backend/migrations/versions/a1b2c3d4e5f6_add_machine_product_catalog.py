"""add machine-specific product catalog and prices

Revision ID: a1b2c3d4e5f6
Revises: 9c2f8d7a1b6e
"""

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "9c2f8d7a1b6e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "machine_products",
        sa.Column("machine_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "price >= 0",
            name="ck_machine_products_price_nonnegative",
        ),
        sa.ForeignKeyConstraint(
            ["machine_id"], ["machines.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["product_id"], ["products.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "machine_id",
            "product_id",
            name="uq_machine_products_machine_product",
        ),
    )
    op.create_index(
        "ix_machine_products_machine_id",
        "machine_products",
        ["machine_id"],
        unique=False,
    )
    op.create_index(
        "ix_machine_products_product_id",
        "machine_products",
        ["product_id"],
        unique=False,
    )

    bind = op.get_bind()
    machine_slots = sa.table(
        "machine_slots",
        sa.column("machine_id", sa.Uuid()),
        sa.column("product_id", sa.Uuid()),
    )
    products = sa.table(
        "products",
        sa.column("id", sa.Uuid()),
        sa.column("price", sa.Numeric(precision=12, scale=2)),
    )
    machine_products = sa.table(
        "machine_products",
        sa.column("machine_id", sa.Uuid()),
        sa.column("product_id", sa.Uuid()),
        sa.column("price", sa.Numeric(precision=12, scale=2)),
        sa.column("is_active", sa.Boolean()),
        sa.column("id", sa.Uuid()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )

    existing_catalog = bind.execute(
        sa.select(
            machine_slots.c.machine_id,
            machine_slots.c.product_id,
            products.c.price,
        )
        .select_from(
            machine_slots.join(
                products,
                products.c.id == machine_slots.c.product_id,
            )
        )
        .where(machine_slots.c.product_id.is_not(None))
        .distinct()
    ).mappings()

    for row in existing_catalog:
        bind.execute(
            machine_products.insert().values(
                machine_id=row["machine_id"],
                product_id=row["product_id"],
                price=row["price"],
                is_active=True,
                id=uuid.uuid4(),
                created_at=sa.func.now(),
                updated_at=sa.func.now(),
            )
        )


def downgrade() -> None:
    op.drop_index("ix_machine_products_product_id", table_name="machine_products")
    op.drop_index("ix_machine_products_machine_id", table_name="machine_products")
    op.drop_table("machine_products")
