"""Marka ve marka varlıkları / rehberi modelleri."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.media import MediaFile


class Brand(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "brands"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(120), unique=True, index=True, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)

    assets: Mapped[list[BrandAsset]] = relationship(
        back_populates="brand", cascade="all, delete-orphan"
    )
    guideline: Mapped[BrandGuideline | None] = relationship(
        back_populates="brand", uselist=False, cascade="all, delete-orphan"
    )


class BrandAsset(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "brand_assets"

    brand_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("brands.id", ondelete="CASCADE"), index=True, nullable=False
    )
    media_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("media_files.id", ondelete="RESTRICT"), nullable=False
    )
    # MediaOrigin/BrandAssetKind değerlerinden biri (VARCHAR).
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    role: Mapped[str | None] = mapped_column(String(64))
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    brand: Mapped[Brand] = relationship(back_populates="assets")
    media_file: Mapped[MediaFile] = relationship()


class BrandGuideline(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "brand_guidelines"

    brand_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("brands.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    colors: Mapped[list] = mapped_column(JSONB, default=list)
    fonts: Mapped[list] = mapped_column(JSONB, default=list)
    logo_rules: Mapped[str | None] = mapped_column(Text)
    typography_rules: Mapped[str | None] = mapped_column(Text)
    tone_of_voice: Mapped[str | None] = mapped_column(Text)

    brand: Mapped[Brand] = relationship(back_populates="guideline")
