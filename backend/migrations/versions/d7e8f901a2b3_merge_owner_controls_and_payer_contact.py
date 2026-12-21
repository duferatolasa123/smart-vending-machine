"""merge owner controls and payer-contact migration branches

Revision ID: d7e8f901a2b3
Revises: a4b5c6d7e8f9, c6d7e8f901a2
"""

from typing import Sequence, Union


revision: str = "d7e8f901a2b3"
down_revision: Union[str, Sequence[str], None] = (
    "a4b5c6d7e8f9",
    "c6d7e8f901a2",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
