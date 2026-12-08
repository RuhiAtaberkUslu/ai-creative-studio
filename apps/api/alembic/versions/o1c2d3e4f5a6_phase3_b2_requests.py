"""phase3-B2: content_requests (iş kalemi)

Revision ID: o1c2d3e4f5a6
Revises: n1b2c3d4e5f6
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "o1c2d3e4f5a6"
down_revision: str | None = "n1b2c3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_J = sa.text("'{}'::jsonb")


def upgrade() -> None:
    op.create_table(
        "content_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=True),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column("payload", postgresql.JSONB(), nullable=False, server_default=_J),
        sa.Column("meta", postgresql.JSONB(), nullable=False, server_default=_J),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_content_requests_tenant_id", "content_requests", ["tenant_id"])
    op.create_index("ix_content_requests_project_id", "content_requests", ["project_id"])
    op.create_index("ix_content_requests_kind", "content_requests", ["kind"])
    op.create_index("ix_content_requests_status", "content_requests", ["status"])


def downgrade() -> None:
    op.drop_table("content_requests")
