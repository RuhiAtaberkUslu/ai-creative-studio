"""Faz B — içerik isteği (iş kalemi) API'si."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.session import get_db
from app.models.request import ContentRequest
from app.schemas.request import RequestCreate, RequestRead, RequestStatusUpdate
from app.services import request as request_service

router = APIRouter(prefix="/requests", tags=["requests"])


@router.get("", response_model=list[RequestRead])
def list_requests(
    project_id: uuid.UUID | None = Query(None),
    status: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[RequestRead]:
    return [
        RequestRead.model_validate(r)
        for r in request_service.list_requests(db, project_id=project_id, status=status)
    ]


@router.post("", response_model=RequestRead, status_code=201)
def create_request(data: RequestCreate, db: Session = Depends(get_db)) -> RequestRead:
    request = request_service.create_request(
        db, project_id=data.project_id, kind=data.kind,
        title=data.title, description=data.description,
    )
    return RequestRead.model_validate(request)


@router.patch("/{request_id}", response_model=RequestRead)
def update_request(
    request_id: uuid.UUID, data: RequestStatusUpdate, db: Session = Depends(get_db)
) -> RequestRead:
    request = db.get(ContentRequest, request_id)
    if request is None:
        raise NotFoundError("İstek bulunamadı.")
    return RequestRead.model_validate(request_service.update_status(db, request, data.status))
