"""allow company-wide shift templates

A template with no location is shared by every team. Existing team templates
stay on their team.

Revision ID: 072
Revises: 071
Create Date: 2026-12-31
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "072"
down_revision: Union[str, None] = "071"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("shift_templates", "location_id", existing_type=sa.Uuid(), nullable=True)


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM shift_templates WHERE location_id IS NULL"))
    op.alter_column("shift_templates", "location_id", existing_type=sa.Uuid(), nullable=False)
