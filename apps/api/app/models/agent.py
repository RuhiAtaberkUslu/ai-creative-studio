"""Agent çalışma (run) modeli — orkestratörün kalıcı ve devam ettirilebilir kaydı.

Bir hedefi alır; planı (`plan`), adım günlüğünü (`steps`) ve bütçeyi saklar.
İçerik ÜRETMEZ; yalnızca planlar (dry-run). Yayın yapmaz.
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class AgentRun(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "agent_runs"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), index=True
    )
    goal: Mapped[str | None] = mapped_column(Text)
    # trigger: manual | schedule | event
    trigger: Mapped[str] = mapped_column(String(16), default="manual", nullable=False)
    # status: planning | planned | running | waiting_approval | done | failed
    status: Mapped[str] = mapped_column(String(16), default="planning", index=True, nullable=False)
    plan: Mapped[dict] = mapped_column(JSONB, default=dict)
    steps: Mapped[list] = mapped_column(JSONB, default=list)
    budget: Mapped[dict] = mapped_column(JSONB, default=dict)
    provider: Mapped[str | None] = mapped_column(String(64))
    error: Mapped[str | None] = mapped_column(Text)
