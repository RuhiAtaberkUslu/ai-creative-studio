"""Video API endpoint'leri."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.session import get_db
from app.models.video import Video
from app.schemas.job import JobCreated
from app.schemas.video import MotionRenderRequest, VideoRead
from app.services import motion as motion_service
from app.tasks.motion import render_video_task

router = APIRouter(prefix="/videos", tags=["videos"])


@router.get("", response_model=list[VideoRead])
def list_videos(
    project_id: uuid.UUID | None = Query(None),
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[VideoRead]:
    stmt = select(Video).order_by(Video.created_at.desc()).limit(limit)
    if project_id:
        stmt = stmt.where(Video.project_id == project_id)
    return [VideoRead.model_validate(v) for v in db.execute(stmt).scalars().all()]


@router.get("/{video_id}", response_model=VideoRead)
def get_video(video_id: uuid.UUID, db: Session = Depends(get_db)) -> VideoRead:
    video = db.get(Video, video_id)
    if video is None:
        raise NotFoundError("Video bulunamadı.")
    return VideoRead.model_validate(video)


@router.post("/{video_id}/render", response_model=JobCreated, status_code=202)
def render_video(
    video_id: uuid.UUID, data: MotionRenderRequest, db: Session = Depends(get_db)
) -> JobCreated:
    video = db.get(Video, video_id)
    if video is None:
        raise NotFoundError("Video bulunamadı.")
    job = motion_service.create_motion_job(db, video, data.generate_scenes)
    render_video_task.delay(str(job.id))
    return JobCreated(job_id=job.id, status=job.status)
