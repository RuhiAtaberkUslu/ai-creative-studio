"""İçerik takvimi API'si."""

from __future__ import annotations

import datetime as _dt
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.session import get_db
from app.schemas.calendar import CalendarItemCreate, CalendarItemMove, CalendarItemRead
from app.services import calendar as calendar_service

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.get("", response_model=list[CalendarItemRead])
def list_calendar(
    project_id: uuid.UUID | None = Query(None),
    date_from: _dt.date | None = Query(None),
    date_to: _dt.date | None = Query(None),
    db: Session = Depends(get_db),
) -> list[CalendarItemRead]:
    items = calendar_service.list_items(
        db, project_id=project_id, date_from=date_from, date_to=date_to
    )
    reads: list[CalendarItemRead] = []
    for item in items:
        read = CalendarItemRead.model_validate(item)
        read.preview_media_id = calendar_service.preview_media_id(db, item)
        reads.append(read)
    return reads


@router.post("", response_model=CalendarItemRead, status_code=201)
def create_calendar_item(
    data: CalendarItemCreate, db: Session = Depends(get_db)
) -> CalendarItemRead:
    """Takvime elle içerik ekler (kitaplıktan bırakma dahil)."""
    item = calendar_service.create_item(
        db,
        project_id=data.project_id,
        kind=data.kind,
        scheduled_for=data.scheduled_for,
        note=data.note,
        format=data.format,
        tour_id=data.tour_id,
        design_id=data.design_id,
        approval_id=data.approval_id,
    )
    read = CalendarItemRead.model_validate(item)
    read.preview_media_id = calendar_service.preview_media_id(db, item)
    return read


@router.patch("/{item_id}", response_model=CalendarItemRead)
def move_calendar_item(
    item_id: uuid.UUID, data: CalendarItemMove, db: Session = Depends(get_db)
) -> CalendarItemRead:
    """Takvim öğesini başka güne taşır (sürükle-bırak)."""
    item = calendar_service.get_item(db, item_id)
    if item is None:
        raise NotFoundError("Takvim öğesi bulunamadı.")
    item = calendar_service.update_item(db, item, scheduled_for=data.scheduled_for)
    read = CalendarItemRead.model_validate(item)
    read.preview_media_id = calendar_service.preview_media_id(db, item)
    return read


@router.delete("/{item_id}", status_code=204)
def delete_calendar_item(item_id: uuid.UUID, db: Session = Depends(get_db)) -> None:
    item = calendar_service.get_item(db, item_id)
    if item is None:
        raise NotFoundError("Takvim öğesi bulunamadı.")
    calendar_service.delete_item(db, item)
