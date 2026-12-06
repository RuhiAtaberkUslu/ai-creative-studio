"""Merkezî medya dosyası modeli.

Tüm görsel/video/ses/döküman kayıtları buradan referanslanır. ``origin`` alanı
orijinal dosyaların AI çıktılarıyla karışmasını engeller.
"""

from __future__ import annotations

import uuid

from sqlalchemy import BigInteger, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class MediaFile(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "media_files"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    # MediaOrigin: original | uploaded | ai_generated | export
    origin: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    # MediaCategory: image | video | audio | document
    category: Mapped[str] = mapped_column(String(32), nullable=False)

    mime_type: Mapped[str | None] = mapped_column(String(120))
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    checksum: Mapped[str | None] = mapped_column(String(128), index=True)
    source_provider: Mapped[str | None] = mapped_column(String(120))

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), index=True
    )
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
