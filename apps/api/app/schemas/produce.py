"""Manuel üretim şemaları."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, Field


class ProduceRequest(BaseModel):
    """Tur şablonundan manuel üretim: ek prompt ile amacı belirt."""

    tour_id: uuid.UUID | None = None
    template_id: uuid.UUID | None = None
    format_id: str | None = Field(default=None, max_length=16)
    # Ek prompt: bu içeriğin amacı/vurgusu (Türkçe serbest metin).
    extra_prompt: str | None = Field(default=None, max_length=2000)
    # True: ComfyUI ile AI arka plan üret (extra_prompt + tur destinasyonu).
    generate_hero: bool = True
    kind: str = Field(default="post", pattern="^(post|story|ad)$")
    submit_for_approval: bool = True


class ProduceResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    design_id: uuid.UUID
    media_id: uuid.UUID
    approval_id: uuid.UUID | None = None
    hero_media_id: uuid.UUID | None = None
    qc: str | None = None
