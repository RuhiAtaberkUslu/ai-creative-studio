"""Agent (orkestratör) Celery görevleri.

- ``plan_content_task``: bir AgentRun'ın planını üretir (dry-run).
- ``weekly_planning_task``: haftalık otomatik dry-run planlama (beat).
"""

from __future__ import annotations

import uuid

from sqlalchemy import select

from app.agent import orchestrator
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.project import Project
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.agent.plan_content")
def plan_content_task(run_id: str) -> str:
    db = SessionLocal()
    try:
        run = orchestrator.get_run(db, uuid.UUID(run_id))
        if run is not None:
            orchestrator.plan_run(db, run)
    finally:
        db.close()
    return run_id


@celery_app.task(name="app.tasks.agent.execute_content")
def execute_content_task(run_id: str) -> str:
    db = SessionLocal()
    try:
        run = orchestrator.get_run(db, uuid.UUID(run_id))
        if run is not None:
            orchestrator.execute_run(db, run)
    finally:
        db.close()
    return run_id


@celery_app.task(name="app.tasks.agent.weekly_planning")
def weekly_planning_task() -> int:
    """Marka bağlı projeler için haftalık dry-run plan oluşturur."""
    settings = get_settings()
    if not settings.agent_weekly_enabled:
        return 0
    db = SessionLocal()
    created = 0
    try:
        projects = db.execute(
            select(Project).where(Project.brand_id.is_not(None))
        ).scalars().all()
        for project in projects:
            run = orchestrator.create_run(db, project_id=project.id, trigger="schedule")
            orchestrator.plan_run(db, run)
            created += 1
    finally:
        db.close()
    return created
