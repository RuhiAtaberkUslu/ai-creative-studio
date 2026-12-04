"""Storyboard Celery görevi."""

from __future__ import annotations

import uuid

from app.db.session import SessionLocal
from app.services.storyboard import run_storyboard_job
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.storyboard.run_storyboard")
def run_storyboard_task(job_id: str) -> str:
    db = SessionLocal()
    try:
        run_storyboard_job(db, uuid.UUID(job_id))
    finally:
        db.close()
    return job_id
