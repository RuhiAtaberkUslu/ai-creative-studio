"""İçerik takvimi servisi — agent planından otomatik doldurma."""

from __future__ import annotations

import datetime as _dt
import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.agent import AgentRun
from app.models.calendar import CalendarItem
from app.models.design import Design
from app.models.video import Video
from app.services.tenant import tenant_id_for_project


def _parse_day(value: str | None) -> _dt.date | None:
    if not value:
        return None
    try:
        return _dt.date.fromisoformat(str(value))
    except ValueError:
        return None


def materialize_from_run(db: Session, run: AgentRun) -> list[CalendarItem]:
    """Agent planındaki görevleri takvim öğelerine dönüştürür (idempotent)."""
    existing = db.execute(
        select(CalendarItem).where(CalendarItem.agent_run_id == run.id)
    ).scalars().first()
    if existing is not None:
        return []
    items: list[CalendarItem] = []
    for idx, task in enumerate((run.plan or {}).get("tasks", []), start=1):
        item = CalendarItem(
            tenant_id=tenant_id_for_project(db, run.project_id),
            project_id=run.project_id,
            agent_run_id=run.id,
            tour_id=uuid.UUID(str(task["tour_id"])) if task.get("tour_id") else None,
            task_index=idx,
            kind=task.get("kind") or "poster",
            format=task.get("format"),
            scheduled_for=_parse_day(task.get("scheduled_for")) or _dt.date.today(),
            status="planned",
            source="agent",
            note=task.get("note"),
            meta={},
        )
        db.add(item)
        items.append(item)
    db.commit()
    for item in items:
        db.refresh(item)
    return items


def reset_for_run(db: Session, run: AgentRun) -> list[CalendarItem]:
    """Plan değişince takvim öğelerini yeniden üretir (önce siler)."""
    db.execute(delete(CalendarItem).where(CalendarItem.agent_run_id == run.id))
    db.commit()
    return materialize_from_run(db, run)


def _find(db: Session, agent_run_id: uuid.UUID, task_index: int) -> CalendarItem | None:
    return db.execute(
        select(CalendarItem).where(
            CalendarItem.agent_run_id == agent_run_id,
            CalendarItem.task_index == task_index,
        )
    ).scalars().first()


def link_artifact(
    db: Session,
    *,
    agent_run_id: uuid.UUID,
    task_index: int,
    design_id: uuid.UUID | None = None,
    approval_id: uuid.UUID | None = None,
    status: str = "in_review",
    meta_extra: dict | None = None,
) -> CalendarItem | None:
    item = _find(db, agent_run_id, task_index)
    if item is not None:
        if design_id is not None:
            item.design_id = design_id
        if approval_id is not None:
            item.approval_id = approval_id
        item.status = status
        if meta_extra:
            item.meta = {**(item.meta or {}), **meta_extra}
        db.commit()
        db.refresh(item)
    return item


def link_design(
    db: Session,
    *,
    agent_run_id: uuid.UUID,
    task_index: int,
    design_id: uuid.UUID,
    approval_id: uuid.UUID,
    status: str = "in_review",
) -> CalendarItem | None:
    return link_artifact(
        db, agent_run_id=agent_run_id, task_index=task_index,
        design_id=design_id, approval_id=approval_id, status=status,
    )


def list_items(
    db: Session,
    *,
    project_id: uuid.UUID | None = None,
    date_from: _dt.date | None = None,
    date_to: _dt.date | None = None,
    limit: int = 300,
) -> list[CalendarItem]:
    stmt = select(CalendarItem).order_by(CalendarItem.scheduled_for.asc()).limit(limit)
    if project_id:
        stmt = stmt.where(CalendarItem.project_id == project_id)
    if date_from:
        stmt = stmt.where(CalendarItem.scheduled_for >= date_from)
    if date_to:
        stmt = stmt.where(CalendarItem.scheduled_for <= date_to)
    return list(db.execute(stmt).scalars().all())


def preview_media_id(db: Session, item: CalendarItem) -> uuid.UUID | None:
    """Önizleme için görsel/video medya id'si."""
    if item.design_id:
        design = db.get(Design, item.design_id)
        return design.media_file_id if design else None
    video_id = (item.meta or {}).get("video_id")
    if video_id:
        video = db.get(Video, uuid.UUID(str(video_id)))
        return video.output_file_id if video else None
    return None


def get_item(db: Session, item_id: uuid.UUID) -> CalendarItem | None:
    return db.get(CalendarItem, item_id)


def create_item(
    db: Session,
    *,
    project_id: uuid.UUID | None,
    kind: str,
    scheduled_for: _dt.date | None = None,
    note: str | None = None,
    format: str | None = None,
    tour_id: uuid.UUID | None = None,
    status: str = "planned",
) -> CalendarItem:
    item = CalendarItem(
        tenant_id=tenant_id_for_project(db, project_id) if project_id else None,
        project_id=project_id,
        tour_id=tour_id,
        kind=kind or "poster",
        format=format,
        scheduled_for=scheduled_for or _dt.date.today(),
        status=status,
        source="manual",
        note=note,
        meta={},
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_item(
    db: Session,
    item: CalendarItem,
    *,
    scheduled_for: _dt.date | None = None,
    kind: str | None = None,
    note: str | None = None,
    status: str | None = None,
) -> CalendarItem:
    if scheduled_for is not None:
        item.scheduled_for = scheduled_for
    if kind is not None:
        item.kind = kind
    if note is not None:
        item.note = note
    if status is not None:
        item.status = status
    db.commit()
    db.refresh(item)
    return item


def delete_item(db: Session, item: CalendarItem) -> None:
    db.delete(item)
    db.commit()
