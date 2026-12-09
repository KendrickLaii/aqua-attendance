"""one open draft tuition invoice per student, period, and team

CPA can bill the same student once per service team in a month. Aqua still
opens a single draft because every class uses the student's registered team.

Revision ID: 062
Revises: 061
Create Date: 2026-12-09
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "062"
down_revision: Union[str, None] = "061"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("tuition_invoices") as batch:
        batch.drop_index(
            "uq_tuition_invoices_unit_period",
            postgresql_where=sa.text("kind = 'tuition' AND status = 'draft'"),
            sqlite_where=sa.text("kind = 'tuition' AND status = 'draft'"),
        )
        batch.create_index(
            "uq_tuition_invoices_unit_period",
            ["unit_id", "period_start", "period_end", "location_id"],
            unique=True,
            postgresql_where=sa.text("kind = 'tuition' AND status = 'draft'"),
            sqlite_where=sa.text("kind = 'tuition' AND status = 'draft'"),
        )


def downgrade() -> None:
    with op.batch_alter_table("tuition_invoices") as batch:
        batch.drop_index(
            "uq_tuition_invoices_unit_period",
            postgresql_where=sa.text("kind = 'tuition' AND status = 'draft'"),
            sqlite_where=sa.text("kind = 'tuition' AND status = 'draft'"),
        )
        batch.create_index(
            "uq_tuition_invoices_unit_period",
            ["unit_id", "period_start", "period_end"],
            unique=True,
            postgresql_where=sa.text("kind = 'tuition' AND status = 'draft'"),
            sqlite_where=sa.text("kind = 'tuition' AND status = 'draft'"),
        )
