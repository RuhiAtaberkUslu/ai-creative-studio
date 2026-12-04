"""Şablon render motoru (Pillow).

Bir tur verisi + şablon düzeni (tema paleti) + hero görsel + logo alır; Erova
poster stiline uygun bir PNG üretir. Renkler ``@primary`` gibi palet
anahtarlarıyla verilir; böylece aynı düzen farklı temalarla renklenir.

Kural: metin her zaman AYRI katman olarak basılır; hero fotoğrafın içine metin
gömülmez.
"""

from __future__ import annotations

import base64
import html
import io
import os
import zipfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

WHITE = "#FFFFFF"

# Metin genişliği ölçümü için (SVG ihracında sığdırma).
_MEASURE = ImageDraw.Draw(Image.new("L", (4, 4)))


def _hex(color: str) -> tuple[int, int, int]:
    value = color.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def _resolve(color: str | None, palette: dict) -> str:
    if not color:
        return "#FFFFFF"
    if color.startswith("@"):
        return palette.get(color[1:], "#FFFFFF")
    return color


_FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_ROLE_FILES = {
    "body": _FONT_DIR / "Inter.ttf",
    "display": _FONT_DIR / "Oswald.ttf",
    "script": _FONT_DIR / "DancingScript.ttf",
}
_ROLE_FAMILY = {"body": "Inter", "display": "Oswald", "script": "Dancing Script"}
_FALLBACK = {
    False: [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ],
    True: [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ],
}


def _apply_weight(font: ImageFont.FreeTypeFont, bold: bool) -> ImageFont.FreeTypeFont:
    try:
        font.set_variation_by_name("Bold" if bold else "Regular")
        return font
    except Exception:  # noqa: BLE001
        pass
    try:
        weight = 700 if bold else 400
        values = [
            weight
            if str(axis.get("name", "")).lower() in ("weight", "wght")
            else axis.get("default")
            for axis in font.get_variation_axes()
        ]
        font.set_variation_by_axes(values)
    except Exception:  # noqa: BLE001
        pass
    return font


def _font(size: int, bold: bool = False, role: str = "body") -> ImageFont.FreeTypeFont:
    path = _ROLE_FILES.get(role)
    if path is not None and path.exists():
        try:
            return _apply_weight(ImageFont.truetype(str(path), size), bold)
        except Exception:  # noqa: BLE001
            pass
    for fallback in _FALLBACK[bold]:
        if os.path.exists(fallback):
            return ImageFont.truetype(fallback, size)
    return ImageFont.load_default(size)


def _bbox(draw: ImageDraw.ImageDraw, text: str, font) -> tuple[int, int, int, int]:
    return draw.textbbox((0, 0), text, font=font)


def _draw_centered(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    text: str,
    font,
    fill: tuple[int, int, int],
    shadow: bool = False,
) -> None:
    box = _bbox(draw, text, font)
    x = cx - (box[2] - box[0]) // 2 - box[0]
    y = cy - (box[3] - box[1]) // 2 - box[1]
    if shadow:
        draw.text((x + 3, y + 3), text, font=font, fill=(0, 0, 0))
    draw.text((x, y), text, font=font, fill=fill)


def _wrap_lines(draw: ImageDraw.ImageDraw, text: str, font, max_width: float) -> list[str]:
    words = str(text).split()
    if not words:
        return [""]
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if not current or _bbox(draw, trial, font)[2] <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _fit_text(
    draw: ImageDraw.ImageDraw, text: str, base_size: int, bold: bool, max_width: float,
    max_lines: int = 3, min_size: int = 16, role: str = "body",
) -> tuple[list[str], int]:
    """Metni max_width'e sığdıracak punto ve satırları bulur (gerekirse küçültür)."""
    text = str(text)
    for size in range(int(base_size), min_size - 1, -2):
        font = _font(size, bold, role)
        lines = _wrap_lines(draw, text, font, max_width)
        if len(lines) <= max_lines and all(
            _bbox(draw, line, font)[2] <= max_width for line in lines
        ):
            return lines, size
    font = _font(min_size, bold, role)
    return _wrap_lines(draw, text, font, max_width), min_size


def _fit_size(
    draw: ImageDraw.ImageDraw, text: str, base_size: int, bold: bool, max_width: float,
    min_size: int = 16, role: str = "body",
) -> int:
    for size in range(int(base_size), min_size - 1, -2):
        if _bbox(draw, str(text), _font(size, bold, role))[2] <= max_width:
            return size
    return min_size


