"""Takvim şemaları."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class CalendarItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID | None = None
    agent_run_id: uuid.UUID | None = None
    tour_id: uuid.UUID | None = None
    design_id: uuid.UUID | None = None
    approval_id: uuid.UUID | None = None
    task_index: int | None = None
    kind: str
    format: str | None = None
    scheduled_for: date
    status: str
    source: str
    note: str | None = None
    meta: dict = {}
    preview_media_id: uuid.UUID | None = None
    created_at: datetime
