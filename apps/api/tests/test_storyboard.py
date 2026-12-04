"""Storyboard ve video sağlayıcı testleri."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ProviderNotConfigured
from app.models.video import Video
from app.providers.base import ProviderHealth, TextProvider, TextResult
from app.providers.video.noop import NoopVideoProvider
from app.schemas.project import ProjectCreate
from app.services import project as project_service
from app.services import storyboard as storyboard_service

_STORY = {
    "title": "Kars Kış Videosu",
    "summary": "2 günlük tur tanıtımı",
    "aspect_ratio": "9:16",
    "scenes": [
        {"index": 1, "title": "Açılış", "description": "Karlı manzara",
         "camera_movement": "push-in", "duration_seconds": 4,
         "on_screen_text": "Kış Masalı", "image_prompt": "snowy landscape, no text"},
        {"index": 2, "title": "Tren", "description": "Tren köprüde",
         "camera_movement": "pan-left", "duration_seconds": 5,
         "on_screen_text": "Doğu Ekspresi", "image_prompt": "red train on bridge, no text"},
    ],
}


class _StubText(TextProvider):
    name = "stub"

    def generate(self, prompt, **kwargs) -> TextResult:  # noqa: ANN003
        return TextResult(text=json.dumps(_STORY, ensure_ascii=False), model="stub")

    def health(self) -> ProviderHealth:
        return ProviderHealth("stub", True, True, "ok")


def test_noop_video_provider_raises() -> None:
    with pytest.raises(ProviderNotConfigured):
        NoopVideoProvider().generate("x")


def test_run_storyboard_job(session: Session) -> None:
    project = project_service.create_project(
        session, ProjectCreate(name="Motion", project_type="video")
    )
    job = storyboard_service.create_storyboard_job(
        session, project=project, campaign=None, tour=None
    )
    result = storyboard_service.run_storyboard_job(session, job.id, provider=_StubText())

    assert result.status == "succeeded"
    assert result.result["scenes"] == 2

    video = session.execute(select(Video)).scalars().first()
    assert video is not None
    assert len(video.timeline["storyboard"]["scenes"]) == 2
    assert video.duration_ms == 9000  # 4 + 5 sn


def test_storyboard_endpoint_enqueues(client: TestClient, monkeypatch) -> None:
    import app.api.v1.projects as projects_module

    dispatched: dict = {}
    monkeypatch.setattr(
        projects_module.run_storyboard_task, "delay",
        lambda job_id: dispatched.setdefault("job_id", job_id),
    )
    project_id = client.post(
        "/api/v1/projects", json={"name": "P", "project_type": "video"}
    ).json()["id"]

    response = client.post(
        f"/api/v1/projects/{project_id}/videos/storyboard", json={}
    )
    assert response.status_code == 202
    job = client.get(f"/api/v1/jobs/{dispatched['job_id']}").json()
    assert job["job_type"] == "video_gen"
