"""Şablon / tema API endpoint'leri."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.media import MediaFile
from app.schemas.design import DesignPreviewRequest, TemplateListItem
from app.services import brand as brand_service
from app.services import design as design_service
from app.services import project as project_service
from app.services import templates as template_service
from app.services.template_render import placeholder_hero, render_post
from app.storage import get_storage
from app.storage.base import StorageBackend

router = APIRouter(prefix="/templates", tags=["templates"])


@router.get("", response_model=list[TemplateListItem])
def list_templates(db: Session = Depends(get_db)) -> list[TemplateListItem]:
    items = template_service.list_templates(db)
    return [
        TemplateListItem(
            id=item.id,
            name=item.name,
            category=item.category,
            format=item.format,
            palette=(item.layout or {}).get("palette", {}),
        )
        for item in items
    ]


@router.post("/seed")
def seed_templates(db: Session = Depends(get_db)) -> dict:
    created = template_service.ensure_default_templates(db)
    return {"created": created}


@router.get("/formats")
def list_formats() -> list[dict]:
    return template_service.FORMATS


@router.get("/{template_id}/preview.png")
def template_preview(template_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    template = template_service.get_template_or_404(db, template_id)
    layout = template.layout or {}
    width = int(layout.get("width", 1080))
    height = int(layout.get("height", 1350))
    png = render_post(
        layout,
        template_service.sample_data(),
        hero_bytes=placeholder_hero(width, height),
    )
    return Response(content=png, media_type="image/png")


@router.post("/{template_id}/preview")
def template_render_preview(
    template_id: uuid.UUID,
    data: DesignPreviewRequest,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> Response:
    """Kaydetmeden, verilen verilerle önizleme üretir (canlı önizleme için)."""

    template = template_service.get_template_or_404(db, template_id)
    layout = design_service.with_palette(template.layout or {}, data.palette)
    if data.format_id:
        fmt = template_service.get_format(data.format_id)
        if fmt is not None:
            layout = template_service.adapt_layout(layout, fmt["width"], fmt["height"])
    width = int(layout.get("width", 1080))
    height = int(layout.get("height", 1350))

    project = None
    tour = None
    if data.project_id:
        project = project_service.get_project_or_404(db, data.project_id)
    if project is not None and data.tour_id:
        tour = project_service.get_tour_or_404(db, project, data.tour_id)

    design_data = design_service.build_design_data(tour, data.overrides)

    hero = None
    if data.hero_media_id:
        media = db.get(MediaFile, data.hero_media_id)
        if media is not None:
            hero = storage.read(media.storage_key)
    if hero is None:
        hero = placeholder_hero(width, height)

    logo = None
    if project is not None and project.brand_id:
        logo_media_id = brand_service.primary_logo_media_id(db, project.brand_id)
        if logo_media_id:
            logo_media = db.get(MediaFile, logo_media_id)
            if logo_media is not None:
                logo = storage.read(logo_media.storage_key)

    png = render_post(layout, design_data, hero_bytes=hero, logo_bytes=logo)
    return Response(content=png, media_type="image/png")
