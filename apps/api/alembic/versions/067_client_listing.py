"""client entity category and HKEX stock code

CPA clients keep the listing on the client, so a new engagement can copy it.

Revision ID: 067
Revises: 066
Create Date: 2026-12-10
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "067"
down_revision: Union[str, None] = "066"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("student_profiles", sa.Column("entity_category", sa.String(length=20), nullable=True))
    op.add_column("student_profiles", sa.Column("stock_code", sa.String(length=50), nullable=True))


def downgrade() -> None:
    op.drop_column("student_profiles", "stock_code")
    op.drop_column("student_profiles", "entity_category")
