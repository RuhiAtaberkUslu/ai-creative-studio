"""Kurulum (onboarding) — düz dilde işletme kaydı.

Prompt/model/anahtar YOK. Kullanıcı işletme adı, site ve Instagram verir; sistem
varsayılan kiracıya marka + boş ses profili oluşturur. Yedek marka sesi (seed)
varsa uygular.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.brand import Brand
from app.schemas.brand import BrandCreate
from app.services import brand as brand_service
from app.services import seed as seed_service
from app.services import tenant as tenant_service


def create_business(
    db: Session, *, name: str, website: str | None = None, instagram: str | None = None
) -> Brand:
    slug = tenant_service.slugify(name)
    brand = db.execute(select(Brand).where(Brand.slug == slug)).scalars().first()
    if brand is None:
        brand = brand_service.create_brand(db, BrandCreate(name=name, slug=slug))

    meta = dict(brand.meta or {})
    changed = False
    if website and meta.get("website") != website:
        meta["website"] = website
        changed = True
    if instagram and meta.get("instagram") != instagram:
        meta["instagram"] = instagram
        changed = True
    if changed:
        brand.meta = meta
        db.commit()
        db.refresh(brand)

    # Erova benzeri marka için yedek ses (seed) uygula.
    if "erova" in slug or "erova" in name.lower():
        seed_service.ensure_brand_seed(db, brand)
    return brand
