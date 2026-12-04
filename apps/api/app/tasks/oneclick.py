"""Tek tıkla kampanya Celery görevi."""

from __future__ import annotations

import uuid

from app.db.session import SessionLocal
from app.services.oneclick import run_one_click_job
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.oneclick.run_campaign")
def run_campaign_task(job_id: str) -> str:
    db = SessionLocal()
    try:
        run_one_click_job(db, uuid.UUID(job_id))
    finally:
        db.close()
    return job_id
