"""Tek tıkla kampanya testleri."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from _helpers import make_png
from app.providers.base import ImageProvider, ImageResult, ProviderHealth, TextProvider, TextResult
from app.schemas.project import CampaignCreate, ProjectCreate, TourCreate
from app.services import oneclick as oneclick_service
from app.services import project as project_service
from app.services import templates as template_service
from app.storage.local import LocalStorage

_BRIEF = {
    "campaign_summary": "Özet",
    "key_message": "Ana mesaj",
    "target_audience": {"segments": ["A"], "insights": ["B"]},
    "concepts": [{"title": "T", "description": "D", "visual_direction": "V"}],
    "slogans": ["Slogan"],
    "ad_copy": {"short": "k", "medium": "o", "long": "u"},
    "hashtags": ["#t"],
    "visual_ideas": ["v"],
    "cta": "Rezervasyon",
}


class _StubText(TextProvider):
    name = "stub"

    def generate(self, prompt, **kwargs) -> TextResult:  # noqa: ANN003
        return TextResult(text=json.dumps(_BRIEF, ensure_ascii=False), model="stub")

    def health(self) -> ProviderHealth:
        return ProviderHealth("stub", True, True, "ok")


class _StubImage(ImageProvider):
    name = "stub"

    def generate(self, prompt, **kwargs) -> ImageResult:  # noqa: ANN003
        return ImageResult(images=[make_png((512, 512))], prompt=prompt)

    def health(self) -> ProviderHealth:
        return ProviderHealth("stub", True, True, "ok")


def _campaign(session: Session):
    project = project_service.create_project(
        session, ProjectCreate(name="Tek Tıkla", project_type="campaign")
    )
    tour = project_service.create_tour(
        session,
        project,
        TourCreate(name="Kars Turu", destination="Kars", price="5000.00", currency="TRY"),
    )
    campaign = project_service.create_campaign(
        session, project, CampaignCreate(name="Kış", tour_id=tour.id)
    )
    return project, tour, campaign


def test_run_one_click_job(session: Session, tmp_path) -> None:
    template_service.ensure_default_templates(session)
    project, _tour, campaign = _campaign(session)

    job = oneclick_service.create_one_click_job(
        session, project=project, campaign=campaign, template_id=None,
        formats=["portrait", "story"], generate_hero=True,
    )
    result = oneclick_service.run_one_click_job(
        session, job.id,
        text_provider=_StubText(), image_provider=_StubImage(),
        storage=LocalStorage(tmp_path),
    )

    assert result.status == "succeeded"
    assert len(result.result["design_ids"]) == 2
    assert result.result["caption"]
    assert result.result["has_hero"] is True
    session.refresh(campaign)
    assert campaign.brief["key_message"] == "Ana mesaj"
    assert campaign.status == "review"


def test_one_click_endpoint_enqueues(client: TestClient, monkeypatch) -> None:
    import app.api.v1.projects as projects_module

    dispatched: dict = {}
    monkeypatch.setattr(
        projects_module.run_campaign_task, "delay",
        lambda job_id: dispatched.setdefault("job_id", job_id),
    )

    project_id = client.post(
        "/api/v1/projects", json={"name": "P", "project_type": "campaign"}
    ).json()["id"]
    campaign_id = client.post(
        f"/api/v1/projects/{project_id}/campaigns", json={"name": "K"}
    ).json()["id"]

    response = client.post(
        f"/api/v1/projects/{project_id}/campaigns/{campaign_id}/one-click",
        json={"formats": ["portrait"], "generate_hero": False},
    )
    assert response.status_code == 202
    job = client.get(f"/api/v1/jobs/{dispatched['job_id']}").json()
    assert job["job_type"] == "campaign_run"
