"""Faz 2 — istatistik toplama Celery görevi (salt-okuma)."""

from __future__ import annotations

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.services import analytics
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.analytics.collect_due")
def collect_due_task() -> int:
    if not get_settings().analytics_enabled:
        return 0
    db = SessionLocal()
    try:
        return analytics.collect_due(db)
    finally:
        db.close()
