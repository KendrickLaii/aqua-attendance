"""several approvers, HR review and history for timesheets

Existing single approvers are copied into the new link tables. The old columns
stay and keep mirroring the first approver.

Revision ID: 071
Revises: 070
Create Date: 2026-12-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "071"
down_revision: Union[str, None] = "070"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ENTRY_COLUMNS = (
    ("first_submitted_at", sa.DateTime(timezone=True)),
    ("reviewed_by_name", sa.String(255)),
    ("hr_reviewed_by_name", sa.String(255)),
    ("hr_reviewed_at", sa.DateTime(timezone=True)),
    ("hr_note", sa.Text()),
    ("entered_by_name", sa.String(255)),
    ("edited_by_name", sa.String(255)),
    ("submitted_by_name", sa.String(255)),
)


def _flag(name: str, default: bool = False) -> sa.Column:
    return sa.Column(name, sa.Boolean(), nullable=False, server_default=sa.true() if default else sa.false())


def upgrade() -> None:
    op.add_column("users", _flag("is_hr_reviewer"))
    op.add_column("users", _flag("hr_can_review_own"))
    op.add_column("staff_profiles", _flag("requires_timesheet", True))
    for name, kind in ENTRY_COLUMNS:
        op.add_column("timesheet_entries", sa.Column(name, kind, nullable=True))
    op.add_column(
        "timesheet_entries",
        sa.Column(
            "hr_reviewed_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL", name="fk_timesheet_entries_hr_reviewed_by_user_id"),
            nullable=True,
        ),
    )

    op.create_table(
        "staff_approvers",
        sa.Column("staff_id", sa.Uuid(), sa.ForeignKey("staff_profiles.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("approver_id", sa.Uuid(), sa.ForeignKey("units.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_staff_approvers_approver_id", "staff_approvers", ["approver_id"])
    op.create_table(
        "timesheet_entry_approvers",
        sa.Column("entry_id", sa.Uuid(), sa.ForeignKey("timesheet_entries.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("approver_id", sa.Uuid(), sa.ForeignKey("units.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_timesheet_entry_approvers_approver_id", "timesheet_entry_approvers", ["approver_id"])
    op.create_table(
        "timesheet_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("entry_id", sa.Uuid(), nullable=False),
        sa.Column("staff_unit_id", sa.Uuid(), sa.ForeignKey("units.id", ondelete="CASCADE"), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_name", sa.String(255), nullable=False),
        _flag("on_behalf"),
        _flag("self_review"),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("summary", sa.String(255), nullable=True),
        sa.Column("changes", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_timesheet_events_entry_id", "timesheet_events", ["entry_id"])
    op.create_index("ix_timesheet_events_staff_date", "timesheet_events", ["staff_unit_id", "work_date"])
    op.create_table(
        "job_settings",
        sa.Column("key", sa.String(50), primary_key=True),
        sa.Column("value", sa.String(255), nullable=False),
    )

    op.execute(
        "INSERT INTO staff_approvers (staff_id, approver_id, sort_order) "
        "SELECT id, default_approver_id, 0 FROM staff_profiles WHERE default_approver_id IS NOT NULL"
    )
    op.execute(
        "INSERT INTO timesheet_entry_approvers (entry_id, approver_id, sort_order) "
        "SELECT id, approver_unit_id, 0 FROM timesheet_entries WHERE approver_unit_id IS NOT NULL"
    )
    op.execute("UPDATE timesheet_entries SET first_submitted_at = submitted_at WHERE submitted_at IS NOT NULL")
    op.execute(
        "UPDATE timesheet_entries SET reviewed_by_name = "
        "(SELECT COALESCE(NULLIF(users.full_name, ''), users.username) FROM users "
        "WHERE users.id = timesheet_entries.reviewed_by_user_id) "
        "WHERE reviewed_by_user_id IS NOT NULL"
    )
    op.execute(
        "UPDATE timesheet_entries SET entered_by_name = "
        "(SELECT COALESCE(NULLIF(users.full_name, ''), users.username) FROM users "
        "WHERE users.id = timesheet_entries.entered_by_user_id "
        "AND (users.staff_unit_id IS NULL OR users.staff_unit_id <> timesheet_entries.staff_unit_id)) "
        "WHERE entered_by_user_id IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_table("job_settings")
    op.drop_table("timesheet_events")
    op.drop_table("timesheet_entry_approvers")
    op.drop_table("staff_approvers")
    op.drop_column("timesheet_entries", "hr_reviewed_by_user_id")
    for name, _kind in reversed(ENTRY_COLUMNS):
        op.drop_column("timesheet_entries", name)
    op.drop_column("staff_profiles", "requires_timesheet")
    op.drop_column("users", "hr_can_review_own")
    op.drop_column("users", "is_hr_reviewer")
