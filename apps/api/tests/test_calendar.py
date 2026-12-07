"""Faz 1 / P5 testleri: otomatik şablon seçimi + içerik takvimi."""

from __future__ import annotations

import datetime as _dt

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.agent import tools
from app.schemas.brand import BrandCreate
from app.schemas.project import ProjectCreate, TourCreate
from app.services import brand as brand_service
from app.services import calendar as calendar_service
from app.services import project as project_service
from app.services import templates as template_service
from app.models.agent import AgentRun


def _project_with_tour(session: Session, brand_name: str = "Erova Test"):
    template_service.ensure_default_templates(session)
    brand = brand_service.create_brand(session, BrandCreate(name=brand_name))
    project = project_service.create_project(
        session, ProjectCreate(name="P5 Proje", project_type="campaign", brand_id=brand.id)
    )
    tour = project_service.create_tour(
        session, project, TourCreate(name="Tur", destination="Kars")
    )
    return brand, project, tour


def test_select_template_matches_brand_name(session: Session) -> None:
    _, project, _ = _project_with_tour(session, brand_name="Erova Test")
    template = tools.select_template(session, project)
    assert "erova" in template.name.lower()


def test_calendar_materialize_and_link(session: Session) -> None:
    _, project, tour = _project_with_tour(session)
    run = AgentRun(project_id=project.id, status="planned", trigger="manual", goal="x")
    session.add(run)
    session.commit()
    session.refresh(run)
    today = _dt.date.today().isoformat()
    run.plan = {
        "summary": "s",
        "tasks": [
            {"kind": "poster", "format": "4:5", "tour_id": str(tour.id), "scheduled_for": today},
            {"kind": "caption", "tour_id": str(tour.id), "scheduled_for": today},
        ],
    }
    session.commit()

    items = calendar_service.materialize_from_run(session, run)
    assert len(items) == 2
    # idempotent
    assert calendar_service.materialize_from_run(session, run) == []

    listed = calendar_service.list_items(session, project_id=project.id)
    assert len(listed) == 2
    assert all(item.status == "planned" for item in listed)


def test_calendar_api(client: TestClient) -> None:
    response = client.get("/api/v1/calendar")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
