"""Tasarım render servisi.

Tur verisi + şablon (tema) + hero görsel alır; Erova stilinde bir PNG üretir ve
``designs`` + ``media_files`` (origin=``composed``) olarak kaydeder.

Tur gerçekleri (fiyat, tarih, dahil/hariç) yalnızca kaydedilen tur verisinden
gelir; burada dönüştürülür, uydurulmaz.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.models.design import Design
from app.models.media import MediaFile
from app.models.project import Project, Tour
from app.models.template import Template
from app.services.media import save_upload
from app.services.templates import adapt_layout, get_format
from app.services.template_render import (
    build_ora,
    placeholder_hero,
    render_layers,
    render_layered_svg,
    render_post,
)
from app.storage.base import StorageBackend

_MONTHS = {
    1: "OCAK",
    2: "ŞUBAT",
    3: "MART",
    4: "NİSAN",
    5: "MAYIS",
    6: "HAZİRAN",
    7: "TEMMUZ",
    8: "AĞUSTOS",
    9: "EYLÜL",
    10: "EKİM",
    11: "KASIM",
    12: "ARALIK",
}


def _format_price(price) -> str:
    try:
        value = float(price)
    except (TypeError, ValueError):
        return str(price)
    return f"{value:,.0f}".replace(",", ".")


def _format_date(value: str) -> str:
    try:
        year, month, day = str(value).split("-")
        return f"{int(day):02d} {_MONTHS.get(int(month), '')}"
    except (ValueError, AttributeError):
        return str(value)


def build_design_data(tour: Tour | None, overrides: dict | None = None) -> dict:
    data: dict = {}
    if tour is not None:
        data["title"] = (tour.name or "").upper()
        data["subtitle"] = tour.destination or ""
        if tour.duration_days:
            days = int(tour.duration_days)
            nights = days - 1
            label = f"{days} GÜN {nights} GECE" if nights > 0 else f"{days} GÜN"
            data["duration_label"] = label.upper()
        if tour.price is not None:
            data["price_label"] = f"{_format_price(tour.price)}₺"

        booking = tour.booking_info or {}
        data["phone"] = booking.get("phone") or get_settings().default_phone
        data["whatsapp"] = booking.get("whatsapp", "")
        dates = booking.get("departure_dates") or []
        data["dates"] = [_format_date(d) for d in dates]

    if overrides:
        data.update({k: v for k, v in overrides.items() if v not in (None, "")})
    return data


def with_palette(layout: dict, palette: dict | None) -> dict:
    """Şablon düzenine özel palet uygular (kopya döndürür)."""

    if not palette:
        return layout
    merged = dict(layout)
    merged["palette"] = {**(layout.get("palette") or {}), **palette}
    return merged


def render_design(
    db: Session,
    storage: StorageBackend,
    *,
    template: Template,
    project: Project,
    tour: Tour | None,
    campaign_id: uuid.UUID | None = None,
    hero_bytes: bytes | None = None,
    logo_bytes: bytes | None = None,
    overrides: dict | None = None,
    palette: dict | None = None,
    format_id: str | None = None,
) -> tuple[Design, MediaFile]:
    layout = with_palette(template.layout or {}, palette)
    if format_id:
        fmt = get_format(format_id)
        if fmt is not None:
            layout = adapt_layout(layout, fmt["width"], fmt["height"])
    width = int(layout.get("width", 1080))
    height = int(layout.get("height", 1350))

    data = build_design_data(tour, overrides)
    hero = hero_bytes or placeholder_hero(width, height)

    png = render_post(layout, data, hero_bytes=hero, logo_bytes=logo_bytes)
    svg = render_layered_svg(layout, data, hero_bytes=hero, logo_bytes=logo_bytes)
    layer_images, layer_w, layer_h = render_layers(
        layout, data, hero_bytes=hero, logo_bytes=logo_bytes
    )
    ora = build_ora(layer_images, layer_w, layer_h)

    media, _ = save_upload(
        db,
        storage,
        data=png,
        filename=f"design_{template.name}.png",
        content_type="image/png",
        origin="composed",
        project_id=project.id,
        source_provider="template",
    )
    svg_media, _ = save_upload(
        db,
        storage,
        data=svg,
        filename=f"design_{template.name}.svg",
        content_type="image/svg+xml",
        origin="composed",
        project_id=project.id,
        source_provider="template",
    )
    ora_media, _ = save_upload(
        db,
        storage,
        data=ora,
        filename=f"design_{template.name}.ora",
        content_type="image/openraster",
        origin="composed",
        project_id=project.id,
        source_provider="template",
    )

    design = Design(
        project_id=project.id,
        campaign_id=campaign_id,
        template_id=template.id,
        media_file_id=media.id,
        kind="post",
        format={"width": width, "height": height},
        layers={
            "data": data,
            "template": template.name,
            "palette": layout.get("palette", {}),
            "hero_source": "image" if hero_bytes else "placeholder",
            "png_media_id": str(media.id),
            "svg_media_id": str(svg_media.id),
            "ora_media_id": str(ora_media.id),
            "layer_names": [name for name, _ in layer_images],
        },
        status="draft",
    )
    db.add(design)
    db.commit()
    db.refresh(design)
    return design, media


def list_designs(
    db: Session,
    *,
    project_id: uuid.UUID | None = None,
    status: str | None = None,
    limit: int = 100,
) -> list[Design]:
    stmt = select(Design).order_by(Design.created_at.desc()).limit(limit)
    if project_id:
        stmt = stmt.where(Design.project_id == project_id)
    if status:
        stmt = stmt.where(Design.status == status)
    return list(db.execute(stmt).scalars().all())


def get_design_or_404(db: Session, design_id: uuid.UUID) -> Design:
    design = db.get(Design, design_id)
    if design is None:
        raise NotFoundError("Tasarım bulunamadı.")
    return design


def delete_design(db: Session, design: Design) -> None:
    db.delete(design)
    db.commit()
