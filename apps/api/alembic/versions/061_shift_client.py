"""shift request and shift remember the client

Revision ID: 061
Revises: 060
Create Date: 2026-12-03

Staff can attach an existing client when requesting a shift. Approval copies
that client onto the official shift.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "061"
down_revision: Union[str, None] = "060"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("shift_requests", sa.Column("client_unit_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_shift_requests_client_unit_id",
        "shift_requests",
        "units",
        ["client_unit_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_shift_requests_client_unit_id", "shift_requests", ["client_unit_id"])
    op.add_column("shifts", sa.Column("client_unit_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_shifts_client_unit_id",
        "shifts",
        "units",
        ["client_unit_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_shifts_client_unit_id", "shifts", ["client_unit_id"])


def downgrade() -> None:
    op.drop_index("ix_shifts_client_unit_id", table_name="shifts")
    op.drop_constraint("fk_shifts_client_unit_id", "shifts", type_="foreignkey")
    op.drop_column("shifts", "client_unit_id")
    op.drop_index("ix_shift_requests_client_unit_id", table_name="shift_requests")
    op.drop_constraint("fk_shift_requests_client_unit_id", "shift_requests", type_="foreignkey")
    op.drop_column("shift_requests", "client_unit_id")
