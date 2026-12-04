"""Video ve storyboard istek/yanıt şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class VideoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    title: str
    aspect_ratio: str
    fps: int
    duration_ms: int | None = None
    timeline: dict
    status: str
    output_file_id: uuid.UUID | None = None
    created_at: datetime


class StoryboardRequest(BaseModel):
    campaign_id: uuid.UUID | None = None
    tour_id: uuid.UUID | None = None


class MotionRenderRequest(BaseModel):
    generate_scenes: bool = True
    music_media_id: uuid.UUID | None = None


class SceneUpdate(BaseModel):
    source: str | None = None  # auto | ai_image | ai_video | archive
    asset_id: uuid.UUID | None = None
    request: str | None = None
