"""Faz B — içerik isteği (iş kalemi) servisi."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.request import ContentRequest
from app.services.tenant import tenant_id_for_project

_KINDS = {"image", "change", "content"}
_STATUSES = {"open", "in_progress", "done", "cancelled"}


def create_request(
    db: Session,
    *,
    project_id: uuid.UUID | None,
    kind: str,
    title: str,
    description: str | None = None,
    payload: dict | None = None,
    meta: dict | None = None,
) -> ContentRequest:
    kind = kind if kind in _KINDS else "content"
    request = ContentRequest(
        tenant_id=tenant_id_for_project(db, project_id) if project_id else None,
        project_id=project_id,
        kind=kind,
        title=str(title).strip()[:300] or "İstek",
        description=description,
        payload=payload or {},
        meta=meta or {},
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    return request


def list_requests(
    db: Session,
    *,
    project_id: uuid.UUID | None = None,
    status: str | None = None,
    limit: int = 100,
) -> list[ContentRequest]:
    stmt = select(ContentRequest).order_by(ContentRequest.created_at.desc()).limit(limit)
    if project_id:
        stmt = stmt.where(ContentRequest.project_id == project_id)
    if status:
        stmt = stmt.where(ContentRequest.status == status)
    return list(db.execute(stmt).scalars().all())


def update_status(db: Session, request: ContentRequest, status: str) -> ContentRequest:
    if status in _STATUSES:
        request.status = status
    db.commit()
    db.refresh(request)
    return request
