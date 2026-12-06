"""Arka plan işleri ve maliyet/kullanım modelleri."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin


class AIJob(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "ai_jobs"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), index=True
    )
    provider: Mapped[str] = mapped_column(String(64), default="disabled", nullable=False)
    # AIJobType: brief | image_gen | video_gen | render | qc | catalog
    job_type: Mapped[str] = mapped_column(String(32), nullable=False)
    # AIJobStatus: queued | running | succeeded | failed | cancelled
    status: Mapped[str] = mapped_column(
        String(32), default="queued", index=True, nullable=False
    )
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stage: Mapped[str | None] = mapped_column(String(120))
    params: Mapped[dict] = mapped_column(JSONB, default=dict)
    result: Mapped[dict] = mapped_column(JSONB, default=dict)
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    usage: Mapped[list[AIUsage]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class AIUsage(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "ai_usage"

    ai_job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ai_jobs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str | None] = mapped_column(String(120))
    operation: Mapped[str | None] = mapped_column(String(120))
    units: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    currency: Mapped[str | None] = mapped_column(String(8))

    job: Mapped[AIJob] = relationship(back_populates="usage")
