"""Faz A — agentic beyin testleri: strateji, algılama, gerekçeli kararlar."""

from __future__ import annotations

import datetime as _dt
import json
import types

from sqlalchemy.orm import Session

from app.agent import decisions as decisions_mod
from app.agent import orchestrator
from app.models.agent import AgentRun
from app.models.project import Tour
from app.schemas.agent import AgentPlan, PlanTask
from app.services import perception
from app.services import strategy as strategy_service


def test_strategy_defaults_and_update(session: Session, project) -> None:
    s = strategy_service.get_or_create(session, project.id)
    assert s.autonomy == "L0"
    assert s.cadence["per_week"]["post"] == 3

    s2 = strategy_service.update_strategy(
        session, project.id, autonomy="L1", cadence={"per_week": {"reel": 4}}
    )
    assert s2.autonomy == "L1"
    assert s2.cadence == {"per_week": {"reel": 4}}


def test_perception_structure(session: Session, project) -> None:
    signals = perception.perceive(session, project.id)
    assert signals["project_id"] == str(project.id)
    assert "tours" in signals and "calendar" in signals
    assert "performance" in signals and "memory" in signals
    assert "strategy" in signals
    assert isinstance(signals["calendar"]["empty_days"], list)
    # Sinyal metni üretilebilir (boş değil).
    assert "Takvim" in perception.signals_to_text(signals)


def test_record_decisions_from_plan(session: Session, project) -> None:
    run = AgentRun(
        project_id=project.id, goal="haftalık", trigger="manual",
        status="planned", plan={}, steps=[], budget={},
    )
    session.add(run)
    tour = Tour(project_id=project.id, name="Kars Turu")
    session.add(tour)
    session.commit()

    plan_obj = AgentPlan(
        diagnosis="Takvimde boşluk var",
        summary="Haftalık içerik planı",
        tasks=[
            PlanTask(
                kind="poster", tour_id=tour.id, format="4:5",
                scheduled_for="2026-12-10", rationale="Reel post'tan iyi gitti",
            )
        ],
    )
    signals = {
        "tours": [{"id": str(tour.id), "name": "Kars Turu"}],
        "performance": {"published": 0, "total_interactions": 0},
        "calendar": {"upcoming_count": 0, "empty_days": ["2026-12-09"]},
        "memory": {"likes": [], "rejects": [], "insights": []},
        "strategy": {"cadence": {"per_week": {"post": 3}}, "weights": {}},
    }
    created = decisions_mod.record_from_plan(session, run, plan_obj, signals)
    kinds = {d.kind for d in created}
    assert kinds == {"plan", "create"}

    plan_dec = next(d for d in created if d.kind == "plan")
    assert plan_dec.rationale == "Takvimde boşluk var"
    create_dec = next(d for d in created if d.kind == "create")
    assert "Kars Turu" in create_dec.title
    assert create_dec.rationale == "Reel post'tan iyi gitti"
    assert create_dec.status == "proposed"

    # Yeniden planlama eski 'proposed' kararları tazeler (çoğaltmaz).
    again = decisions_mod.record_from_plan(session, run, plan_obj, signals)
    assert len(again) == 2
    assert len(decisions_mod.list_decisions(session, run_id=run.id)) == 2


class _StubProvider:
    name = "stub"

    def __init__(self, tour_id) -> None:  # noqa: ANN001
        self._tour_id = tour_id

    def generate(self, prompt, *, system=None, temperature=0.0, json_format=False):  # noqa: ANN001
        payload = {
            "diagnosis": "Bu hafta takvim boş.",
            "summary": "Haftalık plan",
            "tasks": [
                {
                    "kind": "poster",
                    "tour_id": str(self._tour_id),
                    "format": "4:5",
                    "scheduled_for": _dt.date.today().isoformat(),
                    "note": "Tanıtım",
                    "rationale": "Boş gün doldurur",
                }
            ],
        }
        return types.SimpleNamespace(text=json.dumps(payload, ensure_ascii=False))


def test_plan_run_perceives_and_records_decisions(session: Session, project) -> None:
    tour = Tour(project_id=project.id, name="Doğu Ekspresi")
    session.add(tour)
    session.commit()

    run = orchestrator.create_run(session, project_id=project.id, goal="Bu hafta")
    run = orchestrator.plan_run(session, run, provider=_StubProvider(tour.id))

    assert run.status == "planned"
    assert run.plan["diagnosis"] == "Bu hafta takvim boş."
    decisions = decisions_mod.list_decisions(session, run_id=run.id)
    assert len(decisions) == 2
    assert any(d.kind == "plan" for d in decisions)
    # Takvim de dolduruldu.
    from app.services import calendar as calendar_service

    assert len(calendar_service.list_items(session, project_id=project.id)) == 1


def test_strategy_api(client, project) -> None:
    r = client.get(f"/api/v1/strategy?project_id={project.id}")
    assert r.status_code == 200
    assert r.json()["autonomy"] == "L0"

    r2 = client.put(
        f"/api/v1/strategy?project_id={project.id}",
        json={"autonomy": "L1", "cadence": {"per_week": {"reel": 3}}},
    )
    assert r2.status_code == 200
    assert r2.json()["autonomy"] == "L1"
    assert r2.json()["cadence"] == {"per_week": {"reel": 3}}


def test_reflect_keeps_valid_and_rejects_invalid() -> None:
    import datetime as _dt
    import json
    import types

    from app.agent import planner
    from app.schemas.agent import AgentPlan, PlanTask

    plan = AgentPlan(
        diagnosis="d", summary="s",
        tasks=[PlanTask(kind="poster", format="4:5", scheduled_for=_dt.date.today().isoformat())],
    )

    class _Same:
        def generate(self, prompt, *, system=None, temperature=0.0, json_format=False):  # noqa: ANN001
            return types.SimpleNamespace(text=json.dumps(plan.model_dump(mode="json")))

    out = planner.reflect(
        _Same(), plan_obj=plan, signals_text="", valid_tour_ids=set(),
        max_items=6, today=_dt.date.today(), horizon_days=7,
    )
    assert len(out.tasks) == 1

    class _Bad:
        def generate(self, prompt, *, system=None, temperature=0.0, json_format=False):  # noqa: ANN001
            return types.SimpleNamespace(text="bu json değil")

    out2 = planner.reflect(
        _Bad(), plan_obj=plan, signals_text="", valid_tour_ids=set(),
        max_items=6, today=_dt.date.today(), horizon_days=7,
    )
    assert out2 is plan  # hatalı denetim → orijinal korunur
