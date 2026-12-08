"""Faz A / M2 — İçerik Direktörü: kapalı döngü (algıla → karar → uygula).

Otonomi seviyesine göre davranır:
- **L0:** yalnız önerir (plan + gerekçeli kararlar; üretim yok).
- **L1:** üretir (tasarım/video → onaya gönderir). Onay insanın.
- **L2:** üretir + otomatik onaylar + zamanlar. YAYIN hâlâ `PUBLISHING_ENABLED`
  ana anahtarına bağlıdır (kapalıysa yayınlanmaz).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timezone

from sqlalchemy.orm import Session

from app.agent import decisions as decisions_mod
from app.agent import orchestrator
from app.models.agent import AgentRun
from app.models.approval import Approval
from app.services import approval as approval_service
from app.services import strategy as strategy_service


def start(
    db: Session, *, project_id: uuid.UUID, goal: str | None = None, trigger: str = "manual"
) -> AgentRun:
    return orchestrator.create_run(db, project_id=project_id, goal=goal, trigger=trigger)


def _results(run: AgentRun) -> list[dict]:
    for step in reversed(run.steps or []):
        if step.get("step") == "execute":
            return step.get("results") or []
    return []


def _scheduled_dates(run: AgentRun) -> dict[int, str]:
    out: dict[int, str] = {}
    for idx, task in enumerate((run.plan or {}).get("tasks", []), start=1):
        value = task.get("scheduled_for")
        if value:
            out[idx] = str(value)
    return out


def _datetime_for(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        day = date.fromisoformat(str(value))
    except ValueError:
        return None
    return datetime.combine(day, time(9, 0), tzinfo=timezone.utc)


def _auto_approve_and_schedule(db: Session, run: AgentRun, results: list[dict]) -> None:
    dates = _scheduled_dates(run)
    for result in results:
        approval_id = result.get("approval_id")
        if not approval_id:
            continue
        approval = db.get(Approval, uuid.UUID(str(approval_id)))
        if approval is None:
            continue
        if approval.state == "in_review":
            approval_service.decide(
                db, approval, approve=True, reviewer="director",
                comment="Otomatik onay (L2 otonomi)",
            )
        if approval.state == "approved":
            approval_service.schedule(
                db, approval, scheduled_at=_datetime_for(dates.get(result.get("index")))
            )


def advance(
    db: Session,
    run_id: uuid.UUID,
    *,
    provider=None,
    storage=None,
    generate_scenes=None,
) -> AgentRun | None:
    """Direktör turunu ilerletir: gerekirse planlar, otonomiye göre uygular."""
    run = orchestrator.get_run(db, run_id)
    if run is None:
        return None
    if run.status in ("waiting_approval", "done"):
        return run  # zaten ilerlemiş (idempotent)

    if not (run.plan or {}).get("tasks"):
        run = orchestrator.plan_run(db, run, provider=provider)
    if run.status != "planned":
        return run  # plan başarısız

    strategy = strategy_service.get_or_create(db, run.project_id)
    autonomy = strategy.autonomy or "L0"

    if autonomy in ("L1", "L2"):
        run.status = "running"
        db.commit()
        db.refresh(run)
        run = orchestrator.execute_run(
            db, run, storage=storage, provider=provider, generate_scenes=generate_scenes
        )
        results = _results(run)
        decisions_mod.mark_run_decisions(db, run, results, autonomy=autonomy)
        if autonomy == "L2":
            _auto_approve_and_schedule(db, run, results)
        produced = len([r for r in results if r.get("approval_id")])
        run.steps = (run.steps or []) + [
            {"step": "director", "autonomy": autonomy, "produced": produced}
        ]
        db.commit()
        db.refresh(run)
    else:
        run.steps = (run.steps or []) + [
            {"step": "director", "autonomy": "L0", "note": "yalnızca önerildi (üretim yok)"}
        ]
        db.commit()
        db.refresh(run)
    return run
