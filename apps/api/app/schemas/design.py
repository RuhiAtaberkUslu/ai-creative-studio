"""Şablon ve tasarım şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    category: str
    format: dict
    layout: dict


class TemplateListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    category: str
    format: dict
    palette: dict


class DesignRenderRequest(BaseModel):
    template_id: uuid.UUID
    tour_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    hero_media_id: uuid.UUID | None = None
    overrides: dict = Field(default_factory=dict)
    palette: dict | None = None
    format_id: str | None = None


class DesignPreviewRequest(BaseModel):
    project_id: uuid.UUID | None = None
    tour_id: uuid.UUID | None = None
    hero_media_id: uuid.UUID | None = None
    overrides: dict = Field(default_factory=dict)
    palette: dict | None = None
    format_id: str | None = None


class DesignRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    campaign_id: uuid.UUID | None = None
    template_id: uuid.UUID | None = None
    media_file_id: uuid.UUID
    kind: str
    format: dict
    layers: dict
    status: str
    created_at: datetime
