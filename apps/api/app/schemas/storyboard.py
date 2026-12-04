"""Storyboard (sahne planı) şemaları."""

from __future__ import annotations

from pydantic import BaseModel


class StoryboardScene(BaseModel):
    index: int
    title: str
    description: str
    camera_movement: str
    duration_seconds: int
    on_screen_text: str
    image_prompt: str


class Storyboard(BaseModel):
    title: str
    summary: str
    aspect_ratio: str
    scenes: list[StoryboardScene]
