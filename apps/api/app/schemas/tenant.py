"""Kiracı (tenant) şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TenantCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=120)
    plan: str = Field(default="local", max_length=32)
    provider_settings: dict = Field(default_factory=dict)
    meta: dict = Field(default_factory=dict)


class TenantUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    plan: str | None = Field(default=None, max_length=32)
    status: str | None = Field(default=None, max_length=32)
    provider_settings: dict | None = None
    meta: dict | None = None


class TenantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    plan: str
    status: str
    provider_settings: dict
    meta: dict
    created_at: datetime
    updated_at: datetime
