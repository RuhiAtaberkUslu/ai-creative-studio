"""Arka plan işi (ai_jobs) durum yardımcıları."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.job import AIJob


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def mark_running(db: Session, job: AIJob, stage: str, progress: int) -> None:
    job.status = "running"
    job.stage = stage
    job.progress = progress
    job.started_at = job.started_at or _utcnow()
    db.flush()


def mark_succeeded(job: AIJob) -> None:
    job.status = "succeeded"
    job.progress = 100
    job.stage = "Tamamlandı"
    job.finished_at = _utcnow()


def mark_failed(job: AIJob, message: str) -> None:
    job.status = "failed"
    job.error = message
    job.finished_at = _utcnow()