def _draw_lines(
    draw: ImageDraw.ImageDraw, cx: int, cy: int, lines: list[str], font,
    color: tuple[int, int, int], shadow: bool, line_ratio: float = 1.12,
) -> None:
    line_h = int(font.size * line_ratio)
    total = line_h * len(lines)
    start = cy - total // 2 + line_h // 2
    for index, line in enumerate(lines):
        _draw_centered(draw, cx, start + index * line_h, line, font, color, shadow)


def _gradient_overlay(canvas: Image.Image, rect: tuple[int, int, int, int]) -> Image.Image:
    width, height = canvas.size
    gradient = Image.linear_gradient("L").resize((width, height))
    combined = ImageChops.lighter(
        gradient.point(lambda v: max(0, 175 - v)),
        gradient.point(lambda v: max(0, v - 105)),
    )
    mask = Image.new("L", (width, height), 0)
    mask.paste(combined.crop(rect), rect[:2])
    dark = Image.new("RGB", (width, height), (8, 10, 16))
    base = canvas.copy()
    # Hafif genel karartma (metin okunabilirliği) + güçlü üst/alt degrade.
    mild = Image.new("L", (width, height), 0)
    mild.paste(Image.new("L", (rect[2] - rect[0], rect[3] - rect[1]), 45), rect[:2])
    base = Image.composite(dark, base, mild)
    return Image.composite(dark, base, mask)


def _paste_cover(
    canvas: Image.Image, data: bytes, rect: tuple[int, int, int, int], centering=(0.5, 0.42)
) -> None:
    x0, y0, x1, y1 = rect
    width, height = x1 - x0, y1 - y0
    if width <= 0 or height <= 0:
        return
    image = Image.open(io.BytesIO(data)).convert("RGB")
    fitted = ImageOps.fit(image, (width, height), method=Image.LANCZOS, centering=centering)
    canvas.paste(fitted, (x0, y0))


