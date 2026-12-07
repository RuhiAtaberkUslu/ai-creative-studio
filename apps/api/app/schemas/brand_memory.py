"""Marka hafızası ve ses profili şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class BrandMemoryItemCreate(BaseModel):
    kind: str = Field(default="insight", pattern="^(like|reject|insight|guideline)$")
    text: str = Field(min_length=1, max_length=2000)
    weight: int = Field(default=1, ge=1, le=100)
    source: str = Field(default="manual", max_length=32)
    meta: dict = Field(default_factory=dict)


class BrandMemoryItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    brand_id: uuid.UUID
    kind: str
    text: str
    weight: int
    source: str
    created_at: datetime


class VoiceProfileUpdate(BaseModel):
    language: str | None = Field(default=None, max_length=16)
    tone: str | None = Field(default=None, max_length=2000)
    summary: str | None = Field(default=None, max_length=4000)
    do_list: list[str] | None = None
    dont_list: list[str] | None = None
    status: str | None = Field(default=None, pattern="^(draft|approved)$")


class BrandReferencesRequest(BaseModel):
    media_ids: list[uuid.UUID] = Field(min_length=1)


class VoiceProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    brand_id: uuid.UUID
    language: str
    tone: str | None = None
    summary: str | None = None
    do_list: list
    dont_list: list
    status: str
    updated_at: datetime
