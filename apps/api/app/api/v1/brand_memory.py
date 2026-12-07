"""Marka hafızası ve ses profili API'si (yönetici düzeyi).

Prompt'a giren marka bağlamını yönetir. Uç kullanıcı bu teknik alanları görmez;
brief/storyboard çalıştırıcıları bağlamı kendileri okur.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.session import get_db
from app.models.brand import Brand
from app.schemas.brand_memory import (
    BrandMemoryItemCreate,
    BrandMemoryItemRead,
    BrandReferencesRequest,
    VoiceProfileRead,
    VoiceProfileUpdate,
)
from app.services import brand_extract as extract_service
from app.services import brand_memory as memory_service
from app.tasks.brand_extract import run_brand_extract_task

router = APIRouter(prefix="/brands", tags=["brand-memory"])


def _require_brand(db: Session, brand_id: uuid.UUID) -> Brand:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise NotFoundError("Marka bulunamadı.")
    return brand


@router.get("/{brand_id}/memory", response_model=list[BrandMemoryItemRead])
def list_memory(
    brand_id: uuid.UUID, kind: str | None = None, db: Session = Depends(get_db)
) -> list[BrandMemoryItemRead]:
    _require_brand(db, brand_id)
    items = memory_service.list_memory_items(db, brand_id, kind=kind)
    return [BrandMemoryItemRead.model_validate(i) for i in items]


@router.post("/{brand_id}/memory", response_model=BrandMemoryItemRead, status_code=201)
def add_memory(
    brand_id: uuid.UUID, data: BrandMemoryItemCreate, db: Session = Depends(get_db)
) -> BrandMemoryItemRead:
    brand = _require_brand(db, brand_id)
    item = memory_service.add_memory_item(
        db,
        brand_id=brand_id,
        kind=data.kind,
        text=data.text,
        weight=data.weight,
        source=data.source,
        tenant_id=brand.tenant_id,
        meta=data.meta,
    )
    return BrandMemoryItemRead.model_validate(item)


@router.get("/{brand_id}/voice", response_model=VoiceProfileRead)
def get_voice(brand_id: uuid.UUID, db: Session = Depends(get_db)) -> VoiceProfileRead:
    brand = _require_brand(db, brand_id)
    profile = memory_service.get_or_create_voice_profile(db, brand_id, tenant_id=brand.tenant_id)
    return VoiceProfileRead.model_validate(profile)


@router.patch("/{brand_id}/voice", response_model=VoiceProfileRead)
def update_voice(
    brand_id: uuid.UUID, data: VoiceProfileUpdate, db: Session = Depends(get_db)
) -> VoiceProfileRead:
    _require_brand(db, brand_id)
    profile = memory_service.update_voice_profile(
        db,
        brand_id,
        language=data.language,
        tone=data.tone,
        summary=data.summary,
        do_list=data.do_list,
        dont_list=data.dont_list,
        status=data.status,
    )
    return VoiceProfileRead.model_validate(profile)


@router.post("/{brand_id}/references", status_code=202)
def extract_from_references(
    brand_id: uuid.UUID, data: BrandReferencesRequest, db: Session = Depends(get_db)
) -> dict:
    """Yüklenen referans tasarımlardan marka kimliği çıkarır (iş kuyruğu)."""
    _require_brand(db, brand_id)
    job = extract_service.create_brand_extract_job(
        db, brand_id=brand_id, media_ids=data.media_ids
    )
    run_brand_extract_task.delay(str(job.id))
    return {"job_id": str(job.id), "status": job.status}
