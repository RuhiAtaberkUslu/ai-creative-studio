"""Meta yayın Celery görevi — zamanı gelen onaylı içerikleri yayınlar."""

from __future__ import annotations

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.services import publishing
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.publishing.publish_due")
def publish_due_task() -> int:
    settings = get_settings()
    if not settings.meta_enabled:
        return 0
    db = SessionLocal()
    try:
        return publishing.publish_due(db)
    finally:
        db.close()
