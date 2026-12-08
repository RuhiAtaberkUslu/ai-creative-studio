"""Faz B — zengin araç kayıt defteri testleri."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.agent import tools_registry
from app.models.project import Tour


def test_registry_schemas_well_formed() -> None:
    schemas = tools_registry.schemas()
    names = {s["function"]["name"] for s in schemas}
    # Beklenen araçlar mevcut
    assert {"get_status_brief", "list_tours", "get_calendar", "get_metrics", "get_brand_profile",
            "generate_design", "schedule_approval", "remember", "open_request"} <= names
    for s in schemas:
        assert s["type"] == "function"
        assert s["function"]["parameters"]["type"] == "object"


def test_list_tours_and_get_tour(session: Session, project) -> None:
    tour = Tour(
        project_id=project.id, name="Kaçkarlar", destination="Rize",
        duration_days=3, campaign_goal="yaz sezonu",
    )
    session.add(tour)
    session.commit()

    r = tools_registry.execute(session, project.id, "list_tours", {})
    assert r["card"]["type"] == "tours"
    assert len(r["card"]["items"]) == 1

    r2 = tools_registry.execute(session, project.id, "get_tour", {"tour_id": str(tour.id)})
    assert r2["card"]["tour"]["name"] == "Kaçkarlar"
    assert r2["card"]["tour"]["destination"] == "Rize"


def test_get_calendar_returns_summary(session: Session, project) -> None:
    r = tools_registry.execute(session, project.id, "get_calendar", {"days": 7})
    assert "içerik" in r["summary"]


def test_get_brand_profile(session: Session, project) -> None:
    r = tools_registry.execute(session, project.id, "get_brand_profile", {})
    assert r["card"]["type"] == "brand"
    assert r["data"]["brand"] == project.name


def test_get_metrics_empty(session: Session, project) -> None:
    r = tools_registry.execute(session, project.id, "get_metrics", {})
    assert r["card"] is None  # yayın yok → uydurma metrik yok


def test_remember_and_schedule_require_ids(session: Session, project) -> None:
    r = tools_registry.execute(session, project.id, "remember", {"text": "Kış aylarında sıcak tonlar"})
    assert "hafıza" in r["summary"]

    bad = tools_registry.execute(session, project.id, "schedule_approval", {})
    assert bad["card"] is None


def test_generate_design_tool(session: Session, project, monkeypatch) -> None:
    import app.storage as storage_mod
    from pathlib import Path
    from app.services import templates as template_service
    from app.storage.local import LocalStorage

    template_service.ensure_default_templates(session)
    tour = Tour(project_id=project.id, name="Yayla Turu")
    session.add(tour)
    session.commit()
    tmp = Path("/tmp/acs_gen_design_test")
    monkeypatch.setattr(storage_mod, "get_storage", lambda: LocalStorage(tmp))

    r = tools_registry.execute(
        session, project.id, "generate_design", {"tour_id": str(tour.id), "format": "4:5"}
    )
    assert r["card"]["type"] == "approvals"
    assert "onaya" in r["summary"].lower()
