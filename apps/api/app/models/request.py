"""Faz B — içerik isteği (iş kalemi / talep) modeli.

Müşterinin plan dışı istekleri: tek görsel, "mevcut tasarımı şöyle değiştir",
düzenli ek içerik. Her talep bir kalem; durumu ve geçmişi (meta) izlenir.
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class ContentRequest(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "content_requests"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    # kind: image | change | content
    kind: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    # status: open | in_progress | done | cancelled
    status: Mapped[str] = mapped_column(
        String(16), default="open", index=True, nullable=False
    )
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
