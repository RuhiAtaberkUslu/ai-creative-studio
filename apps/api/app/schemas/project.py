"""Proje, tur, kampanya ve sürüm şemaları."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProjectType = Literal["campaign", "catalog", "video", "single"]
ProjectStatus = Literal["draft", "active", "archived"]
CampaignStatus = Literal["draft", "generating", "review", "approved"]


# --- Proje ---


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    brand_id: uuid.UUID | None = None
    project_type: ProjectType = "single"
    status: ProjectStatus = "draft"
    description: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    brand_id: uuid.UUID | None = None
    project_type: ProjectType | None = None
    status: ProjectStatus | None = None
    description: str | None = None


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID | None = None
    brand_id: uuid.UUID | None = None
    name: str
    project_type: str
    status: str
    description: str | None = None
    created_at: datetime
    updated_at: datetime


# --- Tur ---


class TourCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    destination: str | None = Field(default=None, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    duration_days: int | None = Field(default=None, ge=0)
    price: Decimal | None = None
    currency: str | None = Field(default=None, max_length=8)
    inclusions: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    accommodation: dict = Field(default_factory=dict)
    transport: dict = Field(default_factory=dict)
    itinerary: list[dict] = Field(default_factory=list)
    target_audience: dict = Field(default_factory=dict)
    booking_info: dict = Field(default_factory=dict)
    campaign_goal: str | None = None


class TourUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    destination: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    duration_days: int | None = Field(default=None, ge=0)
    price: Decimal | None = None
    currency: str | None = None
    inclusions: list[str] | None = None
    exclusions: list[str] | None = None
    accommodation: dict | None = None
    transport: dict | None = None
    itinerary: list[dict] | None = None
    target_audience: dict | None = None
    booking_info: dict | None = None
    campaign_goal: str | None = None


class TourRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    destination: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    duration_days: int | None = None
    price: Decimal | None = None
    currency: str | None = None
    inclusions: list
    exclusions: list
    accommodation: dict
    transport: dict
    itinerary: list
    target_audience: dict
    booking_info: dict
    campaign_goal: str | None = None
    created_at: datetime
    updated_at: datetime


# --- Kampanya ---


class CampaignCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    tour_id: uuid.UUID | None = None
    status: CampaignStatus = "draft"
    objective: str | None = None
    brief: dict = Field(default_factory=dict)
    audience: dict = Field(default_factory=dict)


class CampaignUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    tour_id: uuid.UUID | None = None
    status: CampaignStatus | None = None
    objective: str | None = None
    brief: dict | None = None
    audience: dict | None = None


class CampaignRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    tour_id: uuid.UUID | None = None
    name: str
    status: str
    objective: str | None = None
    brief: dict
    audience: dict
    created_at: datetime
    updated_at: datetime


# --- Sürüm ---


class VersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    version_no: int
    snapshot: dict
    change_note: str | None = None
    created_at: datetime
