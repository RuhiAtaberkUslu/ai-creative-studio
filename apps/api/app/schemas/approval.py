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


class ApprovalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subject_type: str
    subject_id: uuid.UUID
    status: str
    reviewer: str | None = None
    comment: str | None = None
    decided_at: datetime | None = None
    created_at: datetime
    subject_label: str | None = None
