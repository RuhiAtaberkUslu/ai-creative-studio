"""Agent araç kayıt defteri.

Orkestratörün PLANI icra ederken çağırdığı, mevcut servisleri saran araçlar.
Her araç GERÇEK servisi çağırır; uydurma yapmaz. Uç kullanıcı bu alanı görmez.
"""

from __future__ import annotations

import types

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models.brand import Brand
from app.models.media import MediaFile
from app.models.project import Project, Tour
from app.models.template import Template
from app.services import brand as brand_service
from app.services import caption as caption_service
from app.storage.base import StorageBackend

# aspect → format_id (templates.FORMATS)
FORMAT_ID = {"4:5": "portrait", "1:1": "square", "9:16": "story", "16:9": "landscape"}

# İcra edilebilen içerik tipleri
DESIGN_KINDS = {"poster", "story", "ad", "reel"}
CAPTION_KINDS = {"caption"}
REEL_KINDS = {"reel"}  # 9:16 kapak üretir (hareketli video ayrı adım)


TOOL_SPECS: list[dict] = [
    {"name": "render_design", "desc": "Şablondan yazılı tasarım üretir", "cost": "free"},
    {"name": "build_caption", "desc": "Tur için deterministik caption üretir", "cost": "free"},
    {"name": "submit_for_approval", "desc": "İçeriği onaya gönderir (yayın yok)", "cost": "free"},
]


def format_id_for(aspect: str | None, kind: str | None = None) -> str:
    if kind in REEL_KINDS:
        return "story"  # 9:16
    return FORMAT_ID.get(aspect or "4:5", "portrait")


def default_template(db: Session) -> Template:
    template = db.execute(
        select(Template).order_by(Template.created_at.asc())
    ).scalars().first()
    if template is None:
        raise NotFoundError("Şablon yok; önce /templates/seed çalıştırın.")
    return template


def select_template(db: Session, project: Project) -> Template:
    """Akıllı şablon seçimi: markaya özel → marka adı eşleşmesi → ilk şablon.

    Rastgele değil; gerçek eşleşmeye dayanır (ör. 'Erova' → 'Erova Kırmızı')."""
    if project.brand_id:
        specific = db.execute(
            select(Template).where(Template.brand_id == project.brand_id)
            .order_by(Template.created_at.asc())
        ).scalars().first()
        if specific is not None:
            return specific
        brand = db.get(Brand, project.brand_id)
        tokens = {w.lower() for w in (brand.name or "").split() if len(w) >= 3} if brand else set()
        if tokens:
            for template in db.execute(select(Template)).scalars().all():
                if tokens & {w.lower() for w in template.name.split()}:
                    return template
    return default_template(db)


def project_hero(db: Session, storage: StorageBackend, project_id) -> bytes | None:
    """Projenin en güncel görselini hero olarak kullanır (AI veya yüklenen gerçek foto)."""
    media = db.execute(
        select(MediaFile)
        .where(
            MediaFile.project_id == project_id,
            MediaFile.category == "image",
            MediaFile.origin.in_(("ai_generated", "uploaded", "original")),
        )
        .order_by(MediaFile.created_at.desc()).limit(1)
    ).scalars().first()
    return storage.read(media.storage_key) if media else None


def brand_logo(db: Session, storage: StorageBackend, project: Project) -> bytes | None:
    if not project.brand_id:
        return None
    logo_id = brand_service.primary_logo_media_id(db, project.brand_id)
    if not logo_id:
        return None
    media = db.get(MediaFile, logo_id)
    return storage.read(media.storage_key) if media else None


def caption_for_tour(tour: Tour | None) -> str:
    campaign = types.SimpleNamespace(name=(tour.name if tour else "Kampanya"))
    return caption_service.build_caption(tour, campaign)
