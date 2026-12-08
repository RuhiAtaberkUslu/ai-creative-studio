"""Faz B — topluluk (yorum/DM) modeli.

Instagram yorumları ve DM'leri **salt-okuma** olarak çekilir; asistan cevap
TASLAĞI üretir. Gönderme ayrı ve kapılıdır (insan onayı + bayrak). Otomatik
gönderim yoktur.
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class CommunityItem(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "community_items"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    platform: Mapped[str] = mapped_column(String(32), default="instagram", nullable=False)
    # kind: comment | dm
    kind: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    external_id: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    # parent_id: gönderi id (yorum) veya konuşma id (dm)
    parent_id: Mapped[str | None] = mapped_column(String(200))
    author: Mapped[str | None] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # status: new | drafted | approved | sent | ignored
    status: Mapped[str] = mapped_column(String(16), default="new", index=True, nullable=False)
    draft_reply: Mapped[str | None] = mapped_column(Text)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
