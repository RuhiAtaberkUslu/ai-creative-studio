"""Marka kimliği çıkarımı Celery görevi."""

from __future__ import annotations

import uuid

from app.db.session import SessionLocal
from app.services.brand_extract import run_brand_extract_job
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.brand_extract.run")
def run_brand_extract_task(job_id: str) -> str:
    db = SessionLocal()
    try:
        run_brand_extract_job(db, uuid.UUID(job_id))
    finally:
        db.close()
    return job_id
