"""phase2-f2a: performance_snapshots (insights)

Revision ID: k8f9a0b1c2d3
Revises: j7e8f9a0b1c2
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "k8f9a0b1c2d3"
down_revision: str | None = "j7e8f9a0b1c2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "performance_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=True),
        sa.Column("approval_id", sa.Uuid(), nullable=True),
        sa.Column("subject_type", sa.String(length=32), nullable=False),
        sa.Column("subject_id", sa.Uuid(), nullable=False),
        sa.Column("brand_id", sa.Uuid(), nullable=True),
        sa.Column("provider", sa.String(length=32), nullable=False,
                  server_default="upload-post"),
        sa.Column("profile_username", sa.String(length=120), nullable=True),
        sa.Column("platform", sa.String(length=32), nullable=False,
                  server_default="instagram"),
        sa.Column("request_id", sa.String(length=80), nullable=True),
        sa.Column("platform_post_id", sa.String(length=120), nullable=True),
        sa.Column("post_url", sa.String(length=500), nullable=True),
        sa.Column("metrics", postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'{}'::jsonb")),
        sa.Column("source", sa.String(length=32), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approval_id"], ["approvals.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_performance_snapshots_tenant_id", "performance_snapshots", ["tenant_id"])
    op.create_index("ix_performance_snapshots_approval_id", "performance_snapshots", ["approval_id"])
    op.create_index("ix_performance_snapshots_subject_id", "performance_snapshots", ["subject_id"])
    op.create_index("ix_performance_snapshots_brand_id", "performance_snapshots", ["brand_id"])
    op.create_index("ix_performance_snapshots_request_id", "performance_snapshots", ["request_id"])


def downgrade() -> None:
    op.drop_index("ix_performance_snapshots_request_id", table_name="performance_snapshots")
    op.drop_index("ix_performance_snapshots_brand_id", table_name="performance_snapshots")
    op.drop_index("ix_performance_snapshots_subject_id", table_name="performance_snapshots")
    op.drop_index("ix_performance_snapshots_approval_id", table_name="performance_snapshots")
    op.drop_index("ix_performance_snapshots_tenant_id", table_name="performance_snapshots")
    op.drop_table("performance_snapshots")
