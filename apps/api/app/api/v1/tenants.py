"""Kiracı (tenant) API'si — yönetici düzeyi.

Sağlayıcı seçimi burada (kiracı düzeyinde) tutulur; uç kullanıcıya açılmaz.
Anahtarlar burada yazılmaz (yalnızca ortam değişkeni/kasa).
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.session import get_db
from app.schemas.tenant import TenantCreate, TenantRead, TenantUpdate
from app.services import tenant as tenant_service

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.get("", response_model=list[TenantRead])
def list_tenants(db: Session = Depends(get_db)) -> list[TenantRead]:
    return [TenantRead.model_validate(t) for t in tenant_service.list_tenants(db)]


@router.post("", response_model=TenantRead, status_code=201)
def create_tenant(data: TenantCreate, db: Session = Depends(get_db)) -> TenantRead:
    tenant = tenant_service.create_tenant(
        db,
        name=data.name,
        slug=data.slug,
        plan=data.plan,
        provider_settings=data.provider_settings,
        meta=data.meta,
    )
    return TenantRead.model_validate(tenant)


@router.get("/default", response_model=TenantRead)
def get_default_tenant(db: Session = Depends(get_db)) -> TenantRead:
    return TenantRead.model_validate(tenant_service.ensure_default_tenant(db))


@router.get("/{tenant_id}", response_model=TenantRead)
def get_tenant(tenant_id: uuid.UUID, db: Session = Depends(get_db)) -> TenantRead:
    tenant = tenant_service.get_tenant(db, tenant_id)
    if tenant is None:
        raise NotFoundError("Kiracı bulunamadı.")
    return TenantRead.model_validate(tenant)


@router.patch("/{tenant_id}", response_model=TenantRead)
def update_tenant(
    tenant_id: uuid.UUID, data: TenantUpdate, db: Session = Depends(get_db)
) -> TenantRead:
    tenant = tenant_service.get_tenant(db, tenant_id)
    if tenant is None:
        raise NotFoundError("Kiracı bulunamadı.")
    if data.name is not None:
        tenant.name = data.name
    if data.plan is not None:
        tenant.plan = data.plan
    if data.status is not None:
        tenant.status = data.status
    if data.provider_settings is not None:
        tenant.provider_settings = data.provider_settings
    if data.meta is not None:
        tenant.meta = data.meta
    db.commit()
    db.refresh(tenant)
    return TenantRead.model_validate(tenant)
