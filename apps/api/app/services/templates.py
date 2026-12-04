"""Şablon / tema yönetimi.

Erova poster düzenini temel alan, farklı renk paletleriyle birkaç seçilebilir
tema tanımlar. Aynı düzen farklı paletlerle renklenir.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models.template import Template

# Ortak düzen (Erova poster bölgeleri). Renkler @palet anahtarlarıdır.
_BASE_ELEMENTS: list[dict] = [
    {"type": "text", "key": "script_title", "x": 0.5, "y": 0.055, "size": 54, "color": "@text", "shadow": True},
    {"type": "text", "key": "title", "x": 0.5, "y": 0.115, "size": 100, "bold": True, "color": "@text", "shadow": True},
    {"type": "band", "key": "subtitle", "x": 0.5, "y": 0.235, "size": 46, "bold": True, "bg": "@primary", "color": "@text"},
    {"type": "chips", "key": "dates", "x": 0.5, "y": 0.335, "size": 34, "bg": "@primary", "color": "@text"},
    {"type": "band", "key": "emphasis", "x": 0.5, "y": 0.435, "size": 36, "bold": True, "bg": "@primary", "color": "@text"},
    {"type": "price", "x": 0.5, "y": 0.575, "size": 52, "bg": "@primary", "color": "@text", "duration_key": "duration_label", "price_key": "price_label"},
    {"type": "logo", "x": 0.5, "y": 0.86, "h": 90},
    {"type": "contact", "x": 0.5, "y": 0.945, "size": 34, "bg": "@primary_dark", "color": "@text", "phone_key": "phone", "whatsapp_key": "whatsapp"},
]

DEFAULT_THEMES: list[dict] = [
    {"name": "Erova Kırmızı", "palette": {"primary": "#D32F2F", "primary_dark": "#9E1B1B", "text": "#FFFFFF", "background": "#0F1218"}},
    {"name": "Akdeniz Mavi", "palette": {"primary": "#1565C0", "primary_dark": "#0D47A1", "text": "#FFFFFF", "background": "#0B1220"}},
    {"name": "Zümrüt Yeşil", "palette": {"primary": "#2E7D32", "primary_dark": "#1B5E20", "text": "#FFFFFF", "background": "#0C1410"}},
    {"name": "Gece Moru", "palette": {"primary": "#6A1B9A", "primary_dark": "#4A148C", "text": "#FFFFFF", "background": "#120A1A"}},
    {"name": "Sıcak Turuncu", "palette": {"primary": "#E65100", "primary_dark": "#BF360C", "text": "#FFFFFF", "background": "#1A0F08"}},
    {"name": "Altın Zarif", "palette": {"primary": "#C9A227", "primary_dark": "#8D6E00", "text": "#FFFFFF", "background": "#14110A"}},
]


def build_layout(palette: dict) -> dict:
    return {
        "width": 1080,
        "height": 1350,
        "palette": palette,
        "hero_centering": [0.5, 0.42],
        "elements": _BASE_ELEMENTS,
    }


def sample_data() -> dict:
    return {
        "script_title": "Kış Masalı Gibi",
        "title": "DOĞU EKSPRESİ",
        "subtitle": "Kars – Erzurum Turu",
        "dates": ["09 OCAK", "23 OCAK", "06 ŞUBAT"],
        "emphasis": "bu sezon yalnızca 3 özel tarihte!",
        "duration_label": "2 GÜN 1 GECE",
        "price_label": "7.750₺",
        "phone": "0850 303 01 60",
        "whatsapp": "0532 490 16 16",
    }


def ensure_default_templates(db: Session) -> int:
    """Varsayılan temaları (yoksa) oluşturur. Oluşturulan sayıyı döndürür."""

    created = 0
    for theme in DEFAULT_THEMES:
        exists = db.execute(
            select(Template.id).where(Template.name == theme["name"])
        ).first()
        if exists:
            continue
        db.add(
            Template(
                name=theme["name"],
                category="instagram_post",
                format={"width": 1080, "height": 1350},
                layout=build_layout(theme["palette"]),
            )
        )
        created += 1
    db.commit()
    return created


def list_templates(db: Session, *, category: str | None = None) -> list[Template]:
    stmt = select(Template).order_by(Template.created_at.asc())
    if category:
        stmt = stmt.where(Template.category == category)
    return list(db.execute(stmt).scalars().all())


def get_template_or_404(db: Session, template_id: uuid.UUID) -> Template:
    template = db.get(Template, template_id)
    if template is None:
        raise NotFoundError("Şablon bulunamadı.")
    return template
