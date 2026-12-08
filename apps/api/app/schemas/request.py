"""Faz B — içerik isteği şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RequestCreate(BaseModel):
    project_id: uuid.UUID | None = None
    kind: str = Field(default="content", pattern="^(image|change|content)$")
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None


class RequestStatusUpdate(BaseModel):
    status: str = Field(pattern="^(open|in_progress|done|cancelled)$")


class RequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID | None = None
    kind: str
    title: str
    description: str | None = None
    status: str
    created_at: datetime
