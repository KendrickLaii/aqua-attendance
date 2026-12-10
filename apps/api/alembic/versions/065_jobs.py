"""job management jobs

One row per audit engagement: a Client, the Team that runs it, the
engagement partner, EQR and manager (staff), budget hours and report date.
The HKSA 230 archiving deadline (report date + 60 days) is computed, not stored.

Revision ID: 065
Revises: 064
Create Date: 2026-12-10
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "065"
down_revision: Union[str, None] = "064"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("client_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("engagement", sa.String(length=255), nullable=False),
        sa.Column("entity_category", sa.String(length=20), nullable=False),
        sa.Column("stock_code", sa.String(length=50), nullable=True),
        sa.Column("year_end", sa.String(length=20), nullable=True),
        sa.Column("partner_id", sa.Uuid(), nullable=True),
        sa.Column("eqr_id", sa.Uuid(), nullable=True),
        sa.Column("manager_id", sa.Uuid(), nullable=True),
        sa.Column("budget_hours", sa.Numeric(8, 2), nullable=True),
        sa.Column("report_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["location_id"], ["locations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["client_id"], ["units.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["partner_id"], ["units.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["eqr_id"], ["units.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["manager_id"], ["units.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("location_id", "code", name="uq_jobs_location_code"),
    )
    op.create_index("ix_jobs_location_id", "jobs", ["location_id"])
    op.create_index("ix_jobs_client_id", "jobs", ["client_id"])
    op.create_index("ix_jobs_status", "jobs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_jobs_status", table_name="jobs")
    op.drop_index("ix_jobs_client_id", table_name="jobs")
    op.drop_index("ix_jobs_location_id", table_name="jobs")
    op.drop_table("jobs")
