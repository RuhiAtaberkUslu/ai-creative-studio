"""Dashboard özet şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DashboardCounts(BaseModel):
    brands: int
    projects: int
    active_projects: int
    tours: int
    campaigns: int
    active_campaigns: int
    designs: int
    pending_approvals: int
    media_files: int
    images: int
    running_jobs: int


class RecentProject(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    project_type: str
    status: str
    created_at: datetime


class RecentMedia(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category: str
    origin: str
    mime_type: str | None = None
    created_at: datetime


class RunningJob(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_type: str
    status: str
    progress: int
    stage: str | None = None
    created_at: datetime


class DashboardSummary(BaseModel):
    counts: DashboardCounts
    recent_projects: list[RecentProject]
    recent_media: list[RecentMedia]
    running_jobs: list[RunningJob]
