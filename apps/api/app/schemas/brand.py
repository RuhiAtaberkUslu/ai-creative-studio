"""Marka (Brand Intelligence) şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.media import MediaFileRead

HEX_PATTERN = r"^#(?:[0-9a-fA-F]{6})$"


class ColorEntry(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    hex: str = Field(pattern=HEX_PATTERN)
    rgb: tuple[int, int, int] | None = None

    @field_validator("rgb")
    @classmethod
    def _validate_rgb(cls, value: tuple[int, int, int] | None):
        if value is None:
            return value
        if any(channel < 0 or channel > 255 for channel in value):
            raise ValueError("RGB değerleri 0-255 arasında olmalı.")
        return value


class FontEntry(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    role: str | None = Field(default=None, max_length=60)
    media_file_id: uuid.UUID | None = None


class BrandGuidelineUpdate(BaseModel):
    colors: list[ColorEntry] = Field(default_factory=list)
    fonts: list[FontEntry] = Field(default_factory=list)
    logo_rules: str | None = None
    typography_rules: str | None = None
    tone_of_voice: str | None = None


class BrandGuidelineRead(BrandGuidelineUpdate):
    model_config = ConfigDict(from_attributes=True)


class BrandCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=120)
    is_active: bool = True
    meta: dict = Field(default_factory=dict)


class BrandUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    is_active: bool | None = None
    meta: dict | None = None


class BrandRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID | None = None
    name: str
    slug: str
    is_active: bool
    meta: dict
    created_at: datetime
    updated_at: datetime


class BrandListItem(BrandRead):
    """Liste görünümü — varlık ve rehber özeti ile."""

    has_guideline: bool = False
    primary_logo_id: uuid.UUID | None = None


class BrandAssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    role: str | None = None
    is_primary: bool
    media_file: MediaFileRead
    created_at: datetime
