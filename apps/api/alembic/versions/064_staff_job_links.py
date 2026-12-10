"""link logins to staff, add audit grade and default approver

Job Management needs to know which staff record a login belongs to
(one-to-one), each staff member's audit grade, and who approves their
non-chargeable time.

Revision ID: 064
Revises: 063
Create Date: 2026-12-10
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "064"
down_revision: Union[str, None] = "063"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("staff_unit_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_users_staff_unit_id_units", "units", ["staff_unit_id"], ["id"], ondelete="SET NULL"
        )
        batch.create_unique_constraint("uq_users_staff_unit_id", ["staff_unit_id"])

    with op.batch_alter_table("staff_profiles") as batch:
        batch.add_column(sa.Column("audit_grade_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("default_approver_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_staff_profiles_audit_grade_id_job_list_items",
            "job_list_items",
            ["audit_grade_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_foreign_key(
            "fk_staff_profiles_default_approver_id_units",
            "units",
            ["default_approver_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("staff_profiles") as batch:
        batch.drop_constraint("fk_staff_profiles_default_approver_id_units", type_="foreignkey")
        batch.drop_constraint("fk_staff_profiles_audit_grade_id_job_list_items", type_="foreignkey")
        batch.drop_column("default_approver_id")
        batch.drop_column("audit_grade_id")

    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("uq_users_staff_unit_id", type_="unique")
        batch.drop_constraint("fk_users_staff_unit_id_units", type_="foreignkey")
        batch.drop_column("staff_unit_id")
