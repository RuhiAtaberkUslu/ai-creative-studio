"""Onay akışı (approval) iş mantığı.

Bir varlık (tasarım/video/kampanya/export) onaya gönderilir; onaylanınca
ilgili kaydın durumu güncellenir ve sürüm/audit kaydı düşülür.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationError
from app.models.approval import Approval
from app.models.design import Design
from app.models.template import Template
from app.services.audit import record_audit

SUBJECT_TYPES = {"design", "video", "campaign", "export"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _set_subject_status(
    db: Session, subject_type: str, subject_id: uuid.UUID, status: str
) -> None:
    if subject_type == "design":
        design = db.get(Design, subject_id)
        if design is not None:
            design.status = status


def subject_label(db: Session, subject_type: str, subject_id: uuid.UUID) -> str | None:
    if subject_type == "design":
        design = db.get(Design, subject_id)
        if design is not None:
            template = db.get(Template, design.template_id) if design.template_id else None
            name = template.name if template else "Tasarım"
            return f"{name} · {str(design.id)[:6]}"
    return None


def submit_for_approval(
    db: Session, *, subject_type: str, subject_id: uuid.UUID
) -> Approval:
    if subject_type not in SUBJECT_TYPES:
        raise ValidationError(f"Geçersiz onay konusu: {subject_type}")
    if subject_type == "design" and db.get(Design, subject_id) is None:
        raise NotFoundError("Tasarım bulunamadı.")

    existing = db.execute(
        select(Approval).where(
            Approval.subject_type == subject_type,
            Approval.subject_id == subject_id,
            Approval.status == "pending",
        )
    ).scalars().first()
    if existing is not None:
        return existing

    approval = Approval(
        subject_type=subject_type, subject_id=subject_id, status="pending"
    )
    db.add(approval)
    _set_subject_status(db, subject_type, subject_id, "review")
    record_audit(
        db,
        action="approval.submit",
        entity_type=subject_type,
        entity_id=subject_id,
    )
    db.commit()
    db.refresh(approval)
    return approval


def decide(
    db: Session,
    approval: Approval,
    *,
    approve: bool,
    reviewer: str | None = None,
    comment: str | None = None,
) -> Approval:
    approval.status = "approved" if approve else "rejected"
    approval.reviewer = reviewer
    approval.comment = comment
    approval.decided_at = _utcnow()
    _set_subject_status(db, approval.subject_type, approval.subject_id, approval.status)
    record_audit(
        db,
        action=f"approval.{approval.status}",
        entity_type=approval.subject_type,
        entity_id=approval.subject_id,
        detail={"comment": comment} if comment else {},
    )
    db.commit()
    db.refresh(approval)
    return approval


def list_approvals(
    db: Session,
    *,
    status: str | None = None,
    subject_type: str | None = None,
    limit: int = 100,
) -> list[Approval]:
    stmt = select(Approval).order_by(Approval.created_at.desc()).limit(limit)
    if status:
        stmt = stmt.where(Approval.status == status)
    if subject_type:
        stmt = stmt.where(Approval.subject_type == subject_type)
    return list(db.execute(stmt).scalars().all())


def get_or_404(db: Session, approval_id: uuid.UUID) -> Approval:
    approval = db.get(Approval, approval_id)
    if approval is None:
        raise NotFoundError("Onay kaydı bulunamadı.")
    return approval
