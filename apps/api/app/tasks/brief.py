"""Brief üretimi Celery görevi."""

from __future__ import annotations

import uuid

from app.db.session import SessionLocal
from app.services.brief import run_brief_job
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.brief.generate_brief")
def generate_brief_task(job_id: str) -> str:
    db = SessionLocal()
    try:
        run_brief_job(db, uuid.UUID(job_id))
    finally:
        db.close()
    return job_id
