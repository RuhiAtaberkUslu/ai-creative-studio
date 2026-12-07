"""phase1: approval lifecycle (state machine)

Revision ID: f3b4c5d6e7f8
Revises: e2a3b4c5d6e7
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f3b4c5d6e7f8"
down_revision: str | None = "e2a3b4c5d6e7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "approvals",
        sa.Column("state", sa.String(length=32), nullable=False, server_default="in_review"),
    )
    op.add_column("approvals", sa.Column("change_note", sa.Text(), nullable=True))
    op.add_column("approvals", sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("approvals", sa.Column("published_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("approvals", sa.Column("error", sa.Text(), nullable=True))
    op.create_index("ix_approvals_state", "approvals", ["state"])

    # Mevcut kayıtları duruma göre backfill et.
    op.execute("UPDATE approvals SET state = 'approved' WHERE status = 'approved'")
    op.execute("UPDATE approvals SET state = 'changes_requested' WHERE status = 'rejected'")
    op.execute("UPDATE approvals SET state = 'in_review' WHERE status = 'pending'")


def downgrade() -> None:
    op.drop_index("ix_approvals_state", table_name="approvals")
    op.drop_column("approvals", "error")
    op.drop_column("approvals", "published_at")
    op.drop_column("approvals", "scheduled_at")
    op.drop_column("approvals", "change_note")
    op.drop_column("approvals", "state")
