"""Arka plan işleri (ai_jobs) API endpoint'leri."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.session import get_db
from app.models.job import AIJob
from app.schemas.job import JobRead

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=list[JobRead])
def list_jobs(
    job_type: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[JobRead]:
    stmt = select(AIJob).order_by(AIJob.created_at.desc()).limit(limit)
    if job_type:
        stmt = stmt.where(AIJob.job_type == job_type)
    if status:
        stmt = stmt.where(AIJob.status == status)
    return [JobRead.model_validate(job) for job in db.execute(stmt).scalars().all()]


@router.get("/{job_id}", response_model=JobRead)
def get_job(job_id: uuid.UUID, db: Session = Depends(get_db)) -> JobRead:
    job = db.get(AIJob, job_id)
    if job is None:
        raise NotFoundError("İş bulunamadı.")
    return JobRead.model_validate(job)
