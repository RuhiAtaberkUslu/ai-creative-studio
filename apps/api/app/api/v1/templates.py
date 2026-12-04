"""Şablon / tema API endpoint'leri."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.design import TemplateListItem
from app.services import templates as template_service
from app.services.template_render import placeholder_hero, render_post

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
