"""Faz B — sohbet şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SessionCreate(BaseModel):
    project_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=200)


class SessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID | None = None
    title: str | None = None
    is_active: bool = True
    created_at: datetime
    updated_at: datetime


class MessageCreate(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class EventCreate(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class CardRequest(BaseModel):
    type: str = Field(pattern="^(brief|approvals|requests|decisions|holidays|plan)$")
    project_id: uuid.UUID | None = None
    run_id: uuid.UUID | None = None
    params: dict = {}


class CardResponse(BaseModel):
    card: dict | None = None


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    role: str
    content: str
    tool_name: str | None = None
    tool_calls: list = []
    cards: list = []
    created_at: datetime
