"""phase1: tenants + tenant_id (çok kiracılı iskelet)

Revision ID: d1f0a2b3c4d5
Revises: c864b5e62bf3
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "d1f0a2b3c4d5"
down_revision: str | None = "c864b5e62bf3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Varsayılan kiracı (mevcut Erova verisini bağlamak için sabit id).
DEFAULT_TENANT_ID = "00000000-0000-0000-0000-0000000000e0"
TENANT_TABLES = (
    "approvals",
    "brands",
    "designs",
    "media_files",
    "ai_jobs",
    "projects",
    "videos",
)


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("plan", sa.String(length=32), nullable=False, server_default="local"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column(
            "provider_settings",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "meta",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tenants_slug", "tenants", ["slug"], unique=True)

    for table in TENANT_TABLES:
        op.add_column(table, sa.Column("tenant_id", sa.Uuid(), nullable=True))
        op.create_index(f"ix_{table}_tenant_id", table, ["tenant_id"])
        op.create_foreign_key(
            f"fk_{table}_tenant", table, "tenants", ["tenant_id"], ["id"], ondelete="SET NULL"
        )

    # Varsayılan kiracıyı oluştur (yoksa) ve mevcut satırları backfill et.
    op.execute(
        "INSERT INTO tenants "
        "(id, name, slug, plan, status, provider_settings, meta, created_at, updated_at) "
        f"VALUES ('{DEFAULT_TENANT_ID}', 'Erova Travel', 'erova', 'local', 'active', "
        "'{}'::jsonb, '{}'::jsonb, now(), now()) "
        "ON CONFLICT (slug) DO NOTHING"
    )
    for table in TENANT_TABLES:
        op.execute(
            f"UPDATE {table} SET tenant_id = '{DEFAULT_TENANT_ID}' WHERE tenant_id IS NULL"
        )


def downgrade() -> None:
    for table in TENANT_TABLES:
        op.drop_constraint(f"fk_{table}_tenant", table, type_="foreignkey")
        op.drop_index(f"ix_{table}_tenant_id", table_name=table)
        op.drop_column(table, "tenant_id")
    op.drop_index("ix_tenants_slug", table_name="tenants")
    op.drop_table("tenants")
