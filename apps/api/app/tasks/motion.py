"""Animatic (motion) video render Celery görevi."""

from __future__ import annotations

import uuid

from app.db.session import SessionLocal
from app.services.motion import run_motion_job
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.motion.render_video")
def render_video_task(job_id: str) -> str:
    db = SessionLocal()
    try:
        run_motion_job(db, uuid.UUID(job_id))
    finally:
        db.close()
    return job_id
