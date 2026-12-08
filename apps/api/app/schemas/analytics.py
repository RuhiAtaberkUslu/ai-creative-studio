"""Faz 2 — İstatistik (insights) şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SnapshotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    approval_id: uuid.UUID | None = None
    platform: str
    profile_username: str | None = None
    platform_post_id: str | None = None
    post_url: str | None = None
    metrics: dict = {}
    source: str | None = None
    collected_at: datetime | None = None
    created_at: datetime


class ApprovalAnalyticsRead(BaseModel):
    approval_id: uuid.UUID
    subject_type: str | None = None
    request_id: str | None = None
    snapshots: list[SnapshotRead] = []


class SummaryRead(BaseModel):
    """Hesap düzeyi toplam özet (Upload-Post ham yanıtı, olduğu gibi)."""

    raw: dict = {}
