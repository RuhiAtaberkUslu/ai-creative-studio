"""Agent (orkestratör) dry-run testleri: plan doğrulama, kendini onarma, plan_run."""

from __future__ import annotations

import datetime as _dt
import json
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.agent import orchestrator, planner
from app.providers.base import ProviderHealth, TextProvider, TextResult
from app.schemas.agent import AgentPlan, PlanTask
from app.schemas.brand import BrandCreate
from app.schemas.project import ProjectCreate, TourCreate
from app.services import brand as brand_service
from app.services import project as project_service


class _StubText(TextProvider):
    name = "stub"

    def __init__(self, responses: list[str]) -> None:
        self.responses = responses
        self.calls = 0

    def generate(self, prompt, **kwargs) -> TextResult:  # noqa: ANN003
        text = self.responses[min(self.calls, len(self.responses) - 1)]
        self.calls += 1
        return TextResult(text=text, model="stub")

    def health(self) -> ProviderHealth:
        return ProviderHealth("stub", True, True, "ok")


# --- validate_plan ---


def test_validate_plan_ok() -> None:
    tour_id = uuid.uuid4()
    today = _dt.date.today()
    plan = AgentPlan(
        summary="ok",
        tasks=[PlanTask(kind="poster", tour_id=tour_id, format="4:5", scheduled_for=today.isoformat())],
    )
    errors = planner.validate_plan(
        plan, valid_tour_ids={tour_id}, max_items=6, today=today, horizon_days=7
    )
    assert errors == []


def test_validate_plan_catches_errors() -> None:
    today = _dt.date.today()
    plan = AgentPlan(
        summary="bad",
        tasks=[
            PlanTask(kind="banana", tour_id=uuid.uuid4(), format="7:3", scheduled_for="2000-01-01"),
        ],
    )
    errors = planner.validate_plan(
        plan, valid_tour_ids=set(), max_items=6, today=today, horizon_days=7
    )
    assert len(errors) >= 3  # kind + tur id + tarih (ve/veya format)


# --- kendini onarma ---


def test_plan_repairs_invalid_output() -> None:
    tour_id = uuid.uuid4()
    today = _dt.date.today()
    invalid = json.dumps(
        {"summary": "x", "tasks": [{"kind": "banana", "tour_id": str(tour_id), "format": "999"}]}
    )
    valid = json.dumps(
        {
            "summary": "düzeltildi",
            "tasks": [
                {
                    "kind": "poster",
                    "tour_id": str(tour_id),
                    "format": "4:5",
                    "scheduled_for": today.isoformat(),
                }
            ],
        }
    )
    provider = _StubText([invalid, valid])
    plan = planner.plan(
        provider, goal="deneme", brand_context="", tours=[{"id": str(tour_id), "name": "T"}]
    )
    assert plan.summary == "düzeltildi"
    assert provider.calls == 2  # bir düzeltme turu


# --- orchestrator (dry-run) ---


def test_plan_run_dry_run(session: Session) -> None:
    brand = brand_service.create_brand(session, BrandCreate(name="AgentBrand"))
    project = project_service.create_project(
        session, ProjectCreate(name="AgentProj", project_type="campaign", brand_id=brand.id)
    )
    tour = project_service.create_tour(
        session, project, TourCreate(name="AgentTur", destination="Kars")
    )
    today = _dt.date.today()
    valid = json.dumps(
        {
            "summary": "haftalık",
            "tasks": [
                {"kind": "poster", "tour_id": str(tour.id), "format": "4:5",
                 "scheduled_for": today.isoformat(), "note": "net fiyat"}
            ],
        }
    )
    run = orchestrator.create_run(session, project_id=project.id, goal="haftalık plan")
    orchestrator.plan_run(session, run, provider=_StubText([valid]))
    session.refresh(run)
    assert run.status == "planned"
    assert run.plan["tasks"][0]["kind"] == "poster"
    assert run.steps and run.steps[0]["step"] == "plan"


def test_plan_run_marks_failed_on_bad_plan(session: Session) -> None:
    brand = brand_service.create_brand(session, BrandCreate(name="AgentBrand2"))
    project = project_service.create_project(
        session, ProjectCreate(name="AgentProj2", project_type="campaign", brand_id=brand.id)
    )
    always_bad = json.dumps({"summary": "x", "tasks": [{"kind": "banana", "format": "zzz"}]})
    run = orchestrator.create_run(session, project_id=project.id)
    orchestrator.plan_run(session, run, provider=_StubText([always_bad]))
    session.refresh(run)
    assert run.status == "failed"
    assert run.error


# --- API ---


def test_agent_api_enqueues_plan(client: TestClient, monkeypatch) -> None:
    import app.api.v1.agent as agent_module

    dispatched: dict = {}
    monkeypatch.setattr(
        agent_module.plan_content_task, "delay",
        lambda run_id: dispatched.setdefault("run_id", run_id),
    )

    project_id = client.post(
        "/api/v1/projects", json={"name": "AgentAPIProj", "project_type": "campaign"}
    ).json()["id"]
    response = client.post(
        "/api/v1/agent/runs", json={"project_id": project_id, "goal": "deneme"}
    )
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "planning"
    assert dispatched["run_id"] == body["id"]

    run = client.get(f"/api/v1/agent/runs/{body['id']}").json()
    assert run["id"] == body["id"]
