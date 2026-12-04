"""Brand Intelligence API endpoint'leri."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.brand import (
    BrandAssetRead,
    BrandCreate,
    BrandGuidelineRead,
    BrandGuidelineUpdate,
    BrandListItem,
    BrandRead,
    BrandUpdate,
)
from app.services import brand as brand_service
from app.storage import get_storage
from app.storage.base import StorageBackend

router = APIRouter(prefix="/brands", tags=["brands"])


def _to_list_item(db: Session, brand) -> BrandListItem:
    return BrandListItem(
        id=brand.id,
        name=brand.name,
        slug=brand.slug,
        is_active=brand.is_active,
        meta=brand.meta,
        created_at=brand.created_at,
        updated_at=brand.updated_at,
        has_guideline=brand.guideline is not None,
        primary_logo_id=brand_service.primary_logo_asset_id(db, brand.id),
    )


@router.get("", response_model=list[BrandListItem])
def list_brands(
    active_only: bool = Query(False),
    db: Session = Depends(get_db),
) -> list[BrandListItem]:
    brands = brand_service.list_brands(db, active_only=active_only)
    return [_to_list_item(db, brand) for brand in brands]


@router.post("", response_model=BrandRead, status_code=201)
def create_brand(
    data: BrandCreate, db: Session = Depends(get_db)
) -> BrandRead:
    brand = brand_service.create_brand(db, data)
    return BrandRead.model_validate(brand)


@router.get("/{brand_id}", response_model=BrandRead)
def get_brand(brand_id: uuid.UUID, db: Session = Depends(get_db)) -> BrandRead:
    return BrandRead.model_validate(brand_service.get_brand_or_404(db, brand_id))


@router.patch("/{brand_id}", response_model=BrandRead)
def update_brand(
    brand_id: uuid.UUID, data: BrandUpdate, db: Session = Depends(get_db)
) -> BrandRead:
    brand = brand_service.get_brand_or_404(db, brand_id)
    return BrandRead.model_validate(brand_service.update_brand(db, brand, data))


@router.delete("/{brand_id}", status_code=204)
def delete_brand(brand_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    brand = brand_service.get_brand_or_404(db, brand_id)
    brand_service.delete_brand(db, brand)
    return Response(status_code=204)


@router.get("/{brand_id}/guideline", response_model=BrandGuidelineRead)
def get_guideline(
    brand_id: uuid.UUID, db: Session = Depends(get_db)
) -> BrandGuidelineRead:
    brand = brand_service.get_brand_or_404(db, brand_id)
    guideline = brand.guideline
    if guideline is None:
        return BrandGuidelineRead()
    return BrandGuidelineRead.model_validate(guideline)


@router.put("/{brand_id}/guideline", response_model=BrandGuidelineRead)
def update_guideline(
    brand_id: uuid.UUID,
    data: BrandGuidelineUpdate,
    db: Session = Depends(get_db),
) -> BrandGuidelineRead:
    brand = brand_service.get_brand_or_404(db, brand_id)
    guideline = brand_service.upsert_guideline(db, brand, data)
    return BrandGuidelineRead.model_validate(guideline)


@router.get("/{brand_id}/assets", response_model=list[BrandAssetRead])
def list_assets(
    brand_id: uuid.UUID,
    kind: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[BrandAssetRead]:
    brand = brand_service.get_brand_or_404(db, brand_id)
    assets = brand_service.list_brand_assets(db, brand, kind=kind)
    return [BrandAssetRead.model_validate(asset) for asset in assets]


@router.post("/{brand_id}/assets", response_model=BrandAssetRead, status_code=201)
async def upload_asset(
    brand_id: uuid.UUID,
    file: UploadFile = File(...),
    kind: str = Form(...),
    role: str | None = Form(None),
    is_primary: bool = Form(False),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> BrandAssetRead:
    brand = brand_service.get_brand_or_404(db, brand_id)
    data = await file.read()
    asset = brand_service.add_brand_asset(
        db,
        storage,
        brand=brand,
        data=data,
        filename=file.filename,
        content_type=file.content_type,
        kind=kind,
        role=role,
        is_primary=is_primary,
    )
    return BrandAssetRead.model_validate(asset)


@router.post("/{brand_id}/assets/{asset_id}/primary", response_model=BrandAssetRead)
def set_primary_asset(
    brand_id: uuid.UUID, asset_id: uuid.UUID, db: Session = Depends(get_db)
) -> BrandAssetRead:
    brand = brand_service.get_brand_or_404(db, brand_id)
    asset = brand_service.get_brand_asset_or_404(db, brand, asset_id)
    asset = brand_service.set_primary_asset(db, brand, asset)
    return BrandAssetRead.model_validate(asset)


@router.delete("/{brand_id}/assets/{asset_id}", status_code=204)
def delete_asset(
    brand_id: uuid.UUID, asset_id: uuid.UUID, db: Session = Depends(get_db)
) -> Response:
    brand = brand_service.get_brand_or_404(db, brand_id)
    asset = brand_service.get_brand_asset_or_404(db, brand, asset_id)
    brand_service.delete_brand_asset(db, brand, asset)
    return Response(status_code=204)
