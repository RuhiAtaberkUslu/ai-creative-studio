"""Faz A — hesap stratejisi servisi (ajanın kalıcı durumu)."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.strategy import AccountStrategy
from app.services.tenant import tenant_id_for_project

# Yapılandırma varsayılanları (uydurma veri değil; düzenlenebilir başlangıç).
DEFAULT_CADENCE = {"per_week": {"post": 3, "reel": 2, "story": 5}}
DEFAULT_AUTONOMY = "L0"


def get_strategy(db: Session, project_id: uuid.UUID) -> AccountStrategy | None:
    return db.execute(
        select(AccountStrategy).where(AccountStrategy.project_id == project_id)
    ).scalars().first()


def get_or_create(db: Session, project_id: uuid.UUID) -> AccountStrategy:
    strategy = get_strategy(db, project_id)
    if strategy is not None:
        return strategy
    project = db.get(Project, project_id)
    strategy = AccountStrategy(
        tenant_id=tenant_id_for_project(db, project_id),
        project_id=project_id,
        brand_id=project.brand_id if project else None,
        goals=[],
        pillars=[],
        cadence=dict(DEFAULT_CADENCE),
        kpis={},
        weights={},
        autonomy=DEFAULT_AUTONOMY,
    )
    db.add(strategy)
    db.commit()
    db.refresh(strategy)
    return strategy


def update_strategy(
    db: Session,
    project_id: uuid.UUID,
    *,
    goals: list | None = None,
    pillars: list | None = None,
    cadence: dict | None = None,
    kpis: dict | None = None,
    weights: dict | None = None,
    autonomy: str | None = None,
    is_active: bool | None = None,
    notes: str | None = None,
) -> AccountStrategy:
    strategy = get_or_create(db, project_id)
    if goals is not None:
        strategy.goals = list(goals)
    if pillars is not None:
        strategy.pillars = list(pillars)
    if cadence is not None:
        strategy.cadence = dict(cadence)
    if kpis is not None:
        strategy.kpis = dict(kpis)
    if weights is not None:
        strategy.weights = dict(weights)
    if autonomy is not None:
        strategy.autonomy = autonomy if autonomy in ("L0", "L1", "L2") else strategy.autonomy
    if is_active is not None:
        strategy.is_active = bool(is_active)
    if notes is not None:
        strategy.notes = notes
    db.commit()
    db.refresh(strategy)
    return strategy
