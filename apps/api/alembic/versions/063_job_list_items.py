"""job management dropdown lists

One table holds every Job Management dropdown (grades, roles, categories,
phases, locations, HR statuses and non-chargeable activities). The API writes
the starting values the first time the lists are read.

Revision ID: 063
Revises: 062
Create Date: 2026-12-10
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "063"
down_revision: Union[str, None] = "062"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "job_list_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("list_key", sa.String(length=20), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=True),
        sa.Column("system_key", sa.String(length=40), nullable=True),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("is_chargeable", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["parent_id"], ["job_list_items.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("list_key", "label", name="uq_job_list_items_list_label"),
        sa.UniqueConstraint("list_key", "system_key", name="uq_job_list_items_list_system_key"),
        sa.UniqueConstraint("list_key", "code", name="uq_job_list_items_list_code"),
    )
    op.create_index("ix_job_list_items_list_key", "job_list_items", ["list_key"])
    op.create_index("ix_job_list_items_parent_id", "job_list_items", ["parent_id"])


def downgrade() -> None:
    op.drop_index("ix_job_list_items_parent_id", table_name="job_list_items")
    op.drop_index("ix_job_list_items_list_key", table_name="job_list_items")
    op.drop_table("job_list_items")
