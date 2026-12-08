"""Faz 2 — performans anlık görüntüleri (insights) modeli.

Yayınlanan içeriğin platform metriklerini (beğeni, erişim, görüntüleme, kaydetme…)
zaman içinde saklar. Yalnızca SALT-OKUMA kaynaktan (Upload-Post) toplanır;
uydurma/sahte metrik yazılmaz.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class PerformanceSnapshot(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "performance_snapshots"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    approval_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("approvals.id", ondelete="SET NULL"), index=True
    )
    # subject_type: design | video
    subject_type: Mapped[str] = mapped_column(String(32), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(index=True, nullable=False)
    brand_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("brands.id", ondelete="SET NULL"), index=True
    )
    provider: Mapped[str] = mapped_column(
        String(32), default="upload-post", nullable=False
    )
    profile_username: Mapped[str | None] = mapped_column(String(120))
    platform: Mapped[str] = mapped_column(
        String(32), default="instagram", nullable=False
    )
    request_id: Mapped[str | None] = mapped_column(String(80), index=True)
    platform_post_id: Mapped[str | None] = mapped_column(String(120))
    post_url: Mapped[str | None] = mapped_column(String(500))
    metrics: Mapped[dict] = mapped_column(JSONB, default=dict)
    # source: platform_api | cached
    source: Mapped[str | None] = mapped_column(String(32))
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
