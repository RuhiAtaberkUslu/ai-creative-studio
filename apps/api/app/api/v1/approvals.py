"""Onay (approval) API endpoint'leri."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.approval import (
    ApprovalDecision,
    ApprovalRead,
    ApprovalSubmit,
    BulkApprove,
    ChangeRequest,
    FailRequest,
    PublishRequest,
    ScheduleRequest,
)
from app.services import approval as approval_service
from app.services import publishing as publishing_service

router = APIRouter(prefix="/approvals", tags=["approvals"])


def _to_read(db: Session, approval) -> ApprovalRead:
    read = ApprovalRead.model_validate(approval)
    read.subject_label = approval_service.subject_label(
        db, approval.subject_type, approval.subject_id
    )
    read.subject_media_id = approval_service.subject_media_id(
        db, approval.subject_type, approval.subject_id
    )
    return read


@router.get("", response_model=list[ApprovalRead])
def list_approvals(
    status: str | None = Query(None),
    state: str | None = Query(None),
    subject_type: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[ApprovalRead]:
    return [
        _to_read(db, approval)
        for approval in approval_service.list_approvals(
            db, status=status, state=state, subject_type=subject_type
        )
    ]


@router.post("", response_model=ApprovalRead, status_code=201)
def submit_approval(
    data: ApprovalSubmit, db: Session = Depends(get_db)
) -> ApprovalRead:
    approval = approval_service.submit_for_approval(
        db, subject_type=data.subject_type, subject_id=data.subject_id
    )
    return _to_read(db, approval)


@router.get("/{approval_id}", response_model=ApprovalRead)
def get_approval(
    approval_id: uuid.UUID, db: Session = Depends(get_db)
) -> ApprovalRead:
    return _to_read(db, approval_service.get_or_404(db, approval_id))


@router.post("/{approval_id}/approve", response_model=ApprovalRead)
def approve(
    approval_id: uuid.UUID,
    data: ApprovalDecision | None = None,
    db: Session = Depends(get_db),
) -> ApprovalRead:
    approval = approval_service.get_or_404(db, approval_id)
    decision = data or ApprovalDecision()
    approval = approval_service.decide(
        db, approval, approve=True, reviewer=decision.reviewer, comment=decision.comment
    )
    return _to_read(db, approval)


@router.post("/{approval_id}/reject", response_model=ApprovalRead)
def reject(
    approval_id: uuid.UUID,
    data: ApprovalDecision | None = None,
    db: Session = Depends(get_db),
) -> ApprovalRead:
    approval = approval_service.get_or_404(db, approval_id)
    decision = data or ApprovalDecision()
    approval = approval_service.decide(
        db, approval, approve=False, reviewer=decision.reviewer, comment=decision.comment
    )
    return _to_read(db, approval)


@router.post("/bulk-approve")
def bulk_approve(data: BulkApprove, db: Session = Depends(get_db)) -> dict:
    """Birden çok içeriği toplu onaylar (sohbet içi toplu onay)."""
    approved = 0
    for approval_id in data.approval_ids:
        try:
            approval = approval_service.get_or_404(db, approval_id)
        except Exception:  # noqa: BLE001 - olmayan kaydı atla
            continue
        if approval.state in ("in_review", "changes_requested"):
            approval_service.decide(db, approval, approve=True, reviewer="bulk")
            approved += 1
    return {"approved": approved}


@router.post("/{approval_id}/request-changes", response_model=ApprovalRead)
def request_changes(
    approval_id: uuid.UUID,
    data: ChangeRequest,
    db: Session = Depends(get_db),
) -> ApprovalRead:
    approval = approval_service.get_or_404(db, approval_id)
    approval = approval_service.request_changes(
        db, approval, note=data.note, reviewer=data.reviewer
    )
    return _to_read(db, approval)


@router.post("/{approval_id}/resubmit", response_model=ApprovalRead)
def resubmit(approval_id: uuid.UUID, db: Session = Depends(get_db)) -> ApprovalRead:
    approval = approval_service.get_or_404(db, approval_id)
    approval = approval_service.resubmit(db, approval)
    return _to_read(db, approval)


@router.post("/{approval_id}/schedule", response_model=ApprovalRead)
def schedule(
    approval_id: uuid.UUID,
    data: ScheduleRequest | None = None,
    db: Session = Depends(get_db),
) -> ApprovalRead:
    approval = approval_service.get_or_404(db, approval_id)
    approval = approval_service.schedule(
        db, approval, scheduled_at=(data.scheduled_at if data else None)
    )
    return _to_read(db, approval)


@router.post("/{approval_id}/publish", response_model=ApprovalRead)
def publish(approval_id: uuid.UUID, db: Session = Depends(get_db)) -> ApprovalRead:
    approval = approval_service.get_or_404(db, approval_id)
    approval = approval_service.publish(db, approval)
    return _to_read(db, approval)


@router.post("/{approval_id}/fail", response_model=ApprovalRead)
def fail(
    approval_id: uuid.UUID, data: FailRequest, db: Session = Depends(get_db)
) -> ApprovalRead:
    approval = approval_service.get_or_404(db, approval_id)
    approval = approval_service.fail(db, approval, error=data.error)
    return _to_read(db, approval)


@router.post("/{approval_id}/publish-meta", response_model=ApprovalRead)
def publish_meta(
    approval_id: uuid.UUID,
    data: PublishRequest | None = None,
    db: Session = Depends(get_db),
) -> ApprovalRead:
    """Onaylı içeriği Meta (Instagram) ile gerçekten yayınlar."""
    approval = approval_service.get_or_404(db, approval_id)
    approval = publishing_service.publish_approval(
        db, approval, caption=(data.caption if data else None)
    )
    return _to_read(db, approval)
