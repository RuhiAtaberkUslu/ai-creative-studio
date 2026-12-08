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


def test_registry_has_many_tools() -> None:
    names = {s["function"]["name"] for s in tools_registry.schemas()}
    assert len(names) >= 35
    for expected in [
        "generate_image", "generate_caption", "make_reel", "regenerate_design",
        "add_calendar_item", "reschedule_item", "delete_calendar_item",
        "set_brand_voice", "set_strategy", "run_director", "recent_activity",
        "refresh_metrics", "list_approvals", "list_jobs", "create_tour",
        "update_tour", "publish_approval",
    ]:
        assert expected in names


def test_create_tour_calendar_and_reschedule(session: Session, project) -> None:
    r = tools_registry.execute(
        session, project.id, "create_tour",
        {"name": "Kapadokya", "destination": "Nevşehir", "price": 12500, "duration_days": 2},
    )
    assert "Kapadokya" in r["summary"]
    assert r["card"]["type"] == "tour"

    r2 = tools_registry.execute(
        session, project.id, "add_calendar_item", {"date": "2026-12-20", "kind": "story"}
    )
    assert r2["card"]["type"] == "calendar"
    item_id = r2["data"]["item_id"]

    r3 = tools_registry.execute(
        session, project.id, "reschedule_item", {"item_id": item_id, "date": "2026-12-22"}
    )
    assert r3["card"] is None

    r4 = tools_registry.execute(session, project.id, "get_calendar", {"days": 90})
    assert any("id" in it for it in r4["data"]["items"])


def test_generate_caption(session: Session, project) -> None:
    tour = Tour(project_id=project.id, name="Test Turu")
    session.add(tour)
    session.commit()
    r = tools_registry.execute(session, project.id, "generate_caption", {"tour_id": str(tour.id)})
    assert r["card"]["type"] == "text"


def test_set_strategy_and_brand_voice(session: Session, project) -> None:
    r = tools_registry.execute(session, project.id, "set_strategy", {"autonomy": "L1"})
    assert "strateji" in r["summary"].lower()
    r2 = tools_registry.execute(session, project.id, "set_brand_voice", {"tone": "samimi"})
    assert r2["card"] is None


def test_refresh_and_lists(session: Session, project) -> None:
    assert tools_registry.execute(session, project.id, "refresh_metrics", {})["card"] is None
    assert tools_registry.execute(session, project.id, "list_approvals", {})["card"] is None
    assert tools_registry.execute(session, project.id, "list_jobs", {})["card"] is None


def test_meeting_agenda(session: Session, project, monkeypatch) -> None:
    from app.services import holidays as holidays_service

    monkeypatch.setattr(holidays_service, "_nager_year", lambda year, country: [])
    r = tools_registry.execute(session, project.id, "meeting_agenda", {"days": 30})
    assert r["card"]["type"] == "meeting"
    assert "suggestions" in r["card"] and len(r["card"]["suggestions"]) >= 1


def test_meeting_notes_written_to_memory(session: Session, project) -> None:
    from app.models.brand_memory import BrandMemoryItem

    r = tools_registry.execute(
        session, project.id, "meeting_notes",
        {"decisions": ["Kış teması ağırlıklı", "Haftada 2 reel"], "summary": "Kış odaklı ilerle"},
    )
    assert r["card"]["type"] == "notes"
    items = (
        session.query(BrandMemoryItem)
        .filter(BrandMemoryItem.brand_id == project.brand_id, BrandMemoryItem.source == "meeting")
        .all()
    )
    assert len(items) >= 2


def test_briefing_text(session: Session, project, monkeypatch) -> None:
    from app.services import holidays as holidays_service

    monkeypatch.setattr(holidays_service, "_nager_year", lambda year, country: [])
    r = tools_registry.execute(session, project.id, "briefing", {"days": 14})
    assert r["card"]["type"] == "text"
    assert "Erova" in r["card"]["text"]


def test_tool_router_selects_relevant() -> None:
    assert "generate_design" in tools_registry.route("Kars için bir tasarım üret")
    assert "meeting_agenda" in tools_registry.route("Bu hafta toplantı yapalım, gündem hazırla")
    assert "approve_contents" in tools_registry.route("Onay bekleyenleri onayla")
    assert "get_calendar" in tools_registry.route("takvimde bu hafta ne var")
    # çekirdek her zaman var
    assert "get_status_brief" in tools_registry.route("merhaba")
    # tüm araçları değil, bir alt küme verir
    assert len(tools_registry.route("merhaba")) < 25
    s = tools_registry.schemas_for(tools_registry.route("tasarım üret"))
    assert any(x["function"]["name"] == "generate_design" for x in s)
    assert len(s) < 42


def test_image_policy_no_humans() -> None:
    from app.services.image_policy import enforce_no_humans, merge_negative

    p = enforce_no_humans("a mountain at sunrise")
    assert "no people" in p.lower()
    assert enforce_no_humans(p) == p  # idempotent
    n = merge_negative("blurry")
    assert "person" in n and "blurry" in n
    assert "person" in merge_negative(None)


def test_resolve_tour_by_name(session: Session, project) -> None:
    tour = Tour(project_id=project.id, name="Kars-Erzurum Doğu Ekspresi Turu")
    session.add(tour)
    session.commit()
    found = tools_registry._resolve_tour(session, project.id, {"tour": "Kars-Erzurum"})
    assert found is not None and found.id == tour.id
    # geçersiz/olmayan girdi hata fırlatmaz, None döner
    assert tools_registry._resolve_tour(session, project.id, {"tour_id": "not-a-uuid"}) is None
