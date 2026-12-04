"""Dashboard için gerçek veri toplama servisi.

Tüm sayımlar doğrudan veritabanından gelir; gösterilen veri sahtelenmez.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.approval import Approval
from app.models.brand import Brand
from app.models.design import Design
from app.models.job import AIJob
from app.models.media import MediaFile
from app.models.project import Campaign, Project, Tour
from app.schemas.dashboard import (
    DashboardCounts,
    DashboardSummary,
    RecentMedia,
    RecentProject,
    RunningJob,
)


def _count(db: Session, model, *conditions) -> int:
    stmt = select(func.count()).select_from(model)
    for condition in conditions:
        stmt = stmt.where(condition)
    return db.execute(stmt).scalar_one()


def get_summary(db: Session) -> DashboardSummary:
    counts = DashboardCounts(
        brands=_count(db, Brand),
        projects=_count(db, Project),
        active_projects=_count(db, Project, Project.status == "active"),
        tours=_count(db, Tour),
        campaigns=_count(db, Campaign),
        active_campaigns=_count(
            db, Campaign, Campaign.status.in_(["generating", "review"])
        ),
        designs=_count(db, Design),
        pending_approvals=_count(db, Approval, Approval.status == "pending"),
        media_files=_count(db, MediaFile),
        images=_count(db, MediaFile, MediaFile.category == "image"),
        running_jobs=_count(db, AIJob, AIJob.status.in_(["queued", "running"])),
    )

    recent_projects = list(
        db.execute(
            select(Project).order_by(Project.created_at.desc()).limit(5)
        ).scalars()
    )
    recent_media = list(
        db.execute(
            select(MediaFile).order_by(MediaFile.created_at.desc()).limit(6)
        ).scalars()
    )
    running_jobs = list(
        db.execute(
            select(AIJob)
            .where(AIJob.status.in_(["queued", "running"]))
            .order_by(AIJob.created_at.desc())
            .limit(5)
        ).scalars()
    )

    return DashboardSummary(
        counts=counts,
        recent_projects=[RecentProject.model_validate(p) for p in recent_projects],
        recent_media=[RecentMedia.model_validate(m) for m in recent_media],
        running_jobs=[RunningJob.model_validate(j) for j in running_jobs],
    )
