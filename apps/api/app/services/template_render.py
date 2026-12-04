"""Şablon render motoru (Pillow).

Bir tur verisi + şablon düzeni (tema paleti) + hero görsel + logo alır; Erova
poster stiline uygun bir PNG üretir. Renkler ``@primary`` gibi palet
anahtarlarıyla verilir; böylece aynı düzen farklı temalarla renklenir.

Kural: metin her zaman AYRI katman olarak basılır; hero fotoğrafın içine metin
gömülmez.
"""

from __future__ import annotations

import io
import os

from PIL import Image, ImageDraw, ImageFont, ImageOps

WHITE = "#FFFFFF"


def _hex(color: str) -> tuple[int, int, int]:
    value = color.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def _resolve(color: str | None, palette: dict) -> str:
    if not color:
        return "#FFFFFF"
    if color.startswith("@"):
        return palette.get(color[1:], "#FFFFFF")
    return color


_FONT_FILES = {
    False: [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ],
    True: [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ],
}


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for path in _FONT_FILES[bold]:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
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


def _gradient_overlay(canvas: Image.Image) -> Image.Image:
    width, height = canvas.size
    gradient = Image.linear_gradient("L").resize((width, height))
    dark = Image.new("RGB", (width, height), (8, 10, 16))
    top_mask = gradient.point(lambda v: max(0, 150 - v))
    bottom_mask = gradient.point(lambda v: max(0, v - 120))
    canvas = Image.composite(dark, canvas, top_mask)
    return Image.composite(dark, canvas, bottom_mask)


def _paste_cover(canvas: Image.Image, data: bytes, centering=(0.5, 0.42)) -> None:
    image = Image.open(io.BytesIO(data)).convert("RGB")
    fitted = ImageOps.fit(image, canvas.size, method=Image.LANCZOS, centering=centering)
    canvas.paste(fitted, (0, 0))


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
) -> bytes:
    width = int(layout.get("width", 1080))
    height = int(layout.get("height", 1350))
    scale = width / 1080
    palette = layout.get("palette", {})

    canvas = Image.new("RGB", (width, height), _hex(_resolve("@background", palette)))

    if hero_bytes:
        centering = tuple(layout.get("hero_centering", [0.5, 0.42]))
        _paste_cover(canvas, hero_bytes, centering=centering)
        canvas = _gradient_overlay(canvas)

    draw = ImageDraw.Draw(canvas)

    for element in layout.get("elements", []):
        kind = element.get("type")
        size = int(element.get("size", 40) * scale)
        color = _hex(_resolve(element.get("color", "@text"), palette))
        bg = _hex(_resolve(element.get("bg", "@primary"), palette))
        bold = bool(element.get("bold", False))
        cx = int(element.get("x", 0.5) * width)
        cy = int(element.get("y", 0.5) * height)

        if kind == "text":
            text = str(data.get(element["key"], "") or "")
            if text:
                _draw_centered(
                    draw, cx, cy, text, _font(size, bold), color, element.get("shadow", False)
                )

        elif kind == "band":
            text = str(data.get(element["key"], "") or "")
            if text:
                font = _font(size, bold)
                box = _bbox(draw, text, font)
                pad_x = int(element.get("pad_x", 40) * scale)
                pad_y = int(element.get("pad_y", 16) * scale)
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
            font = _font(size, bold)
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
            font = _font(size, True)
            price_font = _font(int(size * 1.15), True)
            pad_x = int(element.get("pad_x", 40) * scale)
            pad_y = int(element.get("pad_y", 20) * scale)
            gap = int(30 * scale)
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
            font = _font(size, True)
            pad = int(40 * scale)
            bh = int(element.get("height", 96) * scale)
            draw.rounded_rectangle(
                [pad, cy - bh // 2, width - pad, cy + bh // 2],
                radius=int(24 * scale),
                fill=bg,
            )
            text = f"\u260e {phone}    \U0001F4AC {whatsapp}".strip()
            _draw_centered(draw, width // 2, cy, text, font, color)

    buffer = io.BytesIO()
    canvas.save(buffer, format="PNG")
    return buffer.getvalue()
