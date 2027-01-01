"""merge machine-location and support-ticket migration branches

Revision ID: i2j3k4l5m6n7
Revises: h1i2j3k4l5m6, f3c4d5e6f7a8
"""

from typing import Sequence, Union


revision: str = "i2j3k4l5m6n7"
down_revision: Union[str, Sequence[str], None] = (
    "h1i2j3k4l5m6",
    "f3c4d5e6f7a8",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
