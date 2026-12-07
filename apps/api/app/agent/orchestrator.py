"""Orkestratör (dry-run): hedefi plana çevirir. İçerik ÜRETMEZ, yayın YAPMAZ.

PERCEIVE (tur + marka) → PLAN (LLM + doğrulama) → kaydet. Yürütme (ACT) ve
değerlendirme (EVALUATE) sonraki parçalarda eklenir.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import planner
from app.core.config import get_settings
from app.models.agent import AgentRun
from app.models.project import Project, Tour
from app.providers import text_provider_from_settings
from app.services.brand_memory import brand_context as build_brand_context
from app.services.tenant import default_tenant_id, provider_settings_for_project, tenant_id_for_project

DEFAULT_GOAL = "Bu hafta için içerik planı"


def create_run(
    db: Session, *, project_id: uuid.UUID, goal: str | None = None, trigger: str = "manual"
) -> AgentRun:
    run = AgentRun(
        tenant_id=tenant_id_for_project(db, project_id) or default_tenant_id(db),
        project_id=project_id,
        goal=goal or DEFAULT_GOAL,
        trigger=trigger,
        status="planning",
        plan={},
        steps=[],
        budget={},
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def _tours(db: Session, project_id: uuid.UUID | None) -> list[dict]:
    if not project_id:
        return []
    rows = db.execute(
        select(Tour).where(Tour.project_id == project_id)
        .order_by(Tour.created_at.desc()).limit(10)
    ).scalars().all()
    return [
        {
            "id": str(t.id),
            "name": t.name,
            "destination": t.destination,
            "duration_days": t.duration_days,
        }
        for t in rows
    ]


def plan_run(
    db: Session, run: AgentRun, *, provider=None, max_items: int | None = None,
    horizon_days: int | None = None,
) -> AgentRun:
    settings = get_settings()
    max_items = max_items or settings.agent_max_items
    horizon_days = horizon_days or settings.agent_horizon_days
    project = db.get(Project, run.project_id) if run.project_id else None
    provider = provider or text_provider_from_settings(
        provider_settings_for_project(db, run.project_id)
    )
    run.provider = provider.name
    run.budget = {"max_items": max_items, "horizon_days": horizon_days}
    try:
        tours = _tours(db, run.project_id)
        context = build_brand_context(db, project.brand_id if project else None)
        plan_obj = planner.plan(
            provider, goal=run.goal or "", brand_context=context, tours=tours,
            max_items=max_items, horizon_days=horizon_days,
        )
        run.plan = plan_obj.model_dump(mode="json")
        run.status = "planned"
        run.error = None
        run.steps = (run.steps or []) + [
            {"step": "plan", "status": "ok", "tasks": len(plan_obj.tasks), "provider": provider.name}
        ]
    except Exception as exc:  # noqa: BLE001 - çalışma kaydına yaz
        run.status = "failed"
        run.error = str(exc)[:500]
        run.steps = (run.steps or []) + [
            {"step": "plan", "status": "error", "error": str(exc)[:300]}
        ]
    db.commit()
    db.refresh(run)
    return run


def get_run(db: Session, run_id: uuid.UUID) -> AgentRun | None:
    return db.get(AgentRun, run_id)


def list_runs(db: Session, *, project_id: uuid.UUID | None = None, limit: int = 50) -> list[AgentRun]:
    stmt = select(AgentRun).order_by(AgentRun.created_at.desc()).limit(limit)
    if project_id:
        stmt = stmt.where(AgentRun.project_id == project_id)
    return list(db.execute(stmt).scalars().all())
