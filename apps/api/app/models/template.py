"""Tasarım şablonu (Template Engine) modeli."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.media import MediaFile


class Template(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "templates"

    brand_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("brands.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # TemplateCategory: instagram_post | story | reel_cover | ad | catalog_page | brochure
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    format: Mapped[dict] = mapped_column(JSONB, default=dict)  # {width, height}
    # Alanlar: logo, title, image, price, date, desc, cta
    layout: Mapped[dict] = mapped_column(JSONB, default=dict)
    thumbnail_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("media_files.id", ondelete="SET NULL")
    )

    thumbnail_file: Mapped[MediaFile | None] = relationship()
