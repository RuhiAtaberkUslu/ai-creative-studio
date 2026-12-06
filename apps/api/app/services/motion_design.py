"""Sahne tasarım katmanı — poster tipografi + katmanlı animasyon.

Bir sahneyi poster düzeninde işler ve **her öğeyi ayrı bir RGBA katmanı** olarak
üretir; böylece FFmpeg her katmanı bağımsız anime eder (kelime kelime belirme,
başlık overshoot, pill pop, aksan çizgisi büyüme, ışık süpürme, parallax).

Düzen (DESIGN_FORMULA.md):
    [ script kicker ]  →  [ BÜYÜK BAŞLIK (kelime kelime) ]  →  [ aksan çizgisi ]
    →  [ meta ]  →  [ fiyat pill'i ]

Kural: metin her zaman AYRI katmandır; fotoğrafın içine gömülmez.
"""

from __future__ import annotations

import io
import math
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from app.core.config import get_settings
from app.core.errors import AppError
from app.services.template_render import _font, _wrap_lines

FPS = 30
_MEASURE = ImageDraw.Draw(Image.new("L", (4, 4)))

_GLYPH_MAP = str.maketrans({
    "→": "—", "←": "—", "↔": "—", "⇒": "—", "⟶": "—", "➜": "—", "»": "—",
    "…": "...", "•": "·", "✕": "x", "\u00a0": " ",
})

# Sahne-tipine göre düzen varyantları.
_VARIANTS: dict[str, dict] = {
    "hero": dict(title=0.122, kicker=0.052, meta=0.030, pill=0.030, anchor=0.60, bar_w=0.15, align="left"),
    "standard": dict(title=0.096, kicker=0.048, meta=0.029, pill=0.029, anchor=0.66, bar_w=0.16, align="left"),
    "minimal": dict(title=0.082, kicker=0.044, meta=0.028, pill=0.028, anchor=0.588, bar_w=0.13, align="left"),
    "center": dict(title=0.106, kicker=0.050, meta=0.030, pill=0.030, anchor=0.56, bar_w=0.16, align="center"),
}


def _sanitize(text: str) -> str:
    return str(text or "").translate(_GLYPH_MAP)


def _hex(color: str) -> tuple[int, int, int]:
    value = color.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def _hexstr(rgb: tuple[int, int, int]) -> str:
    return "0x%02X%02X%02X" % rgb


def _cover(image_bytes: bytes, width: int, height: int) -> Image.Image:
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    return ImageOps.fit(image, (width, height), method=Image.LANCZOS, centering=(0.5, 0.42))


def _scrim(canvas: Image.Image, *, start_frac: float, end_frac: float, max_alpha: int) -> Image.Image:
    width, height = canvas.size
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    a, b = int(height * start_frac), int(height * end_frac)
    span = b - a or 1
    for y in range(min(a, b), max(a, b)):
        t = abs(y - a) / abs(span)
        if a > b:
            t = 1 - t
        draw.line([(0, y), (width, y)], fill=int(max_alpha * t))
    return Image.composite(Image.new("RGB", (width, height), (7, 9, 14)), canvas, mask)


def scrim_cover(image_bytes: bytes, width: int, height: int) -> Image.Image:
    return _scrim(_cover(image_bytes, width, height), start_frac=0.30, end_frac=1.0, max_alpha=235)


