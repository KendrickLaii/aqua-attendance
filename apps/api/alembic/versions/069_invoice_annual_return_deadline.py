"""annual return deadline on a tuition invoice

Revision ID: 069
Revises: 068
Create Date: 2026-12-14

ABC debit notes print a late-filing reminder only when this date is set.
It is not the invoice issue date.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "069"
down_revision: Union[str, None] = "068"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("tuition_invoices") as batch:
        batch.add_column(sa.Column("annual_return_deadline", sa.Date(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("tuition_invoices") as batch:
        batch.drop_column("annual_return_deadline")
