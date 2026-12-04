"""Brief oluşturucu testleri (servis + iş + API)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import AppError, ProviderUnavailable
from app.providers.base import ProviderHealth, TextProvider, TextResult
from app.schemas.project import CampaignCreate, ProjectCreate, TourCreate
from app.services import brief as brief_service
from app.services import project as project_service
from app.services.brief import extract_json, generate_brief

VALID_BRIEF = {
    "campaign_summary": "Kapadokya balon turu tanıtımı",
    "key_message": "Gökyüzünde unutulmaz bir deneyim",
    "target_audience": {"segments": ["Çiftler"], "insights": ["Macera arayışı"]},
    "concepts": [
        {"title": "Şafak", "description": "Gün doğumu", "visual_direction": "Sıcak tonlar"}
    ],
    "slogans": ["Gökyüzüne yüksel!"],
    "ad_copy": {"short": "Kısa", "medium": "Orta", "long": "Uzun"},
    "hashtags": ["#kapadokya"],
    "visual_ideas": ["Balonlar ve peribacaları"],
    "cta": "Hemen rezervasyon yapın",
}


class _StubText(TextProvider):
    name = "stub"

    def __init__(self, response: str) -> None:
        self.response = response

    def generate(self, prompt, **kwargs) -> TextResult:  # noqa: ANN003
        self.last_prompt = prompt
        return TextResult(text=self.response, model="stub")

    def health(self) -> ProviderHealth:
        return ProviderHealth("stub", True, True, "ok")


class _FailingText(TextProvider):
    name = "stub-fail"

    def generate(self, prompt, **kwargs) -> TextResult:  # noqa: ANN003
        raise ProviderUnavailable("sağlayıcı kapalı")

    def health(self) -> ProviderHealth:
        return ProviderHealth(self.name, True, False, "down")


# --- JSON çıkarma ---


def test_extract_json_raw() -> None:
    assert extract_json('{"a": 1}') == {"a": 1}


def test_extract_json_fenced() -> None:
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}


def test_extract_json_missing_raises() -> None:
    with pytest.raises(AppError):
        extract_json("burada json yok")


# --- Servis ---


def test_generate_brief_validates_schema() -> None:
    provider = _StubText(f"```json\n{json.dumps(VALID_BRIEF, ensure_ascii=False)}\n```")
    campaign = type("C", (), {"name": "K", "objective": "Satış"})()
    brief = generate_brief(provider, campaign=campaign, tour=None)
    assert brief.slogans[0] == "Gökyüzüne yüksel!"
    assert brief.cta == "Hemen rezervasyon yapın"


def test_generate_brief_rejects_bad_schema() -> None:
    provider = _StubText('{"campaign_summary": "eksik"}')
    campaign = type("C", (), {"name": "K", "objective": None})()
    with pytest.raises(AppError):
        generate_brief(provider, campaign=campaign, tour=None)


# --- İş (job) ---


def _make_campaign(session: Session):
    project = project_service.create_project(
        session, ProjectCreate(name="Proje", project_type="campaign")
    )
    tour = project_service.create_tour(
        session, project, TourCreate(name="Kapadokya", destination="Nevşehir / Göreme")
    )
    return project_service.create_campaign(
        session, project, CampaignCreate(name="Kampanya", tour_id=tour.id)
    )


def test_run_brief_job_succeeds_and_stores_brief(session: Session) -> None:
    campaign = _make_campaign(session)
    job = brief_service.create_brief_job(session, campaign)
    provider = _StubText(json.dumps(VALID_BRIEF, ensure_ascii=False))

    result = brief_service.run_brief_job(session, job.id, provider=provider)

    assert result.status == "succeeded"
    assert result.progress == 100
    session.refresh(campaign)
    assert campaign.status == "review"
    assert campaign.brief["cta"] == "Hemen rezervasyon yapın"


def test_run_brief_job_marks_failed(session: Session) -> None:
    campaign = _make_campaign(session)
    job = brief_service.create_brief_job(session, campaign)

    result = brief_service.run_brief_job(session, job.id, provider=_FailingText())

    assert result.status == "failed"
    assert result.error
    session.refresh(campaign)
    assert campaign.status != "review"


# --- API ---


def test_generate_brief_endpoint_enqueues_job(client: TestClient, monkeypatch) -> None:
    import app.api.v1.projects as projects_module

    dispatched: dict = {}
    monkeypatch.setattr(
        projects_module.generate_brief_task,
        "delay",
        lambda job_id: dispatched.setdefault("job_id", job_id),
    )

    project_id = client.post(
        "/api/v1/projects", json={"name": "P", "project_type": "campaign"}
    ).json()["id"]
    tour_id = client.post(
        f"/api/v1/projects/{project_id}/tours", json={"name": "Tur"}
    ).json()["id"]
    campaign_id = client.post(
        f"/api/v1/projects/{project_id}/campaigns",
        json={"name": "Kampanya", "tour_id": tour_id},
    ).json()["id"]

    response = client.post(
        f"/api/v1/projects/{project_id}/campaigns/{campaign_id}/brief"
    )
    assert response.status_code == 202
    job_id = response.json()["job_id"]
    assert dispatched["job_id"] == job_id

    job = client.get(f"/api/v1/jobs/{job_id}").json()
    assert job["job_type"] == "brief"
    assert job["status"] == "queued"

    assert (
        client.get(f"/api/v1/projects/{project_id}/campaigns/{campaign_id}/brief").json()
        == {}
    )
