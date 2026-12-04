"""Arka plan işi (ai_jobs) şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: str
    job_type: str
    status: str
    progress: int
    stage: str | None = None
    params: dict
    result: dict
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


class JobCreated(BaseModel):
    job_id: uuid.UUID
    status: str
