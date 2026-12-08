"""Agent (orkestratör) şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

ALLOWED_KINDS = {"poster", "story", "reel", "caption", "ad"}
ALLOWED_FORMATS = {"4:5", "9:16", "1:1", "16:9"}


class PlanTask(BaseModel):
    kind: str = Field(default="poster")
    tour_id: uuid.UUID | None = None
    format: str | None = None
    scheduled_for: str | None = None
    note: str | None = None
    # rationale: ajanın bu görevi NEDEN seçtiği (kısa, Türkçe)
    rationale: str | None = None


class AgentPlan(BaseModel):
    # diagnosis: ajanın mevcut duruma dair kısa teşhisi (neden bu plan)
    diagnosis: str = ""
    summary: str = ""
    tasks: list[PlanTask] = Field(default_factory=list)


class AgentRunCreate(BaseModel):
    project_id: uuid.UUID
    goal: str | None = Field(default=None, max_length=2000)
    trigger: str = Field(default="manual", pattern="^(manual|schedule|event)$")


class AgentRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID | None = None
    goal: str | None = None
    trigger: str
    status: str
    plan: dict
    steps: list
    provider: str | None = None
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class AgentDecisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID | None = None
    run_id: uuid.UUID | None = None
    kind: str
    title: str
    rationale: str | None = None
    signals: dict = {}
    priority: int = 0
    status: str
    action: dict = {}
    outcome: dict = {}
    decided_at: datetime | None = None
    created_at: datetime
