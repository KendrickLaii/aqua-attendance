"""job management timesheet entries

One row per staff member, work date and Job (or non-chargeable activity),
with normal and OT hours, the grade at the time, and the review fields.

Revision ID: 066
Revises: 065
Create Date: 2026-12-10
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "066"
down_revision: Union[str, None] = "065"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "timesheet_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("staff_unit_id", sa.Uuid(), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("activity_id", sa.Uuid(), nullable=True),
        sa.Column("role_id", sa.Uuid(), nullable=True),
        sa.Column("phase_id", sa.Uuid(), nullable=True),
        sa.Column("work_location_id", sa.Uuid(), nullable=True),
        sa.Column("audit_grade_id", sa.Uuid(), nullable=True),
        sa.Column("normal_hours", sa.Numeric(4, 1), nullable=False),
        sa.Column("ot_hours", sa.Numeric(4, 1), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approver_unit_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("hr_status_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["staff_unit_id"], ["units.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["category_id"], ["job_list_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["activity_id"], ["job_list_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["role_id"], ["job_list_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["phase_id"], ["job_list_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["work_location_id"], ["job_list_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["audit_grade_id"], ["job_list_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["approver_unit_id"], ["units.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["hr_status_id"], ["job_list_items.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_timesheet_entries_staff_date", "timesheet_entries", ["staff_unit_id", "work_date"])
    op.create_index("ix_timesheet_entries_job_id", "timesheet_entries", ["job_id"])
    op.create_index("ix_timesheet_entries_status", "timesheet_entries", ["status"])
    op.create_index("ix_timesheet_entries_approver_unit_id", "timesheet_entries", ["approver_unit_id"])


def downgrade() -> None:
    op.drop_index("ix_timesheet_entries_approver_unit_id", table_name="timesheet_entries")
    op.drop_index("ix_timesheet_entries_status", table_name="timesheet_entries")
    op.drop_index("ix_timesheet_entries_job_id", table_name="timesheet_entries")
    op.drop_index("ix_timesheet_entries_staff_date", table_name="timesheet_entries")
    op.drop_table("timesheet_entries")
