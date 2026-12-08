"""de-agentify: agentic tabloları düşür

Revision ID: q3d4e5f6a7b8
Revises: p2c3d4e5f6a7
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from alembic import op

revision: str = "q3d4e5f6a7b8"
down_revision: str | None = "p2c3d4e5f6a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS agent_decisions CASCADE")
    op.execute("DROP TABLE IF EXISTS account_strategies CASCADE")
    op.execute("DROP TABLE IF EXISTS agent_runs CASCADE")
    # calendar_items artık agent_runs'a bağlanmıyor
    op.execute("ALTER TABLE calendar_items DROP COLUMN IF EXISTS agent_run_id")
    op.execute("ALTER TABLE calendar_items DROP COLUMN IF EXISTS task_index")


def downgrade() -> None:
    # Geri dönüş: tabloları yeniden kurmak yerine eski revizyona dönün.
    pass
