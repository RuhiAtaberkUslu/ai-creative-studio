"""phase1-p5: content calendar items

Revision ID: h5d6e7f8a9b0
Revises: g4c5d6e7f8a9
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "h5d6e7f8a9b0"
down_revision: str | None = "g4c5d6e7f8a9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "calendar_items",
        sa.Column("tenant_id", sa.Uuid(), nullable=True),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("agent_run_id", sa.Uuid(), nullable=True),
        sa.Column("tour_id", sa.Uuid(), nullable=True),
        sa.Column("design_id", sa.Uuid(), nullable=True),
        sa.Column("approval_id", sa.Uuid(), nullable=True),
        sa.Column("task_index", sa.Integer(), nullable=True),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("format", sa.String(length=16), nullable=True),
        sa.Column("scheduled_for", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="planned"),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="agent"),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("meta", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["agent_run_id"], ["agent_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["tour_id"], ["tours.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["design_id"], ["designs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approval_id"], ["approvals.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_calendar_items_tenant_id", "calendar_items", ["tenant_id"])
    op.create_index("ix_calendar_items_project_id", "calendar_items", ["project_id"])
    op.create_index("ix_calendar_items_agent_run_id", "calendar_items", ["agent_run_id"])
    op.create_index("ix_calendar_items_scheduled_for", "calendar_items", ["scheduled_for"])
    op.create_index("ix_calendar_items_status", "calendar_items", ["status"])


def downgrade() -> None:
    op.drop_index("ix_calendar_items_status", table_name="calendar_items")
    op.drop_index("ix_calendar_items_scheduled_for", table_name="calendar_items")
    op.drop_index("ix_calendar_items_agent_run_id", table_name="calendar_items")
    op.drop_index("ix_calendar_items_project_id", table_name="calendar_items")
    op.drop_index("ix_calendar_items_tenant_id", table_name="calendar_items")
    op.drop_table("calendar_items")
