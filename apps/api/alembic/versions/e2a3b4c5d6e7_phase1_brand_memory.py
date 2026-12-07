"""phase1: brand memory + voice profile

Revision ID: e2a3b4c5d6e7
Revises: d1f0a2b3c4d5
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e2a3b4c5d6e7"
down_revision: str | None = "d1f0a2b3c4d5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "brand_memory_items",
        sa.Column("tenant_id", sa.Uuid(), nullable=True),
        sa.Column("brand_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("weight", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="manual"),
        sa.Column("meta", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_brand_memory_items_tenant_id", "brand_memory_items", ["tenant_id"])
    op.create_index("ix_brand_memory_items_brand_id", "brand_memory_items", ["brand_id"])
    op.create_index("ix_brand_memory_items_kind", "brand_memory_items", ["kind"])

    op.create_table(
        "brand_voice_profiles",
        sa.Column("tenant_id", sa.Uuid(), nullable=True),
        sa.Column("brand_id", sa.Uuid(), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="tr"),
        sa.Column("tone", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("do_list", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("dont_list", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="draft"),
        sa.Column("meta", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("brand_id"),
    )
    op.create_index("ix_brand_voice_profiles_tenant_id", "brand_voice_profiles", ["tenant_id"])

    # Mevcut markalar için boş (draft) ses profili oluştur — uydurma içerik yok.
    op.execute(
        "INSERT INTO brand_voice_profiles "
        "(id, tenant_id, brand_id, language, status, do_list, dont_list, meta, created_at, updated_at) "
        "SELECT gen_random_uuid(), b.tenant_id, b.id, 'tr', 'draft', '[]'::jsonb, '[]'::jsonb, "
        "'{}'::jsonb, now(), now() FROM brands b "
        "WHERE NOT EXISTS (SELECT 1 FROM brand_voice_profiles p WHERE p.brand_id = b.id)"
    )


def downgrade() -> None:
    op.drop_index("ix_brand_voice_profiles_tenant_id", table_name="brand_voice_profiles")
    op.drop_table("brand_voice_profiles")
    op.drop_index("ix_brand_memory_items_kind", table_name="brand_memory_items")
    op.drop_index("ix_brand_memory_items_brand_id", table_name="brand_memory_items")
    op.drop_index("ix_brand_memory_items_tenant_id", table_name="brand_memory_items")
    op.drop_table("brand_memory_items")
