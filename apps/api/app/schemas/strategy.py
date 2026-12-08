"""Faz A — strateji şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class StrategyUpdate(BaseModel):
    goals: list | None = None
    pillars: list | None = None
    cadence: dict | None = None
    kpis: dict | None = None
    autonomy: str | None = Field(default=None, pattern="^(L0|L1|L2)$")
    is_active: bool | None = None
    notes: str | None = None


class StrategyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    brand_id: uuid.UUID | None = None
    goals: list = []
    pillars: list = []
    cadence: dict = {}
    kpis: dict = {}
    weights: dict = {}
    autonomy: str = "L0"
    is_active: bool = True
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
