"""Faz B — topluluk şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CommunityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID | None = None
    platform: str
    kind: str
    external_id: str
    parent_id: str | None = None
    author: str | None = None
    text: str
    status: str
    draft_reply: str | None = None
    created_at: datetime


class CommunityStatusUpdate(BaseModel):
    status: str = Field(pattern="^(new|drafted|approved|sent|ignored)$")


class DraftTextUpdate(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
