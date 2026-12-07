"""Marka hafızası ve ses profili modelleri.

- ``BrandMemoryItem``: beğenilen/reddedilen içerikten ve rehberden çıkarılan kısa
  notlar (prompt'a kontrollü girer).
- ``BrandVoiceProfile``: markanın ses/ton özeti (yap/yapma listeleri). Durumu
  ``draft`` iken yalnızca yönetici görür; ``approved`` olunca üretime girer.
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin


class BrandMemoryItem(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "brand_memory_items"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    brand_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("brands.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # kind: like | reject | insight | guideline
    kind: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    weight: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    # source: approval | guideline | manual | audit
    source: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)

    brand: Mapped["Brand"] = relationship()  # noqa: F821


class BrandVoiceProfile(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "brand_voice_profiles"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    brand_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("brands.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    language: Mapped[str] = mapped_column(String(16), default="tr", nullable=False)
    tone: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    do_list: Mapped[list] = mapped_column(JSONB, default=list)
    dont_list: Mapped[list] = mapped_column(JSONB, default=list)
    # status: draft | approved
    status: Mapped[str] = mapped_column(String(16), default="draft", nullable=False)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)

    brand: Mapped["Brand"] = relationship()  # noqa: F821
