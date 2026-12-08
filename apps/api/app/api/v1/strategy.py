"""Faz A — hesap stratejisi API'si (ajanın kalıcı durumu)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.strategy import StrategyRead, StrategyUpdate
from app.services import strategy as strategy_service

router = APIRouter(prefix="/strategy", tags=["strategy"])


@router.get("", response_model=StrategyRead)
def get_strategy(
    project_id: uuid.UUID = Query(...), db: Session = Depends(get_db)
) -> StrategyRead:
    return StrategyRead.model_validate(strategy_service.get_or_create(db, project_id))


@router.put("", response_model=StrategyRead)
def update_strategy(
    data: StrategyUpdate,
    project_id: uuid.UUID = Query(...),
    db: Session = Depends(get_db),
) -> StrategyRead:
    strategy = strategy_service.update_strategy(
        db, project_id,
        goals=data.goals, pillars=data.pillars, cadence=data.cadence,
        kpis=data.kpis, autonomy=data.autonomy, is_active=data.is_active,
        notes=data.notes,
    )
    return StrategyRead.model_validate(strategy)
