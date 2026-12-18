"""credit note link to the original invoice

Revision ID: 070
Revises: 069
Create Date: 2026-12-19

A credit note may point at the charge invoice it was copied from.
The original invoice amounts and status stay unchanged.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "070"
down_revision: Union[str, None] = "069"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("tuition_invoices") as batch:
        batch.add_column(sa.Column("source_invoice_id", sa.Uuid(), nullable=True))
        batch.create_index("ix_tuition_invoices_source_invoice_id", ["source_invoice_id"])
        batch.create_foreign_key(
            "fk_tuition_invoices_source_invoice_id",
            "tuition_invoices",
            ["source_invoice_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("tuition_invoices") as batch:
        batch.drop_constraint("fk_tuition_invoices_source_invoice_id", type_="foreignkey")
        batch.drop_index("ix_tuition_invoices_source_invoice_id")
        batch.drop_column("source_invoice_id")
