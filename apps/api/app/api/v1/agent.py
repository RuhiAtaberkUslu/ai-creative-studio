"""Agent (orkestratör) API'si — dry-run planlama.

Bir hedefi plana çevirir; içerik üretmez, yayın yapmaz. Plan `agent_runs`'ta
saklanır. Yürütme sonraki parçalarda eklenir.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agent import orchestrator
from app.agent import decisions as decisions_mod
from app.core.errors import NotFoundError
from app.db.session import get_db
from app.schemas.agent import AgentDecisionRead, AgentRunCreate, AgentRunRead
from app.tasks.agent import (
    director_task,
    execute_content_task,
    plan_content_task,
)

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get("/decisions", response_model=list[AgentDecisionRead])
def list_decisions(
    project_id: uuid.UUID | None = Query(None),
    run_id: uuid.UUID | None = Query(None),
    kind: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[AgentDecisionRead]:
    """Ajanın gerekçeli kararları (Kontrol Odası kaynağı)."""
    return [
        AgentDecisionRead.model_validate(d)
        for d in decisions_mod.list_decisions(
            db, project_id=project_id, run_id=run_id, kind=kind, limit=limit
        )
    ]


@router.get("/runs", response_model=list[AgentRunRead])
def list_runs(
    project_id: uuid.UUID | None = Query(None), db: Session = Depends(get_db)
) -> list[AgentRunRead]:
    return [
        AgentRunRead.model_validate(r)
        for r in orchestrator.list_runs(db, project_id=project_id)
    ]


@router.post("/runs", response_model=AgentRunRead, status_code=202)
def create_run(data: AgentRunCreate, db: Session = Depends(get_db)) -> AgentRunRead:
    run = orchestrator.create_run(
        db, project_id=data.project_id, goal=data.goal, trigger=data.trigger
    )
    plan_content_task.delay(str(run.id))
    return AgentRunRead.model_validate(run)


@router.post("/direct", response_model=AgentRunRead, status_code=202)
def direct(data: AgentRunCreate, db: Session = Depends(get_db)) -> AgentRunRead:
    """İçerik Direktörü turu: algıla → karar ver → (otonomiye göre) uygula.

    L0: yalnız önerir. L1: üretir→onaya. L2: üretir+onaylar+zamanlar (yayın kapılı).
    """
    from app.agent import director

    run = director.start(db, project_id=data.project_id, goal=data.goal, trigger=data.trigger)
    director_task.delay(str(run.id))
    return AgentRunRead.model_validate(run)


@router.get("/runs/{run_id}", response_model=AgentRunRead)
def get_run(run_id: uuid.UUID, db: Session = Depends(get_db)) -> AgentRunRead:
    run = orchestrator.get_run(db, run_id)
    if run is None:
        raise NotFoundError("Çalışma bulunamadı.")
    return AgentRunRead.model_validate(run)


@router.post("/runs/{run_id}/plan", response_model=AgentRunRead, status_code=202)
def replan(run_id: uuid.UUID, db: Session = Depends(get_db)) -> AgentRunRead:
    run = orchestrator.get_run(db, run_id)
    if run is None:
        raise NotFoundError("Çalışma bulunamadı.")
    run.status = "planning"
    db.commit()
    db.refresh(run)
    plan_content_task.delay(str(run.id))
    return AgentRunRead.model_validate(run)


@router.post("/runs/{run_id}/execute", response_model=AgentRunRead, status_code=202)
def execute(run_id: uuid.UUID, db: Session = Depends(get_db)) -> AgentRunRead:
    """Planı icra et (taslak üret → onaya gönder). Yayın yapılmaz."""
    run = orchestrator.get_run(db, run_id)
    if run is None:
        raise NotFoundError("Çalışma bulunamadı.")
    if not (run.plan or {}).get("tasks"):
        raise NotFoundError("Önce bir plan oluşturun.")
    run.status = "running"
    db.commit()
    db.refresh(run)
    execute_content_task.delay(str(run.id))
    return AgentRunRead.model_validate(run)


@router.post("/runs/{run_id}/tasks/{index}/remove", response_model=AgentRunRead)
def remove_task(
    run_id: uuid.UUID, index: int, db: Session = Depends(get_db)
) -> AgentRunRead:
    """Plan içinden bir görevi çıkarır (sohbetten plan düzenleme)."""
    run = orchestrator.get_run(db, run_id)
    if run is None:
        raise NotFoundError("Çalışma bulunamadı.")
    run = orchestrator.remove_task(db, run, index)
    return AgentRunRead.model_validate(run)
