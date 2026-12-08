"""Onay (approval) şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ApprovalSubmit(BaseModel):
    subject_type: str
    subject_id: uuid.UUID


class ApprovalDecision(BaseModel):
    reviewer: str | None = None
    comment: str | None = None


class ChangeRequest(BaseModel):
    note: str
    reviewer: str | None = None


class ScheduleRequest(BaseModel):
    scheduled_at: datetime | None = None


class FailRequest(BaseModel):
    error: str


class PublishRequest(BaseModel):
    caption: str | None = None


class BulkApprove(BaseModel):
    approval_ids: list[uuid.UUID]


class ApprovalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subject_type: str
    subject_id: uuid.UUID
    status: str
    state: str = "in_review"
    reviewer: str | None = None
    comment: str | None = None
    change_note: str | None = None
    scheduled_at: datetime | None = None
    published_at: datetime | None = None
    error: str | None = None
    meta: dict = {}
    decided_at: datetime | None = None
    created_at: datetime
    subject_label: str | None = None
    subject_media_id: uuid.UUID | None = None
