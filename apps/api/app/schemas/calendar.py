"""Takvim şemaları."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class CalendarItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID | None = None
    tour_id: uuid.UUID | None = None
    kind: str
    format: str | None = None
    scheduled_for: date
    status: str
    source: str | None = None
    note: str | None = None
    design_id: uuid.UUID | None = None
    approval_id: uuid.UUID | None = None
    created_at: datetime
    preview_media_id: uuid.UUID | None = None


class CalendarItemCreate(BaseModel):
    project_id: uuid.UUID | None = None
    kind: str = Field(default="poster", pattern="^(poster|story|reel|caption|ad)$")
    scheduled_for: date
    note: str | None = Field(default=None, max_length=500)
    format: str | None = None
    tour_id: uuid.UUID | None = None
    design_id: uuid.UUID | None = None
    approval_id: uuid.UUID | None = None


class CalendarItemMove(BaseModel):
    scheduled_for: date
