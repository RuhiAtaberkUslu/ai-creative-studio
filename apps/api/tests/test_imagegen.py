"""Görsel üretim işi testleri."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from _helpers import make_png
from app.core.errors import ProviderNotConfigured
from app.models.media import MediaFile
from app.providers.base import ImageProvider, ImageResult, ProviderHealth
from app.schemas.project import ProjectCreate
from app.services import imagegen as imagegen_service
from app.services import project as project_service
from app.storage.local import LocalStorage


class _StubImage(ImageProvider):
    name = "stub"

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail

    def generate(self, prompt, **kwargs) -> ImageResult:  # noqa: ANN003
        if self.fail:
            raise ProviderNotConfigured("görsel sağlayıcısı kapalı")
        return ImageResult(images=[make_png((512, 512))], prompt=prompt, model="stub")

    def health(self) -> ProviderHealth:
        return ProviderHealth("stub", True, True, "ok")


def test_run_image_job_saves_ai_generated_media(session: Session, tmp_path) -> None:
    project = project_service.create_project(
        session, ProjectCreate(name="Görsel Projesi", project_type="single")
    )
    job = imagegen_service.create_image_job(
        session, project_id=project.id, prompt="kapadokya balon turu", count=1
    )

    storage = LocalStorage(tmp_path)
    result = imagegen_service.run_image_job(
        session, job.id, provider=_StubImage(), storage=storage
    )

    assert result.status == "succeeded"
    assert result.result["media_ids"]
    assert len(result.result["media_ids"]) == 1

    media = session.execute(select(MediaFile)).scalars().all()
    assert len(media) == 1
    assert media[0].origin == "ai_generated"
    assert media[0].source_provider == "stub"
    assert media[0].project_id == project.id
    assert storage.exists(media[0].storage_key)
    # Thumbnail de üretilmeli.
    assert media[0].meta.get("thumbnail_key")


def test_run_image_job_marks_failed(session: Session, tmp_path) -> None:
    project = project_service.create_project(
        session, ProjectCreate(name="Hata Projesi", project_type="single")
    )
    job = imagegen_service.create_image_job(
        session, project_id=project.id, prompt="x"
    )

    result = imagegen_service.run_image_job(
        session, job.id, provider=_StubImage(fail=True), storage=LocalStorage(tmp_path)
    )

    assert result.status == "failed"
    assert result.error


def test_generate_images_endpoint_enqueues_job(client: TestClient, monkeypatch) -> None:
    import app.api.v1.projects as projects_module

    dispatched: dict = {}
    monkeypatch.setattr(
        projects_module.generate_image_task,
        "delay",
        lambda job_id: dispatched.setdefault("job_id", job_id),
    )

    project_id = client.post(
        "/api/v1/projects", json={"name": "P", "project_type": "single"}
    ).json()["id"]

    response = client.post(
        f"/api/v1/projects/{project_id}/images/generate",
        json={"prompt": "kapadokya", "width": 1024, "height": 1024},
    )
    assert response.status_code == 202
    job_id = response.json()["job_id"]
    assert dispatched["job_id"] == job_id

    job = client.get(f"/api/v1/jobs/{job_id}").json()
    assert job["job_type"] == "image_gen"
    assert job["status"] == "queued"
