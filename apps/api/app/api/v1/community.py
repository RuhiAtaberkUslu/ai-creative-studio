"""Faz B — topluluk (yorum/DM) API'si.

Okuma + taslak serbest; GÖNDERME ayrı ve kapılıdır (tool üzerinden).
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.community import CommunityRead, CommunityStatusUpdate
from app.services import community as community_service

router = APIRouter(prefix="/community", tags=["community"])


@router.get("", response_model=list[CommunityRead])
def list_community(
    project_id: uuid.UUID | None = Query(None),
    status: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[CommunityRead]:
    return [
        CommunityRead.model_validate(i)
        for i in community_service.list_items(db, project_id=project_id, status=status)
    ]


@router.post("/sync")
def sync_community(project_id: uuid.UUID = Query(...), db: Session = Depends(get_db)) -> dict:
    return community_service.sync(db, project_id)


@router.post("/{item_id}/draft", response_model=CommunityRead)
def draft_reply(item_id: uuid.UUID, db: Session = Depends(get_db)) -> CommunityRead:
    item = community_service.get_or_404(db, item_id)
    return CommunityRead.model_validate(community_service.draft_reply(db, item))


@router.patch("/{item_id}", response_model=CommunityRead)
def update_status(
    item_id: uuid.UUID, data: CommunityStatusUpdate, db: Session = Depends(get_db)
) -> CommunityRead:
    item = community_service.get_or_404(db, item_id)
    return CommunityRead.model_validate(community_service.set_status(db, item, data.status))


@router.patch("/{item_id}/draft-text", response_model=CommunityRead)
def set_draft_text(
    item_id: uuid.UUID, data: DraftTextUpdate, db: Session = Depends(get_db)
) -> CommunityRead:
    """İnsanın yazdığı taslağı kaydeder (AI destekten bağımsız)."""
    item = community_service.get_or_404(db, item_id)
    item.draft_reply = data.text[:1000]
    db.commit()
    db.refresh(item)
    return CommunityRead.model_validate(item)


@router.post("/{item_id}/send", response_model=CommunityRead)
def send_reply(item_id: uuid.UUID, db: Session = Depends(get_db)) -> CommunityRead:
    """Onaylı taslağı gönderir (COMMUNITY_SEND_ENABLED kapısı + test profili)."""
    item = community_service.get_or_404(db, item_id)
    return CommunityRead.model_validate(community_service.send_reply(db, item))
