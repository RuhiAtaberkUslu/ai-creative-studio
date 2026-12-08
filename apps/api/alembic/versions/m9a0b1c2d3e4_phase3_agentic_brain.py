"""phase3-A: account_strategies + agent_decisions (agentic beyin)

Revision ID: m9a0b1c2d3e4
Revises: k8f9a0b1c2d3
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "m9a0b1c2d3e4"
down_revision: str | None = "k8f9a0b1c2d3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_J = sa.text("'{}'::jsonb")
_L = sa.text("'[]'::jsonb")


def upgrade() -> None:
    op.create_table(
        "account_strategies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=True),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("brand_id", sa.Uuid(), nullable=True),
        sa.Column("goals", postgresql.JSONB(), nullable=False, server_default=_L),
        sa.Column("pillars", postgresql.JSONB(), nullable=False, server_default=_L),
        sa.Column("cadence", postgresql.JSONB(), nullable=False, server_default=_J),
        sa.Column("kpis", postgresql.JSONB(), nullable=False, server_default=_J),
        sa.Column("weights", postgresql.JSONB(), nullable=False, server_default=_J),
        sa.Column("autonomy", sa.String(length=4), nullable=False, server_default="L0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_account_strategies_project_id", "account_strategies", ["project_id"], unique=True)
    op.create_index("ix_account_strategies_tenant_id", "account_strategies", ["tenant_id"])
    op.create_index("ix_account_strategies_brand_id", "account_strategies", ["brand_id"])

    op.create_table(
        "agent_decisions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=True),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("run_id", sa.Uuid(), nullable=True),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("signals", postgresql.JSONB(), nullable=False, server_default=_J),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="proposed"),
        sa.Column("action", postgresql.JSONB(), nullable=False, server_default=_J),
        sa.Column("outcome", postgresql.JSONB(), nullable=False, server_default=_J),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["run_id"], ["agent_runs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_decisions_project_id", "agent_decisions", ["project_id"])
    op.create_index("ix_agent_decisions_run_id", "agent_decisions", ["run_id"])
    op.create_index("ix_agent_decisions_kind", "agent_decisions", ["kind"])
    op.create_index("ix_agent_decisions_status", "agent_decisions", ["status"])
    op.create_index("ix_agent_decisions_tenant_id", "agent_decisions", ["tenant_id"])


def downgrade() -> None:
    op.drop_table("agent_decisions")
    op.drop_table("account_strategies")
