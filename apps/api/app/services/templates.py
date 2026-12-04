"""Şablon / tema yönetimi.

Erova poster düzenini temel alan, farklı renk paletleriyle birkaç seçilebilir
tema tanımlar. Aynı düzen farklı paletlerle renklenir.
"""

from __future__ import annotations

import copy
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models.template import Template

# Ortak düzen (Erova poster bölgeleri). Renkler @palet anahtarlarıdır.
_BASE_ELEMENTS: list[dict] = [
    {"type": "text", "key": "script_title", "x": 0.5, "y": 0.075, "size": 58, "color": "@text", "shadow": True, "font": "script"},
    {"type": "text", "key": "title", "x": 0.5, "y": 0.13, "size": 104, "bold": True, "color": "@text", "shadow": True, "max_lines": 2, "font": "display"},
    {"type": "block", "x": 0.41, "y": 0.225, "w": 0.18, "h": 0.006, "bg": "@primary"},
    {"type": "band", "key": "subtitle", "x": 0.5, "y": 0.275, "size": 44, "bold": True, "bg": "@primary", "color": "@text"},
    {"type": "chips", "key": "dates", "x": 0.5, "y": 0.35, "size": 32, "bg": "@primary", "color": "@text"},
    {"type": "band", "key": "emphasis", "x": 0.5, "y": 0.43, "size": 34, "bold": True, "bg": "@primary", "color": "@text"},
    {"type": "price", "x": 0.5, "y": 0.575, "size": 52, "bg": "@primary", "color": "@text", "duration_key": "duration_label", "price_key": "price_label"},
    {"type": "logo", "x": 0.5, "y": 0.845, "h": 90},
    {"type": "contact", "x": 0.5, "y": 0.925, "size": 34, "bg": "@primary_dark", "color": "@text", "phone_key": "phone", "whatsapp_key": "whatsapp"},
]

DEFAULT_THEMES: list[dict] = [
    {"name": "Erova Kırmızı", "palette": {"primary": "#D32F2F", "primary_dark": "#9E1B1B", "text": "#FFFFFF", "background": "#0F1218"}},
    {"name": "Akdeniz Mavi", "palette": {"primary": "#1565C0", "primary_dark": "#0D47A1", "text": "#FFFFFF", "background": "#0B1220"}},
    {"name": "Zümrüt Yeşil", "palette": {"primary": "#2E7D32", "primary_dark": "#1B5E20", "text": "#FFFFFF", "background": "#0C1410"}},
    {"name": "Gece Moru", "palette": {"primary": "#6A1B9A", "primary_dark": "#4A148C", "text": "#FFFFFF", "background": "#120A1A"}},
    {"name": "Sıcak Turuncu", "palette": {"primary": "#E65100", "primary_dark": "#BF360C", "text": "#FFFFFF", "background": "#1A0F08"}},
    {"name": "Altın Zarif", "palette": {"primary": "#C9A227", "primary_dark": "#8D6E00", "text": "#FFFFFF", "background": "#14110A"}},
]

MINIMAL_THEMES: list[dict] = [
    {"name": "Sade Kırmızı", "palette": {"primary": "#D32F2F", "primary_dark": "#9E1B1B", "text": "#FFFFFF", "background": "#0F1218"}},
    {"name": "Sade Lacivert", "palette": {"primary": "#1565C0", "primary_dark": "#0D47A1", "text": "#FFFFFF", "background": "#0B1220"}},
    {"name": "Sade Antrasit", "palette": {"primary": "#455A64", "primary_dark": "#263238", "text": "#FFFFFF", "background": "#101418"}},
]

SPLIT_THEMES: list[dict] = [
    {"name": "Bölünmüş Kırmızı", "palette": {"primary": "#D32F2F", "primary_dark": "#9E1B1B", "text": "#F4F1E8", "background": "#141821"}},
    {"name": "Bölünmüş Mavi", "palette": {"primary": "#2E7BE0", "primary_dark": "#0D47A1", "text": "#EAF1FB", "background": "#0E1726"}},
]

# Hedef çıktı formatları (kanvas boyutları).
FORMATS: list[dict] = [
    {"id": "portrait", "name": "Post 4:5", "width": 1080, "height": 1350},
    {"id": "square", "name": "Kare 1:1", "width": 1080, "height": 1080},
    {"id": "story", "name": "Story / Reels 9:16", "width": 1080, "height": 1920},
    {"id": "landscape", "name": "YouTube 16:9", "width": 1920, "height": 1080},
]


def get_format(format_id: str) -> dict | None:
    return next((item for item in FORMATS if item["id"] == format_id), None)


