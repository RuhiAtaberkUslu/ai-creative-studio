"""Sürüm (versiyon) kaydı yardımcıları."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.approval import Version


def record_version(
    db: Session,
    *,
    entity_type: str,
    entity_id: uuid.UUID,
    snapshot: dict,
    change_note: str | None = None,
) -> Version:
    """Bir varlık için yeni sürüm kaydı oluşturur. Çağıran commit etmelidir."""

    current = db.execute(
        select(func.max(Version.version_no)).where(
            Version.entity_type == entity_type,
            Version.entity_id == entity_id,
        )
    ).scalar()
    version = Version(
        entity_type=entity_type,
        entity_id=entity_id,
        version_no=(current or 0) + 1,
        snapshot=snapshot,
        change_note=change_note,
    )
    db.add(version)
    return version


def list_versions(
    db: Session, entity_type: str, entity_id: uuid.UUID
) -> list[Version]:
    stmt = (
        select(Version)
        .where(Version.entity_type == entity_type, Version.entity_id == entity_id)
        .order_by(Version.version_no.desc())
    )
    return list(db.execute(stmt).scalars().all())
