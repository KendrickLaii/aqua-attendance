"""firm grades that manage a team, and who entered each timesheet line

Staff whose Firm Grade has can_supervise see and fill in timesheets for their
team without an admin login. entered_by_user_id records who typed a line when a
manager fills it in for someone else.

Revision ID: 068
Revises: 067
Create Date: 2026-12-11
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "068"
down_revision: Union[str, None] = "067"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SUPERVISING_GRADES = (
    "Partner / Practising Director",
    "EQCR / Technical Partner",
    "Audit Director",
    "Senior Audit Manager",
    "Audit Manager",
)


def upgrade() -> None:
    op.add_column(
        "job_list_items",
        sa.Column("can_supervise", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "timesheet_entries",
        sa.Column(
            "entered_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL", name="fk_timesheet_entries_entered_by_user_id"),
            nullable=True,
        ),
    )
    items = sa.table("job_list_items", sa.column("list_key", sa.String), sa.column("label", sa.String), sa.column("can_supervise", sa.Boolean))
    op.execute(
        items.update()
        .where(items.c.list_key == "grade", items.c.label.in_(SUPERVISING_GRADES))
        .values(can_supervise=True)
    )


def downgrade() -> None:
    op.drop_column("timesheet_entries", "entered_by_user_id")
    op.drop_column("job_list_items", "can_supervise")
