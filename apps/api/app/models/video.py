"""Video projesi modeli (Motion Studio + özel Video Editor ortak)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.media import MediaFile


class Video(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "videos"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16", nullable=False)
    fps: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    # Timeline: track/clip/keyframe verisi (Phase 5'te şemalanır).
    timeline: Mapped[dict] = mapped_column(JSONB, default=dict)
    # VideoStatus: draft | rendering | ready
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    output_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("media_files.id", ondelete="SET NULL")
    )

    output_file: Mapped[MediaFile | None] = relationship()
