"""Kiracı (tenant) servisi.

Çok kiracılı yapının temeli: varsayılan kiracıyı oluşturur/verir ve kaynakları
bir kiracıya bağlamak için yardımcılar sunar. Sağlayıcı seçimi kiracı düzeyinde
tutulur (anahtar yok).
"""

from __future__ import annotations

import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.tenant import Tenant

DEFAULT_TENANT_SLUG = "erova"
DEFAULT_TENANT_NAME = "Erova Travel"


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-") or "tenant"


def ensure_default_tenant(db: Session) -> Tenant:
    """Varsayılan kiracıyı getirir; yoksa oluşturur (Erova)."""
    tenant = db.execute(
        select(Tenant).where(Tenant.slug == DEFAULT_TENANT_SLUG)
    ).scalars().first()
    if tenant is None:
        tenant = Tenant(
            name=DEFAULT_TENANT_NAME,
            slug=DEFAULT_TENANT_SLUG,
            plan="local",
            status="active",
            provider_settings={},
            meta={},
        )
        db.add(tenant)
        db.commit()
        db.refresh(tenant)
    return tenant


def default_tenant_id(db: Session) -> uuid.UUID:
    return ensure_default_tenant(db).id


def get_tenant(db: Session, tenant_id: uuid.UUID | None) -> Tenant | None:
    return db.get(Tenant, tenant_id) if tenant_id else None


def list_tenants(db: Session) -> list[Tenant]:
    return list(
        db.execute(select(Tenant).order_by(Tenant.created_at.asc())).scalars().all()
    )


def create_tenant(
    db: Session,
    *,
    name: str,
    slug: str | None = None,
    plan: str = "local",
    provider_settings: dict | None = None,
    meta: dict | None = None,
) -> Tenant:
    tenant = Tenant(
        name=name,
        slug=slugify(slug or name),
        plan=plan,
        status="active",
        provider_settings=provider_settings or {},
        meta=meta or {},
    )
    db.add(tenant)
    db.commit()
    db.refresh(tenant)
    return tenant


def tenant_id_for_project(db: Session, project_id: uuid.UUID | None) -> uuid.UUID | None:
    if not project_id:
        return None
    project = db.get(Project, project_id)
    return project.tenant_id if project else None


def provider_settings_for_project(db: Session, project_id: uuid.UUID | None) -> dict:
    """Projenin kiracısının sağlayıcı ayarını döndürür (yoksa boş dict)."""
    tenant = get_tenant(db, tenant_id_for_project(db, project_id))
    return (tenant.provider_settings if tenant else {}) or {}