def placeholder_hero(width: int, height: int) -> bytes:
    """AI hero yoksa kullanılacak gökyüzü gradyanı."""
    top = _hex("#1B3A6B")
    bottom = _hex("#E8A87C")
    base = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(base)
    for y in range(height):
        t = y / max(1, height - 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        draw.line([(0, y), (width, y)], fill=color)
    buffer = io.BytesIO()
    base.save(buffer, format="PNG")
    return buffer.getvalue()


def render_post(
    layout: dict,
    data: dict,
    *,
    hero_bytes: bytes | None = None,
    logo_bytes: bytes | None = None,
    elements: list | None = None,
    transparent: bool = False,
) -> bytes:
    width = int(layout.get("width", 1080))
    height = int(layout.get("height", 1350))
    scale = min(width / 1080, height / 1350)
    palette = layout.get("palette", {})

    if transparent:
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    else:
        canvas = Image.new("RGB", (width, height), _hex(_resolve("@background", palette)))

    hero_area = layout.get("hero_area", [0.0, 0.0, 1.0, 1.0])
    hero_rect = (
        int(hero_area[0] * width),
        int(hero_area[1] * height),
        int(hero_area[2] * width),
        int(hero_area[3] * height),
    )
    if hero_bytes:
        centering = tuple(layout.get("hero_centering", [0.5, 0.42]))
        _paste_cover(canvas, hero_bytes, hero_rect, centering=centering)
        canvas = _gradient_overlay(canvas, hero_rect)

    draw = ImageDraw.Draw(canvas)

    for element in elements if elements is not None else layout.get("elements", []):
        kind = element.get("type")
        size = int(element.get("size", 40) * scale)
        color = _hex(_resolve(element.get("color", "@text"), palette))
        bg = _hex(_resolve(element.get("bg", "@primary"), palette))
        bold = bool(element.get("bold", False))
        role = element.get("font", "body")
        cx = int(element.get("x", 0.5) * width)
        cy = int(element.get("y", 0.5) * height)

        if kind == "block":
            bx = int(element.get("x", 0.0) * width)
            by = int(element.get("y", 0.0) * height)
            bw = int(element.get("w", 1.0) * width)
            bh = int(element.get("h", 1.0) * height)
            draw.rectangle([bx, by, bx + bw, by + bh], fill=bg)
        elif kind == "text":
            text = str(data.get(element["key"], "") or "")
            if text:
                max_w = width * float(element.get("max_width", 0.9))
                lines, fsize = _fit_text(
                    draw, text, size, bold, max_w, max_lines=int(element.get("max_lines", 3)), role=role
                )
                _draw_lines(
                    draw, cx, cy, lines, _font(fsize, bold, role), color, element.get("shadow", False)
                )

        elif kind == "band":
            text = str(data.get(element["key"], "") or "")
            if text:
                pad_x = int(element.get("pad_x", 40) * scale)
                pad_y = int(element.get("pad_y", 16) * scale)
                max_w = width * float(element.get("max_width", 0.94))
                size2 = _fit_size(draw, text, size, bold, max_w - pad_x * 2, role=role)
                font = _font(size2, bold, role)
                box = _bbox(draw, text, font)
                bw = box[2] - box[0] + pad_x * 2
                bh = box[3] - box[1] + pad_y * 2
                radius = int(element.get("radius", 18) * scale)
                draw.rounded_rectangle(
                    [cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2],
                    radius=radius,
                    fill=bg,
                )
                _draw_centered(draw, cx, cy, text, font, color)

        elif kind == "chips":
            items = data.get(element["key"]) or []
            font = _font(size, bold, role)
            pad_x = int(element.get("pad_x", 22) * scale)
            pad_y = int(element.get("pad_y", 14) * scale)
            gap = int(element.get("gap", 16) * scale)
            radius = int(element.get("radius", 12) * scale)
            widths = [_bbox(draw, str(i), font)[2] + pad_x * 2 for i in items]
            chip_h = _bbox(draw, "X", font)[3] + pad_y * 2
            total = sum(widths) + gap * max(0, len(items) - 1)
            start_x = cx - total // 2
            for item, w in zip(items, widths):
                draw.rounded_rectangle(
                    [start_x, cy - chip_h // 2, start_x + w, cy + chip_h // 2],
                    radius=radius,
                    fill=bg,
                )
                _draw_centered(draw, start_x + w // 2, cy, str(item), font, color)
                start_x += w + gap

        elif kind == "price":
            duration = str(data.get(element.get("duration_key", "duration_label"), "") or "")
            price = str(data.get(element.get("price_key", "price_label"), "") or "")
            pad_x = int(element.get("pad_x", 40) * scale)
            pad_y = int(element.get("pad_y", 20) * scale)
            gap = int(30 * scale)
            max_w = width * float(element.get("max_width", 0.94))
            font = _font(size, True, role)
            price_font = _font(int(size * 1.15), True, role)
            while size > 16:
                if _bbox(draw, duration, font)[2] + _bbox(draw, price, price_font)[2] + pad_x * 2 + gap <= max_w:
                    break
                size -= 2
                font = _font(size, True, role)
                price_font = _font(int(size * 1.15), True, role)
            dw = _bbox(draw, duration, font)[2]
            pw = _bbox(draw, price, price_font)[2]
            bw = dw + pw + pad_x * 2 + gap
            bh = (
                max(_bbox(draw, price, price_font)[3], _bbox(draw, duration, font)[3])
                + pad_y * 2
            )
            radius = int(element.get("radius", 18) * scale)
            left = cx - bw // 2
            draw.rounded_rectangle(
                [left, cy - bh // 2, left + bw, cy + bh // 2], radius=radius, fill=bg
            )
            _draw_centered(draw, left + pad_x + dw // 2, cy, duration, font, color)
            _draw_centered(draw, left + pad_x + dw + gap + pw // 2, cy, price, price_font, color)

        elif kind == "logo" and logo_bytes:
            logo = Image.open(io.BytesIO(logo_bytes)).convert("RGBA")
            target_h = int(element.get("h", 90) * scale)
            ratio = target_h / logo.height
            logo = logo.resize((int(logo.width * ratio), target_h))
            canvas.paste(logo, (cx - logo.width // 2, cy - logo.height // 2), logo)

        elif kind == "contact":
            phone = str(data.get(element.get("phone_key", "phone"), "") or "")
            whatsapp = str(data.get(element.get("whatsapp_key", "whatsapp"), "") or "")
            pad = int(40 * scale)
            bh = int(element.get("height", 96) * scale)
            right = (width // 2 - pad) if element.get("half") else (width - pad)
            text = f"Tel: {phone}     WhatsApp: {whatsapp}".strip()
            size2 = _fit_size(draw, text, size, True, (right - pad) - int(40 * scale), role=role)
            font = _font(size2, True, role)
            draw.rounded_rectangle(
                [pad, cy - bh // 2, right, cy + bh // 2],
                radius=int(24 * scale),
                fill=bg,
            )
            _draw_centered(draw, (pad + right) // 2, cy, text, font, color)

    buffer = io.BytesIO()
    canvas.save(buffer, format="PNG")
    return buffer.getvalue()


# --- Katmanlı SVG (düzenlenebilir belge) ---

_ROLE_DATA_CACHE: dict[str, str] = {}


def _role_data_uri(role: str) -> str | None:
    if role in _ROLE_DATA_CACHE:
        return _ROLE_DATA_CACHE[role]
    path = _ROLE_FILES.get(role)
    if path is not None and path.exists():
        with open(path, "rb") as handle:
            uri = "data:font/ttf;base64," + base64.b64encode(handle.read()).decode()
        _ROLE_DATA_CACHE[role] = uri
        return uri
    return None


def _font_face_css() -> str:
    faces = []
    for role, family in _ROLE_FAMILY.items():
        uri = _role_data_uri(role)
        if uri:
            faces.append(
                f"@font-face{{font-family:'{family}';font-weight:100 900;font-style:normal;"
                f"src:url({uri}) format('truetype');}}"
            )
    return "".join(faces)


def _esc(value: object) -> str:
    return html.escape(str(value))


def _data_uri(data: bytes, mime: str) -> str:
    return f"data:{mime};base64," + base64.b64encode(data).decode()


def _tw(text: str, size: int) -> float:
    return len(str(text)) * size * 0.56


def _svg_text(
    name: str, text: str, cx: float, cy: float, size: int, bold: bool, color: str,
    family: str = "Inter",
) -> str:
    weight = "bold" if bold else "normal"
    return (
        f'<g id="{name}" data-name="{_esc(name)}">'
        f'<text x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" dominant-baseline="central" '
        f'font-family="{family}, DejaVu Sans, Arial, sans-serif" font-size="{size}" '
        f'font-weight="{weight}" fill="{color}">{_esc(text)}</text></g>'
    )


def _svg_boxed(
    name: str, text: str, cx: float, cy: float, size: int, bold: bool, color: str, bg: str,
    pad_x: float, pad_y: float, radius: float, family: str = "Inter",
) -> str:
    w = _tw(text, size) + pad_x * 2
    h = size * 1.35 + pad_y * 2
    weight = "bold" if bold else "normal"
    return (
        f'<g id="{name}" data-name="{_esc(name)}">'
        f'<rect x="{cx - w / 2:.1f}" y="{cy - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" '
        f'rx="{radius:.1f}" fill="{bg}"/>'
        f'<text x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" dominant-baseline="central" '
        f'font-family="{family}, DejaVu Sans, Arial, sans-serif" font-size="{size}" '
        f'font-weight="{weight}" fill="{color}">{_esc(text)}</text></g>'
    )


def render_layered_svg(
    layout: dict,
    data: dict,
    *,
    hero_bytes: bytes | None = None,
    logo_bytes: bytes | None = None,
) -> bytes:
    """Düzeni, her elementi ayrı isimli katman olan katmanlı SVG'ye çevirir.

    VectorCraft ve PhotoCraft aynı SVG'yi katmanlı açabildiği için bu, düzenlenebilir
    ara belgedir. PNG ise yayın/önizleme içindir.
    """

    width = int(layout.get("width", 1080))
    height = int(layout.get("height", 1350))
    scale = min(width / 1080, height / 1350)
    palette = layout.get("palette", {})

    def res(color: str | None) -> str:
        return _resolve(color, palette)

    layers: list[str] = []

    hero_area = layout.get("hero_area", [0.0, 0.0, 1.0, 1.0])
    hx0, hy0 = hero_area[0] * width, hero_area[1] * height
    hx1, hy1 = hero_area[2] * width, hero_area[3] * height
    hw, hh = hx1 - hx0, hy1 - hy0

    if hero_bytes:
        layers.append(
            f'<g id="layer-hero" data-name="Arka Plan (Hero)">'
            f'<image x="{hx0:.1f}" y="{hy0:.1f}" width="{hw:.1f}" height="{hh:.1f}" '
            f'preserveAspectRatio="xMidYMid slice" href="{_data_uri(hero_bytes, "image/png")}"/></g>'
        )
        layers.append(
            f'<g id="layer-overlay" data-name="Okunabilirlik Degradesi">'
            f'<defs><linearGradient id="ovl" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="#0a0c12" stop-opacity="0.5"/>'
            f'<stop offset="0.4" stop-color="#0a0c12" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="#0a0c12" stop-opacity="0.5"/>'
            f'</linearGradient></defs>'
            f'<rect x="{hx0:.1f}" y="{hy0:.1f}" width="{hw:.1f}" height="{hh:.1f}" fill="url(#ovl)"/></g>'
        )

    for index, element in enumerate(layout.get("elements", [])):
        kind = element.get("type")
        size = int(element.get("size", 40) * scale)
        bold = bool(element.get("bold", False))
        role = element.get("font", "body")
        family = _ROLE_FAMILY.get(role, "Inter")
        color = res(element.get("color", "@text"))
        bg = res(element.get("bg", "@primary"))
        cx = float(element.get("x", 0.5)) * width
        cy = float(element.get("y", 0.5)) * height
        name = f"layer-{index}-{kind}"

        if kind == "block":
            x = float(element.get("x", 0.0)) * width
            y = float(element.get("y", 0.0)) * height
            w = float(element.get("w", 1.0)) * width
            h = float(element.get("h", 1.0)) * height
            layers.append(
                f'<g id="{name}" data-name="Blok {index}">'
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{bg}"/></g>'
            )
        elif kind == "text":
            text = str(data.get(element.get("key"), "") or "")
            if text:
                max_w = width * float(element.get("max_width", 0.9))
                lines, fsize = _fit_text(
                    _MEASURE, text, size, bold, max_w, max_lines=int(element.get("max_lines", 3)), role=role
                )
                line_h = int(fsize * 1.12)
                start = cy - (line_h * len(lines)) / 2 + line_h / 2
                for li, line in enumerate(lines):
                    layers.append(
                        _svg_text(f"Metin: {line[:24]}", line, cx, start + li * line_h, fsize, bold, color, family)
                    )
        elif kind == "band":
            text = str(data.get(element.get("key"), "") or "")
            if text:
                layers.append(
                    _svg_boxed(
                        f"Bant: {text[:24]}", text, cx, cy, size, bold, color, bg,
                        float(element.get("pad_x", 40)) * scale,
                        float(element.get("pad_y", 16)) * scale,
                        float(element.get("radius", 18)) * scale,
                        family,
                    )
                )
        elif kind == "chips":
            items = data.get(element.get("key")) or []
            for position, item in enumerate(items):
                offset = (position - (len(items) - 1) / 2) * (_tw(item, size) + 60 * scale)
                layers.append(
                    _svg_boxed(
                        f"Tarih {position + 1}", str(item), cx + offset, cy, size, bold, color, bg,
                        20 * scale, 12 * scale, 12 * scale, family,
                    )
                )
        elif kind == "price":
            duration = str(data.get(element.get("duration_key", "duration_label"), "") or "")
            price = str(data.get(element.get("price_key", "price_label"), "") or "")
            combined = f"{duration}   {price}".strip()
            if combined:
                layers.append(
                    _svg_boxed(
                        f"Fiyat: {price}", combined, cx, cy, int(size * 1.05), True, color, bg,
                        40 * scale, 20 * scale, 18 * scale, family,
                    )
                )
        elif kind == "logo" and logo_bytes:
            try:
                img = Image.open(io.BytesIO(logo_bytes))
                aspect = img.width / img.height
            except Exception:  # noqa: BLE001
                aspect = 3.0
            logo_h = float(element.get("h", 90)) * scale
            logo_w = logo_h * aspect
            layers.append(
                f'<g id="layer-{index}-logo" data-name="Logo">'
                f'<image x="{cx - logo_w / 2:.1f}" y="{cy - logo_h / 2:.1f}" '
                f'width="{logo_w:.1f}" height="{logo_h:.1f}" '
                f'href="{_data_uri(logo_bytes, "image/png")}"/></g>'
            )
        elif kind == "contact":
            phone = str(data.get(element.get("phone_key", "phone"), "") or "")
            whatsapp = str(data.get(element.get("whatsapp_key", "whatsapp"), "") or "")
            text = f"Tel: {phone}     WhatsApp: {whatsapp}".strip()
            pad = 40 * scale
            bh = float(element.get("height", 96)) * scale
            bar_right = (width / 2 - pad) if element.get("half") else (width - pad)
            bar_width = bar_right - pad
            layers.append(
                f'<g id="layer-{index}-contact" data-name="Iletisim">'
                f'<rect x="{pad:.1f}" y="{cy - bh / 2:.1f}" width="{bar_width:.1f}" '
                f'height="{bh:.1f}" rx="{24 * scale:.1f}" fill="{bg}"/>'
                f'<text x="{(pad + bar_right) / 2:.1f}" y="{cy:.1f}" text-anchor="middle" '
                f'dominant-baseline="central" '
                f'font-family="{family}, DejaVu Sans, Arial, sans-serif" font-size="{size}" '
                f'font-weight="bold" fill="{color}">{_esc(text)}</text></g>'
            )

    body = "\n".join(layers)
    svg = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{width}" height="{height}" viewBox="0 0 {width} {height}">\n'
        f"<defs><style>{_font_face_css()}</style></defs>\n"
        f'<g id="layer-background" data-name="Zemin"><rect width="{width}" height="{height}" '
        f'fill="{res("@background")}"/></g>\n'
        f"{body}\n</svg>"
    )
    return svg.encode("utf-8")


# --- Katmanlı raster (OpenRaster / ORA) — PhotoCraft'ta katmanlı düzenleme ---


def _layer_name(element: dict, index: int, data: dict) -> str:
    kind = element.get("type")
    if kind == "block":
        return "Blok (Renk)"
    if kind == "text":
        value = str(data.get(element.get("key"), "") or "")
        return f"Metin: {value[:28]}" if value else f"Metin {index}"
    if kind == "band":
        value = str(data.get(element.get("key"), "") or "")
        return f"Bant: {value[:28]}" if value else f"Bant {index}"
    if kind == "chips":
        return "Tarihler"
    if kind == "price":
        return "Fiyat"
    if kind == "logo":
        return "Logo"
    if kind == "contact":
        return "İletişim"
    return f"Katman {index}"


def render_layers(
    layout: dict,
    data: dict,
    *,
    hero_bytes: bytes | None = None,
    logo_bytes: bytes | None = None,
) -> tuple[list[tuple[str, Image.Image]], int, int]:
    """Tasarımı ayrı katman görüntülerine böler (zemin + her element)."""

    width = int(layout.get("width", 1080))
    height = int(layout.get("height", 1350))

    base = Image.open(
        io.BytesIO(
            render_post(
                layout, data, hero_bytes=hero_bytes, logo_bytes=logo_bytes, elements=[]
            )
        )
    ).convert("RGBA")
    layers: list[tuple[str, Image.Image]] = [("Zemin (Arka Plan)", base)]

    for index, element in enumerate(layout.get("elements", [])):
        rendered = Image.open(
            io.BytesIO(
                render_post(
                    layout,
                    data,
                    hero_bytes=None,
                    logo_bytes=logo_bytes,
                    elements=[element],
                    transparent=True,
                )
            )
        ).convert("RGBA")
        if rendered.getbbox() is None:
            continue
        layers.append((_layer_name(element, index, data), rendered))

    return layers, width, height


def build_ora(layers: list[tuple[str, Image.Image]], width: int, height: int) -> bytes:
    """Katmanları OpenRaster (.ora) ZIP'ine yazar (PhotoCraft katmanlı okur)."""

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            zipfile.ZipInfo("mimetype"), "image/openraster", compress_type=zipfile.ZIP_STORED
        )

        entries: list[str] = []
        for index, (name, image) in enumerate(layers):
            filename = f"data/layer_{index:03d}.png"
            png = io.BytesIO()
            image.save(png, format="PNG")
            archive.writestr(filename, png.getvalue(), compress_type=zipfile.ZIP_DEFLATED)
            entries.append(
                f'<layer name="{_esc(name)}" src="{filename}" x="0" y="0" '
                f'opacity="1" visibility="visible"/>'
            )

        stack = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<image version="0.0.3" w="{width}" h="{height}" xres="72" yres="72">\n'
            '<stack name="root">\n' + "\n".join(entries) + "\n</stack>\n</image>"
        )
        archive.writestr("stack.xml", stack, compress_type=zipfile.ZIP_DEFLATED)

        merged = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        for _, image in layers:
            merged = Image.alpha_composite(merged, image)
        thumbnail = merged.convert("RGB")
        thumbnail.thumbnail((256, 256))
        thumb_bytes = io.BytesIO()
        thumbnail.save(thumb_bytes, format="PNG")
        archive.writestr(
            "Thumbnails/thumbnail.png",
            thumb_bytes.getvalue(),
            compress_type=zipfile.ZIP_DEFLATED,
        )

    return buffer.getvalue()
