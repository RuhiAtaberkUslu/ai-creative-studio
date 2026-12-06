"""Üretilen tasarım (görsel çıktı) modeli."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.media import MediaFile


class Design(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "designs"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("campaigns.id", ondelete="SET NULL"), index=True
    )
    template_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("templates.id", ondelete="SET NULL")
    )
    media_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("media_files.id", ondelete="RESTRICT"), nullable=False
    )
    # DesignKind: post | story | reel_cover | ad_meta | ad_google
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    format: Mapped[dict] = mapped_column(JSONB, default=dict)
    # Metin katmanları — görsel üstüne ayrı katman olarak basılır.
    layers: Mapped[list] = mapped_column(JSONB, default=list)
    # DesignStatus: draft | review | approved | rejected
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)

    media_file: Mapped[MediaFile] = relationship()
