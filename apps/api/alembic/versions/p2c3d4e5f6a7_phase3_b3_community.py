"""phase3-B3: community_items (yorum/DM)

Revision ID: p2c3d4e5f6a7
Revises: o1c2d3e4f5a6
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "p2c3d4e5f6a7"
down_revision: str | None = "o1c2d3e4f5a6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_J = sa.text("'{}'::jsonb")


def upgrade() -> None:
    op.create_table(
        "community_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=True),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("platform", sa.String(length=32), nullable=False, server_default="instagram"),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("external_id", sa.String(length=200), nullable=False),
        sa.Column("parent_id", sa.String(length=200), nullable=True),
        sa.Column("author", sa.String(length=200), nullable=True),
        sa.Column("text", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="new"),
        sa.Column("draft_reply", sa.Text(), nullable=True),
        sa.Column("meta", postgresql.JSONB(), nullable=False, server_default=_J),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_community_items_tenant_id", "community_items", ["tenant_id"])
    op.create_index("ix_community_items_project_id", "community_items", ["project_id"])
    op.create_index("ix_community_items_kind", "community_items", ["kind"])
    op.create_index("ix_community_items_status", "community_items", ["status"])
    op.create_index("ix_community_items_external_id", "community_items", ["external_id"])


def downgrade() -> None:
    op.drop_table("community_items")
