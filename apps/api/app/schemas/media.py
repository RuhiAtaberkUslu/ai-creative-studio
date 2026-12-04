"""Medya ile ilgili Pydantic şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class MediaFileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    storage_key: str
    origin: str
    category: str
    mime_type: str | None = None
    size_bytes: int | None = None
    width: int | None = None
    height: int | None = None
    duration_ms: int | None = None
    checksum: str | None = None
    source_provider: str | None = None
    project_id: uuid.UUID | None = None
    meta: dict
    created_at: datetime


class MediaUploadResponse(BaseModel):
    media_file: MediaFileRead
    deduplicated: bool
    thumbnail_key: str | None = None


class MediaListResponse(BaseModel):
    items: list[MediaFileRead]
    total: int