def _png(img: Image.Image) -> bytes:
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def _light_sweep(width: int, height: int) -> Image.Image:
    """Çapraz yumuşak beyaz ışık bandı (hareketli, düşük alfa)."""
    band_w = int(width * 0.42)
    layer = Image.new("RGBA", (band_w, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for x in range(band_w):
        t = x / band_w
        alpha = int(70 * math.sin(math.pi * t) ** 1.5)
        draw.line([(x, 0), (x, height)], fill=(255, 255, 255, alpha))
    layer = layer.rotate(18, expand=True, resample=Image.BICUBIC)
    layer = layer.filter(ImageFilter.GaussianBlur(24))
    return layer


def _line_width(line: str, font) -> float:
    words = line.split()
    if not words:
        return 0.0
    space = font.getlength(" ") if hasattr(font, "getlength") else _MEASURE.textbbox((0, 0), " ", font=font)[2]
    return sum(_MEASURE.textbbox((0, 0), w, font=font)[2] for w in words) + space * (len(words) - 1)


_PUNCT_ONLY = set(".,!?:;·—–-")


def _group_words(line: str) -> list[str]:
    """Tek başına noktalama olan token'ları önceki kelimeye bağlar (katman sayısını düşürür)."""
    out: list[str] = []
    for tok in line.split():
        if out and all(ch in _PUNCT_ONLY for ch in tok):
            out[-1] = f"{out[-1]} {tok}"
        else:
            out.append(tok)
    return out


def _crop_layer(canvas: Image.Image) -> tuple[bytes, int, int] | None:
    box = canvas.getbbox()
    if box is None:
        return None
    return _png(canvas.crop(box)), box[0], box[1]


def _word_canvas(word: str, font, x: int, y: int, fill, width: int, height: int) -> Image.Image:
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.text((x + 3, y + 3), word, font=font, fill=(0, 0, 0, 150))
    draw.text((x, y), word, font=font, fill=fill)
    return canvas


# --- ffmpeg ifade yardımcıları ---

def _ease_out(start: float, dur: float) -> str:
    x = f"min(1,max(0,(t-{start})/{dur}))"
    return f"(1-pow(1-{x},3))"


def _ease_back(start: float, dur: float) -> str:
    x = f"min(1,max(0,(t-{start})/{dur}))"
    return f"(1+2.70158*pow({x}-1,3)+1.70158*pow({x}-1,2))"


def _rise_layer(canvas: Image.Image, *, enter: float, rise: int = 46, dur: float = 0.5,
                ease: str = "back", drift: float = 0.0, fade_out_start: float | None = None) -> dict | None:
    """Öğeyi kendi sınırına kırpar; x/y ekseninde anime eder (küçük PNG → az bellek)."""
    cropped = _crop_layer(canvas)
    if cropped is None:
        return None
    png, ox, oy = cropped
    ease_expr = _ease_back(enter, dur) if ease == "back" else _ease_out(enter, dur)
    y = f"{oy}+{rise}*(1-{ease_expr})"
    if drift:
        y += f"-{drift}*max(0,t-{enter})"
    vf = f"format=rgba,fade=t=in:st={enter}:d={dur}:alpha=1"
    if fade_out_start is not None:
        vf += f",fade=t=out:st={fade_out_start}:d=0.4:alpha=1"
    return {"png": png, "xexpr": str(ox), "yexpr": y, "vf": vf}


def _wipe_layer(canvas: Image.Image, *, enter: float, dur: float, width: int, span: int) -> dict | None:
    cropped = _crop_layer(canvas)
    if cropped is None:
        return None
    png, ox, oy = cropped
    x = f"min(1,max(0,(t-{enter})/{dur}))"
    xexpr = f"{ox - span}+({width + span})*{x}"
    vf = f"format=rgba,fade=t=in:st={enter}:d=0.2:alpha=1,fade=t=out:st={enter + dur - 0.25}:d=0.25:alpha=1"
    return {"png": png, "xexpr": xexpr, "yexpr": str(oy), "vf": vf}


def _add(layers: list[dict], layer: dict | None) -> None:
    if layer is not None:
        layers.append(layer)


# --- Metin sahnesi katmanları ---

def compose_scene_layers(
    *,
    kicker: str = "",
    title: str = "",
    accent_word: str | None = None,
    meta: str = "",
    pill_text: str = "",
    width: int,
    height: int,
    accent: tuple[int, int, int],
    variant: str = "standard",
    sweep: bool = True,
) -> dict:
    """Metin sahnesi katmanlarını (RGBA PNG listesi + aksan çizgisi) döndürür."""
    preset = _VARIANTS.get(variant, _VARIANTS["standard"])
    align = preset["align"]
    kicker, title, meta, pill_text = (_sanitize(kicker), _sanitize(title), _sanitize(meta), _sanitize(pill_text))

    margin_x = round(width * 0.075)
    block_w = width - 2 * margin_x

    kicker_size = round(width * preset["kicker"])
    meta_size = round(width * preset["meta"])
    pill_size = round(width * preset["pill"])

    title_lines: list[str] = [""]
    title_size = round(width * preset["title"])
    for size in range(title_size, 40, -2):
        font = _font(size, True, "display")
        title_lines = _wrap_lines(_MEASURE, title.upper(), font, block_w) if title else [""]
        if len(title_lines) <= 2:
            title_size = size
            break

    line_h = round(title_size * 1.02)
    bar_h = max(5, round(width * 0.006))
    bar_w = round(width * preset["bar_w"])

    gap_kicker = round(width * 0.020)
    gap_bar_above = round(width * 0.022)
    gap_bar_below = round(width * 0.028)
    gap_meta = round(width * 0.030)
    pad_x = round(width * 0.030)
    pad_y = round(width * 0.019)

    kicker_h = kicker_size if kicker else 0
    meta_h = round(meta_size * 1.3) if meta else 0
    pill_h = pill_size + 2 * pad_y if pill_text else 0

    total = (kicker_h + gap_kicker) + len(title_lines) * line_h
    total += gap_bar_above + bar_h + gap_bar_below
    total += (meta_h + gap_meta) + pill_h
    y = round(height * preset["anchor"]) - total

    layers: list[dict] = []

    if kicker:
        kfont = _font(kicker_size, False, "script")
        kx = margin_x if align == "left" else round((width - _MEASURE.textbbox((0, 0), kicker, font=kfont)[2]) / 2)
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d = ImageDraw.Draw(canvas)
        d.text((kx + 2, y + 2), kicker, font=kfont, fill=(0, 0, 0, 140))
        d.text((kx, y), kicker, font=kfont, fill=accent)
        _add(layers, _rise_layer(canvas, enter=0.0, rise=28, dur=0.5, ease="out", drift=2.0))
        y += kicker_h + gap_kicker

    title_font = _font(title_size, True, "display")
    target = (accent_word or "").strip().upper()
    word_i = 0
    for line in title_lines:
        words = _group_words(line)
        space = title_font.getlength(" ") if hasattr(title_font, "getlength") else _MEASURE.textbbox((0, 0), " ", font=title_font)[2]
        if align == "left":
            cursor = margin_x
        else:
            cursor = margin_x + (block_w - _line_width(line, title_font)) / 2
        for word in words:
            is_accent = bool(target) and word.strip(".,!?:;· ").upper() == target
            _add(layers, _rise_layer(
                _word_canvas(word, title_font, int(cursor), y, accent if is_accent else (255, 255, 255), width, height),
                enter=0.12 + word_i * 0.09, rise=54, dur=0.55, ease="back", drift=4.0,
            ))
            cursor += _MEASURE.textbbox((0, 0), word, font=title_font)[2] + space
            word_i += 1
        y += line_h

    y += gap_bar_above
    bar_x = margin_x if align == "left" else (width - bar_w) // 2
    bar = {"x": bar_x, "y": y, "w": bar_w, "h": bar_h}
    y += bar_h + gap_bar_below

    if meta:
        mfont = _font(meta_size, False, "body")
        mx = margin_x if align == "left" else round((width - _MEASURE.textbbox((0, 0), meta, font=mfont)[2]) / 2)
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d = ImageDraw.Draw(canvas)
        d.text((mx + 2, y + 2), meta, font=mfont, fill=(0, 0, 0, 130))
        d.text((mx, y), meta, font=mfont, fill=(238, 241, 246))
        _add(layers, _rise_layer(canvas, enter=0.55 + word_i * 0.02, rise=34, dur=0.5, ease="out", drift=2.0))
        y += meta_h + gap_meta

    if pill_text:
        font = _font(pill_size, True, "body")
        tw = _MEASURE.textbbox((0, 0), pill_text, font=font)[2]
        pill_w = tw + 2 * pad_x
        px = margin_x if align == "left" else (width - pill_w) // 2
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle([px, y, px + pill_w, y + pill_h], radius=pill_h // 2, fill=accent)
        box = _MEASURE.textbbox((0, 0), pill_text, font=font)
        d.text((px + pad_x, y + (pill_h - (box[3] - box[1])) // 2 - box[1]), pill_text, font=font, fill=(255, 255, 255))
        _add(layers, _rise_layer(canvas, enter=0.72, rise=40, dur=0.45, ease="back"))

    return {"layers": layers, "bar": bar, "sweep": (_light_sweep(width, height), 1.1) if sweep else None}


# --- Harita sahnesi katmanları ---

def compose_map_layers(
    from_label: str, to_label: str, duration: float, width: int, height: int,
    accent: tuple[int, int, int], animate: bool = True,
) -> tuple[bytes, list[dict], dict]:
    """Harita arka planı + (animasyonluysa) rota katmanları; marker geometrisi."""
    bg = Image.new("RGB", (width, height), (14, 23, 38))
    draw = ImageDraw.Draw(bg)
    for gx in range(0, width, max(1, int(width * 0.1))):
        draw.line([(gx, 0), (gx, height)], fill=(22, 34, 54))
    for gy in range(0, height, max(1, int(height * 0.08))):
        draw.line([(0, gy), (width, gy)], fill=(22, 34, 54))

    p0 = (int(width * 0.22), int(height * 0.66))
    p1 = (int(width * 0.78), int(height * 0.34))
    mid = (int(width * 0.5), int(height * 0.42))
    steps = 48
    points = [
        (
            (1 - i / steps) ** 2 * p0[0] + 2 * (1 - i / steps) * (i / steps) * mid[0] + (i / steps) ** 2 * p1[0],
            (1 - i / steps) ** 2 * p0[1] + 2 * (1 - i / steps) * (i / steps) * mid[1] + (i / steps) ** 2 * p1[1],
        )
        for i in range(steps + 1)
    ]

    # Uç noktalar + etiketler arka planda (soluk)
    radius = max(8, int(width * 0.014))
    label_font = _font(int(width * 0.045), True, "display")
    for point, label in ((p0, from_label), (p1, to_label)):
        draw.ellipse([point[0] - radius, point[1] - radius, point[0] + radius, point[1] + radius], fill=(255, 255, 255))
        box = draw.textbbox((0, 0), label, font=label_font)
        draw.text((point[0] - (box[2] - box[0]) // 2, point[1] + radius + int(height * 0.012)), label,
                  font=label_font, fill=(230, 235, 245))

    # Rota: animasyonluysa parça parça çizilir; değilse statik olarak arka plana çizilir.
    thickness = max(4, int(width * 0.006))
    layers: list[dict] = []
    if not animate:
        for j in range(len(points) - 1):
            draw.line([points[j], points[j + 1]], fill=accent, width=thickness)
    else:
        seg_len = 12
        for i in range(0, len(points) - 1, seg_len):
            end = min(i + seg_len, len(points) - 1)
            seg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            sd = ImageDraw.Draw(seg)
            for j in range(i, end):
                sd.line([points[j], points[j + 1]], fill=accent, width=thickness)
            enter = 0.3 + (i / len(points)) * (duration * 0.45)
            _add(layers, _rise_layer(seg, enter=enter, rise=0, dur=0.3, ease="out"))

    marker = {"p0": p0, "p1": p1}
    return _png(bg), layers, marker


def logo_layer(logo_bytes: bytes, width: int, height: int, top: int) -> list[dict]:
    """İntro için logo katmanı (yay ile belirir)."""
    logo = Image.open(io.BytesIO(logo_bytes)).convert("RGBA")
    target_h = int(height * 0.11)
    ratio = target_h / logo.height
    logo = logo.resize((int(logo.width * ratio), target_h))
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    canvas.paste(logo, ((width - logo.width) // 2, top), logo)
    layer = _rise_layer(canvas, enter=0.0, rise=0, dur=0.9, ease="out")
    return [layer] if layer else []


# --- FFmpeg segment ---

def _ffmpeg_error(stderr: bytes) -> str:
    text = stderr.decode("utf-8", "ignore").replace("\r", "\n")
    lines = [ln for ln in text.split("\n") if ln.strip()]
    interesting = [ln for ln in lines if not ("frame=" in ln and "fps=" in ln)]
    keys = ("error", "invalid", "no such", "failed", "cannot", "unable", "not found",
            "undefined", "option", "matches no", "does not exist")
    err_lines = [ln for ln in interesting if any(k in ln.lower() for k in keys)]
    chosen = err_lines[-4:] or interesting[-6:]
    return (" | ".join(chosen)[-500:] + " || RAW: " + text[-1200:])


def _run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        raise AppError(
            "FFmpeg hatası: " + _ffmpeg_error(result.stderr),
            status_code=500,
            code="ffmpeg_error",
        )


def segment_scene(
    base_path: Path,
    layers: list[dict] | None,
    bar: dict | None,
    duration: float,
    width: int,
    height: int,
    kind: str,
    zoom_speed: float,
    out_path: Path,
    *,
    sweep: tuple[bytes, float] | None = None,
    pre_extra: str = "",
    accent_hex: str = "0xE23A2E",
    zoom_in: bool = True,
    pan: str = "none",
) -> None:
    ffmpeg = get_settings().ffmpeg_path
    frames = max(1, int(duration * FPS))
    grade = "eq=contrast=1.04:saturation=1.06,vignette=PI/5.5,noise=alls=4:allf=t+u"

    inputs: list[str] = []
    if kind == "clip":
        inputs += ["-stream_loop", "-1", "-i", str(base_path)]
        base = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={FPS}"
    else:
        inputs += ["-i", str(base_path)]
        ease_bg = f"(1-pow(1-on/{frames},3))"
        zoom_amount = min(0.26, max(0.05, zoom_speed * frames))
        zoom_expr = (
            f"1+{zoom_amount:.4f}*{ease_bg}" if zoom_in
            else f"1+{zoom_amount:.4f}*(1-{ease_bg})"
        )
        cx = "iw/2-(iw/zoom/2)"
        cy = "ih/2-(ih/zoom/2)"
        shift = f"(iw-iw/zoom)*0.10*(1-{ease_bg})"
        x_expr, y_expr = cx, cy
        if pan == "left":
            x_expr = f"{cx}+{shift}"
        elif pan == "right":
            x_expr = f"{cx}-{shift}"
        elif pan == "up":
            y_expr = f"{cy}+{shift}"
        elif pan == "down":
            y_expr = f"{cy}-{shift}"
        base = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
            f"zoompan=z='{zoom_expr}':d={frames}:"
            f"x='{x_expr}':y='{y_expr}':s={width}x{height}:fps={FPS}"
        )

    overlay_layers: list[dict] = list(layers or [])
    if sweep is not None:
        sweep_png, sweep_enter = sweep
        overlay_layers.append(_wipe_layer(sweep_png, enter=sweep_enter, dur=1.0, width=width, span=int(width * 0.9)))

    for layer in overlay_layers:
        png_path = out_path.with_suffix(f".{len(inputs)}.png")
        png_path.write_bytes(layer["png"])
        inputs += ["-loop", "1", "-t", f"{duration + 0.2:.3f}", "-framerate", str(FPS), "-i", str(png_path)]

    base_chain = f"{base},{grade}"
    if pre_extra:
        base_chain += "," + pre_extra

    parts = [f"[0:v]{base_chain}[bg]"]
    prev = "bg"
    for i, layer in enumerate(overlay_layers):
        parts.append(f"[{i + 1}:v]{layer['vf']}[l{i}]")
        parts.append(
            f"[{prev}][l{i}]overlay=x='{layer['xexpr']}':y='{layer['yexpr']}':format=auto[o{i}]"
        )
        prev = f"o{i}"
    if bar:
        ease_bar = "min(1,max(0,(t-0.5)/0.6))"
        parts.append(
            f"[{prev}]drawbox=x={bar['x']}:y={bar['y']}:w='{bar['w']}*{ease_bar}':h={bar['h']}:"
            f"color={accent_hex}@1:t=fill:enable='gte(t,0.5)'[vout]"
        )
        prev = "vout"
    else:
        parts.append(f"[{prev}]null[vout]")
        prev = "vout"

    _run([
        ffmpeg, "-y", *inputs, "-filter_complex", ";".join(parts), "-map", f"[{prev}]",
        "-t", f"{duration}", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
        "-pix_fmt", "yuv420p", str(out_path),
    ])


# --- Geliştirme: tek referans sahne ---

def render_reference_scene(
    bg_bytes: bytes,
    layers: list[dict],
    bar: dict | None,
    width: int,
    height: int,
    *,
    duration: float = 6.0,
    accent: tuple[int, int, int] = (226, 58, 46),
    music: bytes | None = None,
    scrim: tuple[float, float, int] = (0.30, 1.0, 240),
    sweep: tuple[bytes, float] | None = None,
) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        bg_path = work / "bg.png"
        _scrim(_cover(bg_bytes, width, height), start_frac=scrim[0], end_frac=scrim[1], max_alpha=scrim[2]).save(bg_path)
        out = work / "ref.mp4"
        segment_scene(bg_path, layers, bar, duration, width, height, "image", 0.0018, out,
                      sweep=sweep, accent_hex=_hexstr(accent))
        if music:
            music_path = work / "music.bin"
            music_path.write_bytes(music)
            out_m = work / "ref_music.mp4"
            _run([
                get_settings().ffmpeg_path, "-y", "-i", str(out), "-i", str(music_path),
                "-c:v", "copy", "-af",
                f"afade=t=in:st=0:d=1,afade=t=out:st={max(0, duration - 1.2):.2f}:d=1.2",
                "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(out_m),
            ])
            return out_m.read_bytes()
        return out.read_bytes()
