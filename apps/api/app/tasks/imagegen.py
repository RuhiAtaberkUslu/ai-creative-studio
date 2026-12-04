"""Görsel üretimi Celery görevi."""

from __future__ import annotations

import uuid

from app.db.session import SessionLocal
from app.services.imagegen import run_image_job
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.imagegen.generate_image")
def generate_image_task(job_id: str) -> str:
    db = SessionLocal()
    try:
        run_image_job(db, uuid.UUID(job_id))
    finally:
        db.close()
    return job_id
