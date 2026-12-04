"""İşlem geçmişi (audit) yardımcıları."""

import uuid

from sqlalchemy.orm import Session

from app.models.approval import AuditLog


def record_audit(
    db: Session,
    *,
    action: str,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    detail: dict | None = None,
) -> AuditLog:
    """Audit kaydı ekler. Çağıran taraf commit etmelidir."""

    entry = AuditLog(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        detail=detail or {},
    )
    db.add(entry)
    return entry
