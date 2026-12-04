"""Tek tıkla kampanya (One-Click Campaign) şeması."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class OneClickRequest(BaseModel):
    template_id: uuid.UUID | None = None
    formats: list[str] = Field(default_factory=lambda: ["portrait", "story"])
    generate_hero: bool = True
