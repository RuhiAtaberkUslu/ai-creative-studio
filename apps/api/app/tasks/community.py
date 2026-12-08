"""Faz B — topluluk (yorum/DM) Celery görevi: periyodik çek + otomatik cevap."""

from __future__ import annotations

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.project import Project
from app.services import community
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.community.sync_auto_reply")
def sync_auto_reply_task() -> int:
    """Yeni yorum/DM'leri çeker ve (açıksa) otomatik cevap gönderir."""
    settings = get_settings()
    if not settings.community_auto_reply_enabled:
        return 0
    db = SessionLocal()
    total = 0
    try:
        projects = db.execute(select(Project)).scalars().all()
        for project in projects:
            try:
                community.sync(db, project.id)
                result = community.auto_reply_new(db, project.id)
                total += int(result.get("replied", 0))
            except Exception:  # noqa: BLE001 - tek proje hatası akışı durdurmaz
                continue
    finally:
        db.close()
    return total
