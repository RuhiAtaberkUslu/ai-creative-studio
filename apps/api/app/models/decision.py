"""Faz A (agentic) — ajan KARAR kaydı (gerekçeli).

Ajanın verdiği her kararı, GEREKÇESİ ve baktığı SİNYALLERLE saklar. Bu, sistemi
"kara kutu" olmaktan çıkarır: ne düşündü, neden, sonucu ne oldu — hepsi izlenebilir.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class AgentDecision(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "agent_decisions"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), index=True
    )
    run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="SET NULL"), index=True
    )
    # kind: plan | create | schedule | learn | evaluate | skip
    kind: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    # rationale: NEDEN bu karar (düz dille, kullanıcı görebilir)
    rationale: Mapped[str | None] = mapped_column(Text)
    # signals: karar anında bakılan sinyallerin özeti
    signals: Mapped[dict] = mapped_column(JSONB, default=dict)
    priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # status: proposed | accepted | executed | rejected
    status: Mapped[str] = mapped_column(
        String(16), default="proposed", index=True, nullable=False
    )
    action: Mapped[dict] = mapped_column(JSONB, default=dict)
    outcome: Mapped[dict] = mapped_column(JSONB, default=dict)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
