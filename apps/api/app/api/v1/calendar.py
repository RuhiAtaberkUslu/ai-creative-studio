"""İçerik takvimi API'si."""

from __future__ import annotations

import datetime as _dt
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.calendar import CalendarItemRead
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
