"""Marka (Brand Intelligence) iş mantığı."""

from __future__ import annotations

import re
import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationError
from app.models.brand import Brand, BrandAsset, BrandGuideline
from app.models.enums import BrandAssetKind
from app.schemas.brand import BrandCreate, BrandGuidelineUpdate, BrandUpdate
from app.services.audit import record_audit
from app.services.brand_memory import ensure_seed_profile
from app.services.media import save_upload
from app.services.tenant import default_tenant_id
from app.storage.base import StorageBackend

BRAND_ASSET_KINDS = {kind.value for kind in BrandAssetKind}

# Türkçe karakterleri ASCII karşılıklarına çevirir.
_TRANSLITERATION = str.maketrans(
    {
        "ı": "i",
        "İ": "i",
        "ş": "s",
        "Ş": "s",
        "ğ": "g",
        "Ğ": "g",
        "ç": "c",
        "Ç": "c",
        "ö": "o",
        "Ö": "o",
        "ü": "u",
        "Ü": "u",
    }
)


def slugify(value: str) -> str:
    value = value.translate(_TRANSLITERATION).lower()
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value or "marka"


def _unique_slug(db: Session, base_slug: str) -> str:
    slug = base_slug
    counter = 2
    while db.execute(select(Brand.id).where(Brand.slug == slug)).first() is not None:
        slug = f"{base_slug}-{counter}"
        counter += 1
    return slug


def create_brand(db: Session, data: BrandCreate) -> Brand:
    slug = _unique_slug(db, data.slug or slugify(data.name))
    brand = Brand(
        tenant_id=default_tenant_id(db),
        name=data.name,
        slug=slug,
        is_active=data.is_active,
        meta=data.meta,
    )
    db.add(brand)
    db.flush()
    record_audit(
        db, action="brand.create", entity_type="brand", entity_id=brand.id
    )
    db.commit()
    db.refresh(brand)
    # Ses profili (boş taslak) marka ile birlikte doğar; P7 çıkarımı doldurur.
    ensure_seed_profile(db, brand.id, tenant_id=brand.tenant_id)
    return brand


def list_brands(db: Session, *, active_only: bool = False) -> list[Brand]:
    stmt = select(Brand).order_by(Brand.created_at.desc())
    if active_only:
        stmt = stmt.where(Brand.is_active.is_(True))
    return list(db.execute(stmt).scalars().all())


def get_brand_or_404(db: Session, brand_id: uuid.UUID) -> Brand:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise NotFoundError("Marka bulunamadı.")
    return brand


def update_brand(db: Session, brand: Brand, data: BrandUpdate) -> Brand:
    if data.name is not None:
        brand.name = data.name
    if data.is_active is not None:
        brand.is_active = data.is_active
    if data.meta is not None:
        brand.meta = data.meta
    record_audit(
        db, action="brand.update", entity_type="brand", entity_id=brand.id
    )
    db.commit()
    db.refresh(brand)
    return brand


def delete_brand(db: Session, brand: Brand) -> None:
    record_audit(
        db,
        action="brand.delete",
        entity_type="brand",
        entity_id=brand.id,
        detail={"name": brand.name},
    )
    db.delete(brand)
    db.commit()


def _ensure_guideline(db: Session, brand: Brand) -> BrandGuideline:
    guideline = brand.guideline
    if guideline is None:
        guideline = BrandGuideline(brand_id=brand.id)
        db.add(guideline)
        db.commit()
        db.refresh(guideline)
    return guideline


def upsert_guideline(
    db: Session, brand: Brand, data: BrandGuidelineUpdate
) -> BrandGuideline:
    guideline = _ensure_guideline(db, brand)
    guideline.colors = [entry.model_dump() for entry in data.colors]
    guideline.fonts = [entry.model_dump(mode="json") for entry in data.fonts]
    guideline.logo_rules = data.logo_rules
    guideline.typography_rules = data.typography_rules
    guideline.tone_of_voice = data.tone_of_voice
    record_audit(
        db,
        action="brand.guideline.update",
        entity_type="brand",
        entity_id=brand.id,
    )
    db.commit()
    db.refresh(guideline)
    return guideline


def primary_logo_asset_id(db: Session, brand_id: uuid.UUID) -> uuid.UUID | None:
    stmt = select(BrandAsset.id).where(
        BrandAsset.brand_id == brand_id,
        BrandAsset.kind == BrandAssetKind.LOGO.value,
        BrandAsset.is_primary.is_(True),
    )
    return db.execute(stmt).scalars().first()


def primary_logo_media_id(db: Session, brand_id: uuid.UUID) -> uuid.UUID | None:
    stmt = select(BrandAsset.media_file_id).where(
        BrandAsset.brand_id == brand_id,
        BrandAsset.kind == BrandAssetKind.LOGO.value,
        BrandAsset.is_primary.is_(True),
    )
    return db.execute(stmt).scalars().first()


def list_brand_assets(db: Session, brand: Brand, *, kind: str | None = None) -> list[BrandAsset]:
    stmt = select(BrandAsset).where(BrandAsset.brand_id == brand.id)
    if kind:
        stmt = stmt.where(BrandAsset.kind == kind)
    stmt = stmt.order_by(BrandAsset.created_at.desc())
    return list(db.execute(stmt).scalars().all())


def add_brand_asset(
    db: Session,
    storage: StorageBackend,
    *,
    brand: Brand,
    data: bytes,
    filename: str | None,
    content_type: str | None,
    kind: str,
    role: str | None = None,
    is_primary: bool = False,
) -> BrandAsset:
    if kind not in BRAND_ASSET_KINDS:
        raise ValidationError(f"Geçersiz varlık türü: {kind}")

    media, _ = save_upload(
        db,
        storage,
        data=data,
        filename=filename,
        content_type=content_type,
        origin="uploaded",
    )

    if is_primary:
        db.execute(
            update(BrandAsset)
            .where(BrandAsset.brand_id == brand.id, BrandAsset.kind == kind)
            .values(is_primary=False)
        )

    asset = BrandAsset(
        brand_id=brand.id,
        media_file_id=media.id,
        kind=kind,
        role=role,
        is_primary=is_primary,
    )
    db.add(asset)
    db.flush()
    record_audit(
        db,
        action="brand_asset.add",
        entity_type="brand_asset",
        entity_id=asset.id,
        detail={"brand_id": str(brand.id), "kind": kind},
    )
    db.commit()
    db.refresh(asset)
    return asset


def get_brand_asset_or_404(db: Session, brand: Brand, asset_id: uuid.UUID) -> BrandAsset:
    asset = db.get(BrandAsset, asset_id)
    if asset is None or asset.brand_id != brand.id:
        raise NotFoundError("Marka varlığı bulunamadı.")
    return asset


def set_primary_asset(db: Session, brand: Brand, asset: BrandAsset) -> BrandAsset:
    db.execute(
        update(BrandAsset)
        .where(BrandAsset.brand_id == brand.id, BrandAsset.kind == asset.kind)
        .values(is_primary=False)
    )
    asset.is_primary = True
    record_audit(
        db,
        action="brand_asset.set_primary",
        entity_type="brand_asset",
        entity_id=asset.id,
    )
    db.commit()
    db.refresh(asset)
    return asset


def delete_brand_asset(db: Session, brand: Brand, asset: BrandAsset) -> None:
    record_audit(
        db,
        action="brand_asset.delete",
        entity_type="brand_asset",
        entity_id=asset.id,
        detail={"brand_id": str(brand.id)},
    )
    db.delete(asset)
    db.commit()