def adapt_layout(layout: dict, width: int, height: int) -> dict:
    """Bir düzeni hedef boyuta uyarlar.

    Dikey/kare: elementler oransal konumlarını korur (otomatik yerleşir).
    Yatay (16:9): içerik sol yarıya alınır, hero sağ yarıya, arka plan bloğu eklenir.
    """

    adapted = copy.deepcopy(layout)
    adapted["width"] = width
    adapted["height"] = height

    if width > height:  # yatay
        adapted["hero_area"] = [0.5, 0.0, 1.0, 1.0]
        elements: list[dict] = [
            {"type": "block", "x": 0.0, "y": 0.0, "w": 0.5, "h": 1.0, "bg": "@background"}
        ]
        for element in adapted.get("elements", []):
            item = copy.deepcopy(element)
            if item.get("type") in {"text", "band", "chips", "price", "logo", "contact", "block"}:
                item["x"] = 0.25
            if item.get("type") == "contact":
                item["half"] = True
            elements.append(item)
        adapted["elements"] = elements
    elif height >= width * 1.5:
        # Story/Reels (9:16): içeriği üst %14 / alt %35 dışındaki güvenli banda sıkıştır.
        # Başlığı tek satıra indir (dikey çakışmayı önle).
        top, bottom = 0.18, 0.63
        for item in adapted.get("elements", []):
            y = item.get("y")
            if y is None:
                continue
            kind = item.get("type")
            decorative = kind == "block" and float(item.get("h", 1)) < 0.05 and float(item.get("w", 1)) < 0.5
            if kind in {"text", "band", "chips", "price", "logo", "contact"} or decorative:
                item["y"] = top + float(y) * (bottom - top)
            if item.get("key") == "title":
                item["max_lines"] = 1

    return adapted


def build_layout(palette: dict) -> dict:
    return {
        "width": 1080,
        "height": 1350,
        "palette": palette,
        "hero_centering": [0.5, 0.42],
        "elements": _BASE_ELEMENTS,
    }


# Sade/minimal düzen: bantlar yok, metinler doğrudan fotoğraf üzerinde (gölgeli).
_MINIMAL_ELEMENTS: list[dict] = [
    {"type": "text", "key": "script_title", "x": 0.5, "y": 0.07, "size": 52, "color": "@text", "shadow": True, "font": "script"},
    {"type": "text", "key": "title", "x": 0.5, "y": 0.155, "size": 92, "bold": True, "color": "@text", "shadow": True, "max_lines": 2, "font": "display"},
    {"type": "text", "key": "subtitle", "x": 0.5, "y": 0.245, "size": 40, "color": "@text", "shadow": True},
    {"type": "chips", "key": "dates", "x": 0.5, "y": 0.335, "size": 32, "bg": "@primary", "color": "@text"},
    {"type": "text", "key": "duration_label", "x": 0.5, "y": 0.63, "size": 34, "color": "@text", "shadow": True},
    {"type": "text", "key": "price_label", "x": 0.5, "y": 0.70, "size": 76, "bold": True, "color": "@text", "shadow": True},
    {"type": "logo", "x": 0.5, "y": 0.86, "h": 84},
    {"type": "contact", "x": 0.5, "y": 0.945, "size": 34, "bg": "@primary_dark", "color": "@text", "phone_key": "phone", "whatsapp_key": "whatsapp"},
]


def build_minimal_layout(palette: dict) -> dict:
    return {
        "width": 1080,
        "height": 1350,
        "palette": palette,
        "hero_centering": [0.5, 0.45],
        "elements": _MINIMAL_ELEMENTS,
    }


# Bölünmüş düzen: üstte fotoğraf, altta renkli blok + metinler.
_SPLIT_ELEMENTS: list[dict] = [
    {"type": "block", "x": 0.0, "y": 0.56, "w": 1.0, "h": 0.44, "bg": "@background"},
    {"type": "text", "key": "title", "x": 0.5, "y": 0.635, "size": 84, "bold": True, "color": "@primary", "max_lines": 2, "font": "display"},
    {"type": "text", "key": "subtitle", "x": 0.5, "y": 0.69, "size": 34, "color": "@text"},
    {"type": "chips", "key": "dates", "x": 0.5, "y": 0.745, "size": 28, "bg": "@primary", "color": "@text"},
    {"type": "text", "key": "price_label", "x": 0.5, "y": 0.825, "size": 56, "bold": True, "color": "@text"},
    {"type": "logo", "x": 0.5, "y": 0.89, "h": 64},
    {"type": "contact", "x": 0.5, "y": 0.955, "size": 28, "bg": "@primary", "color": "@text"},
]


def build_split_layout(palette: dict) -> dict:
    return {
        "width": 1080,
        "height": 1350,
        "palette": palette,
        "hero_centering": [0.5, 0.4],
        "hero_area": [0.0, 0.0, 1.0, 0.58],
        "elements": _SPLIT_ELEMENTS,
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

    theme_defs = (
        [(theme, build_layout) for theme in DEFAULT_THEMES]
        + [(theme, build_minimal_layout) for theme in MINIMAL_THEMES]
        + [(theme, build_split_layout) for theme in SPLIT_THEMES]
    )

    created = 0
    for theme, builder in theme_defs:
        layout = builder(theme["palette"])
        existing = db.execute(
            select(Template).where(Template.name == theme["name"])
        ).scalars().first()
        if existing is not None:
            # Şablon düzeni koddan türetilir; mevcut kaydı güncel tut (sürüm yükseltmesi).
            existing.layout = layout
        else:
            db.add(
                Template(
                    name=theme["name"],
                    category="instagram_post",
                    format={"width": 1080, "height": 1350},
                    layout=layout,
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
