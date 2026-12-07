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
from app.models.project import Campaign, Project
from app.models.template import Template
from app.models.video import Video
from app.services.audit import record_audit
from app.services.brand_memory import add_memory_item
from app.services.tenant import tenant_id_for_project

SUBJECT_TYPES = {"design", "video", "campaign", "export"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _subject_project_id(db: Session, subject_type: str, subject_id: uuid.UUID) -> uuid.UUID | None:
    if subject_type == "design":
        obj = db.get(Design, subject_id)
    elif subject_type == "video":
        obj = db.get(Video, subject_id)
    elif subject_type == "campaign":
        obj = db.get(Campaign, subject_id)
    else:
        obj = None
    return getattr(obj, "project_id", None) if obj else None


def _feed_brand_memory(
    db: Session, subject_type: str, subject_id: uuid.UUID, *, kind: str, text: str | None
) -> None:
    """Onay/ret notunu marka hafızasına işler (kiracı markasına)."""
    note = (text or "").strip()
    if not note:
        return
    project_id = _subject_project_id(db, subject_type, subject_id)
    project = db.get(Project, project_id) if project_id else None
    if project is None or not project.brand_id:
        return
    add_memory_item(
        db,
        brand_id=project.brand_id,
        kind=kind,
        text=note,
        source="approval",
        tenant_id=tenant_id_for_project(db, project_id),
    )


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


def subject_media_id(db: Session, subject_type: str, subject_id: uuid.UUID) -> uuid.UUID | None:
    """Onay görseli için medya id'si (tasarım/video)."""
    if subject_type == "design":
        design = db.get(Design, subject_id)
        return design.media_file_id if design is not None else None
    if subject_type == "video":
        video = db.get(Video, subject_id)
        return video.output_file_id if video is not None else None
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
        subject_type=subject_type, subject_id=subject_id, status="pending", state="in_review"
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
    if approval.state not in ("in_review", "changes_requested"):
        raise ValidationError(f"Bu durumda karar verilemez: {approval.state}")
    approval.status = "approved" if approve else "rejected"
    approval.state = "approved" if approve else "changes_requested"
    approval.reviewer = reviewer
    approval.comment = comment
    if not approve:
        approval.change_note = comment
    approval.decided_at = _utcnow()
    _set_subject_status(db, approval.subject_type, approval.subject_id, approval.status)
    _feed_brand_memory(
        db, approval.subject_type, approval.subject_id,
        kind="like" if approve else "reject", text=comment,
    )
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


def request_changes(
    db: Session,
    approval: Approval,
    *,
    note: str,
    reviewer: str | None = None,
) -> Approval:
    """Düz cümleyle değişiklik isteği; not bir sonraki üretime marka hafızası olarak girer."""
    if not (note or "").strip():
        raise ValidationError("Değişiklik notu gerekli.")
    if approval.state not in ("in_review", "changes_requested", "approved"):
        raise ValidationError(f"Bu durumda değişiklik istenemez: {approval.state}")
    approval.state = "changes_requested"
    approval.status = "pending"
    approval.change_note = note
    approval.comment = note
    if reviewer:
        approval.reviewer = reviewer
    _set_subject_status(db, approval.subject_type, approval.subject_id, "review")
    _feed_brand_memory(db, approval.subject_type, approval.subject_id, kind="reject", text=note)
    record_audit(
        db, action="approval.changes_requested", entity_type=approval.subject_type,
        entity_id=approval.subject_id, detail={"note": note},
    )
    db.commit()
    db.refresh(approval)
    return approval


def resubmit(db: Session, approval: Approval) -> Approval:
    if approval.state not in ("changes_requested", "failed", "draft"):
        raise ValidationError(f"Bu durumda yeniden gönderilemez: {approval.state}")
    approval.state = "in_review"
    approval.status = "pending"
    _set_subject_status(db, approval.subject_type, approval.subject_id, "review")
    record_audit(
        db, action="approval.resubmit", entity_type=approval.subject_type,
        entity_id=approval.subject_id,
    )
    db.commit()
    db.refresh(approval)
    return approval


def schedule(db: Session, approval: Approval, *, scheduled_at: datetime | None = None) -> Approval:
    if approval.state != "approved":
        raise ValidationError(f"Yalnızca onaylı içerik zamanlanabilir (durum: {approval.state}).")
    approval.state = "scheduled"
    approval.scheduled_at = scheduled_at or _utcnow()
    record_audit(
        db, action="approval.scheduled", entity_type=approval.subject_type,
        entity_id=approval.subject_id,
    )
    db.commit()
    db.refresh(approval)
    return approval


def publish(db: Session, approval: Approval) -> Approval:
    if approval.state not in ("scheduled", "approved"):
        raise ValidationError(f"Bu durumda yayınlanamaz: {approval.state}")
    approval.state = "published"
    approval.published_at = _utcnow()
    approval.error = None
    record_audit(
        db, action="approval.published", entity_type=approval.subject_type,
        entity_id=approval.subject_id,
    )
    db.commit()
    db.refresh(approval)
    return approval


def fail(db: Session, approval: Approval, *, error: str) -> Approval:
    approval.state = "failed"
    approval.error = error
    record_audit(
        db, action="approval.failed", entity_type=approval.subject_type,
        entity_id=approval.subject_id, detail={"error": error},
    )
    db.commit()
    db.refresh(approval)
    return approval


def list_approvals(
    db: Session,
    *,
    status: str | None = None,
    state: str | None = None,
    subject_type: str | None = None,
    limit: int = 100,
) -> list[Approval]:
    stmt = select(Approval).order_by(Approval.created_at.desc()).limit(limit)
    if status:
        stmt = stmt.where(Approval.status == status)
    if state:
        stmt = stmt.where(Approval.state == state)
    if subject_type:
        stmt = stmt.where(Approval.subject_type == subject_type)
    return list(db.execute(stmt).scalars().all())


def get_or_404(db: Session, approval_id: uuid.UUID) -> Approval:
    approval = db.get(Approval, approval_id)
    if approval is None:
        raise NotFoundError("Onay kaydı bulunamadı.")
    return approval
