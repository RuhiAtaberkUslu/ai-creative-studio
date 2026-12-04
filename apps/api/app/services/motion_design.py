"""Sahne tasarım katmanı — "tasarımcı elinden çıkmış" tipografi + referans render.

Bir storyboard sahnesini poster düzeninde işler (DESIGN_FORMULA.md):

    [ script kicker ]   duygusal tırnak (Dancing Script, aksan renk)
    [ BÜYÜK BAŞLIK  ]   destinasyon (Oswald kalın, ≤2 satır, aksan kelime renkli)
    [ aksan çizgisi ]   kısa marka çizgisi (FFmpeg drawbox ile CANLANIR)
    [ meta satırı   ]   destinasyon · süre (Inter)
    [ fiyat pill'i  ]   süre/fiyat (aksan dolgulu kapsül)

Kural: metin her zaman AYRI bir RGBA katmanıdır; fotoğrafın içine gömülmez.
Anime edilen katman: arka plan (eased parallax) + metin bloğu (kayarak+görünerek)
+ aksan çizgisi (yandan büyüyerek) + opsiyonel müzik (giriş/çıkış fade).
"""

from __future__ import annotations

import io
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from app.core.config import get_settings
from app.core.errors import AppError
from app.services.template_render import _font, _wrap_lines

FPS = 30
_MEASURE = ImageDraw.Draw(Image.new("L", (4, 4)))

# Fontlarda olmayan (tofu) glifleri güvenli karşılıklarıyla değiştir.
_GLYPH_MAP = str.maketrans({
    "→": "—", "←": "—", "↔": "—", "⇒": "—", "⟶": "—", "➜": "—", "»": "—",
    "…": "...", "•": "·", "✕": "x", "\u00a0": " ",
})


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
    """Metin bölgesi için degrade karartma (WCAG okunabilirlik)."""
    width, height = canvas.size
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    a, b = int(height * start_frac), int(height * end_frac)
    span = b - a
    if span == 0:
        span = 1
    lines = range(min(a, b), max(a, b))
    for y in lines:
        t = abs(y - a) / abs(span)
        if a > b:
            t = 1 - t
        draw.line([(0, y), (width, y)], fill=int(max_alpha * t))
    return Image.composite(Image.new("RGB", (width, height), (7, 9, 14)), canvas, mask)


def scrim_cover(image_bytes: bytes, width: int, height: int) -> Image.Image:
    """Görseli kanava sığdırır ve metin bölgesine güçlü degrade karartma uygular."""
    return _scrim(_cover(image_bytes, width, height), start_frac=0.30, end_frac=1.0, max_alpha=235)


def _light_leak(width: int, height: int, accent: tuple[int, int, int]) -> Image.Image:
    """Köşeden sızan yumuşak sıcak ışık (film hissi). Çok hafif."""
    small = 256
    mask = Image.new("L", (small, small), 0)
    md = ImageDraw.Draw(mask)
    cx, cy = small * 0.86, small * 0.16
    for r in range(small, 0, -3):
        alpha = int(50 * (1 - r / small) ** 2)
        md.ellipse([cx - r, cy - r, cx + r, cy + r], fill=alpha)
    warm = (255, int(accent[0] * 0.55 + 150), 120)
    leak = Image.new("RGBA", (small, small), (*warm, 0))
    leak.putalpha(mask)
    leak = leak.resize((int(width * 1.1), int(height * 1.1)), Image.LANCZOS)
    leak = leak.filter(ImageFilter.GaussianBlur(60))
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    layer.alpha_composite(leak, (int(width * 0.55), int(-height * 0.28)))
    return layer


def _draw_mixed_line(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    line: str,
    font,
    fill: tuple[int, int, int],
    accent: tuple[int, int, int],
    accent_word: str | None,
    shadow: bool = True,
) -> None:
    cursor = x
    space = font.getlength(" ") if hasattr(font, "getlength") else _MEASURE.textbbox((0, 0), " ", font=font)[2]
    target = (accent_word or "").strip().upper()
    for word in line.split():
        is_accent = bool(target) and word.strip(".,!?:;·").upper() == target
        color = accent if is_accent else fill
        if shadow:
            draw.text((cursor + 3, y + 3), word, font=font, fill=(0, 0, 0, 150))
        draw.text((cursor, y), word, font=font, fill=color)
        cursor += _MEASURE.textbbox((0, 0), word, font=font)[2] + space


def _line_width(line: str, font) -> float:
    words = line.split()
    if not words:
        return 0.0
    space = font.getlength(" ") if hasattr(font, "getlength") else _MEASURE.textbbox((0, 0), " ", font=font)[2]
    return sum(_MEASURE.textbbox((0, 0), w, font=font)[2] for w in words) + space * (len(words) - 1)


# Sahne-tipine göre düzen varyantları (DESIGN_FORMULA: hiyerarşi + cesur farklar).
_VARIANTS: dict[str, dict] = {
    "hero": dict(title=0.122, kicker=0.052, meta=0.030, pill=0.030, anchor=0.60, bar_w=0.15, align="left"),
    "standard": dict(title=0.096, kicker=0.048, meta=0.029, pill=0.029, anchor=0.66, bar_w=0.16, align="left"),
    "minimal": dict(title=0.082, kicker=0.044, meta=0.028, pill=0.028, anchor=0.588, bar_w=0.13, align="left"),
    "center": dict(title=0.106, kicker=0.050, meta=0.030, pill=0.030, anchor=0.56, bar_w=0.16, align="center"),
}


def compose_scene_overlay(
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
) -> tuple[bytes, dict]:
    """Sahne metin katmanını (RGBA PNG) ve aksan çizgisi geometrisini döndürür."""
    preset = _VARIANTS.get(variant, _VARIANTS["standard"])
    align = preset["align"]
    kicker, title, meta, pill_text = (_sanitize(kicker), _sanitize(title), _sanitize(meta), _sanitize(pill_text))
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    overlay.alpha_composite(_light_leak(width, height, accent))
    draw = ImageDraw.Draw(overlay)

    margin_x = round(width * 0.075)
    block_w = width - 2 * margin_x

    kicker_size = round(width * preset["kicker"])
    meta_size = round(width * preset["meta"])
    pill_size = round(width * preset["pill"])

    # Başlık: ≤2 satıra sığacak punto
    title_lines: list[str] = []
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

    if kicker:
        kfont = _font(kicker_size, False, "script")
        kx = margin_x if align == "left" else round((width - _MEASURE.textbbox((0, 0), kicker, font=kfont)[2]) / 2)
        draw.text((kx + 2, y + 2), kicker, font=kfont, fill=(0, 0, 0, 140))
        draw.text((kx, y), kicker, font=kfont, fill=accent)
        y += kicker_h + gap_kicker

    title_font = _font(title_size, True, "display")
    for line in title_lines:
        if align == "left":
            lx = margin_x
        else:
            lx = round(margin_x + (block_w - _line_width(line, title_font)) / 2)
        _draw_mixed_line(draw, lx, y, line, title_font, (255, 255, 255), accent, accent_word)
        y += line_h

    y += gap_bar_above
    bar_x = margin_x if align == "left" else (width - bar_w) // 2
    bar = {"x": bar_x, "y": y, "w": bar_w, "h": bar_h}
    y += bar_h + gap_bar_below

    if meta:
        mfont = _font(meta_size, False, "body")
        mx = margin_x if align == "left" else round((width - _MEASURE.textbbox((0, 0), meta, font=mfont)[2]) / 2)
        draw.text((mx + 2, y + 2), meta, font=mfont, fill=(0, 0, 0, 130))
        draw.text((mx, y), meta, font=mfont, fill=(238, 241, 246))
        y += meta_h + gap_meta

    if pill_text:
        font = _font(pill_size, True, "body")
        tw = _MEASURE.textbbox((0, 0), pill_text, font=font)[2]
        pill_w = tw + 2 * pad_x
        px = margin_x if align == "left" else (width - pill_w) // 2
        draw.rounded_rectangle(
            [px, y, px + pill_w, y + pill_h], radius=pill_h // 2, fill=accent,
        )
        box = _MEASURE.textbbox((0, 0), pill_text, font=font)
        draw.text(
            (px + pad_x, y + (pill_h - (box[3] - box[1])) // 2 - box[1]),
            pill_text, font=font, fill=(255, 255, 255),
        )

    buffer = io.BytesIO()
    overlay.save(buffer, format="PNG")
    return buffer.getvalue(), bar


def _run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        raise AppError(
            "FFmpeg hatası: " + result.stderr.decode("utf-8", "ignore")[-600:],
            status_code=500,
            code="ffmpeg_error",
        )


def render_reference_scene(
    bg_bytes: bytes,
    overlay_png: bytes,
    bar: dict,
    width: int,
    height: int,
    *,
    duration: float = 5.0,
    accent: tuple[int, int, int] = (226, 58, 46),
    music: bytes | None = None,
    enter: float = 0.18,
    scrim: tuple[float, float, int] = (0.32, 1.0, 235),
) -> bytes:
    """Tek referans sahne: eased parallax + film grade + kademeli giriş + müzik."""
    frames = max(1, int(duration * FPS))
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        bg_path = work / "bg.png"
        _scrim(_cover(bg_bytes, width, height), start_frac=scrim[0], end_frac=scrim[1], max_alpha=scrim[2]).save(bg_path)
        ov_path = work / "overlay.png"
        ov_path.write_bytes(overlay_png)

        ease_bg = f"(1-pow(1-on/{frames},3))"  # ease-out cubic
        ease_txt = f"(1-pow(1-min(1,max(0,(t-{enter})/0.9)),3))"
        ease_bar = f"min(1,max(0,(t-{enter + 0.32})/0.6))"

        chain = (
            f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
            f"zoompan=z='1+0.22*{ease_bg}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"s={width}x{height}:fps={FPS},"
            f"eq=contrast=1.05:saturation=1.07,vignette=PI/5,noise=alls=5:allf=t+u,"
            f"fade=t=in:st=0:d=0.6[bg];"
            f"[1:v]format=rgba,fade=t=in:st={enter}:d=0.55:alpha=1[ov];"
            f"[bg][ov]overlay=x=0:y='44*(1-{ease_txt})':format=auto[v1];"
            f"[v1]drawbox=x={bar['x']}:y={bar['y']}:w='{bar['w']}*{ease_bar}':h={bar['h']}:"
            f"color={_hexstr(accent)}@1:t=fill:enable='gte(t,{enter + 0.32})'[vout]"
        )
        out = work / "ref.mp4"
        _run([
            get_settings().ffmpeg_path, "-y", "-i", str(bg_path),
            "-loop", "1", "-framerate", str(FPS), "-i", str(ov_path),
            "-filter_complex", chain, "-map", "[vout]", "-t", f"{duration}", "-r", str(FPS),
            "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", str(out),
        ])

        if music:
            music_path = work / "music.bin"
            music_path.write_bytes(music)
            out_m = work / "ref_music.mp4"
            _run([
                get_settings().ffmpeg_path, "-y", "-i", str(out), "-i", str(music_path),
                "-c:v", "copy", "-af", f"afade=t=in:st=0:d=1,afade=t=out:st={max(0, duration - 1.2):.2f}:d=1.2",
                "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(out_m),
            ])
            return out_m.read_bytes()
        return out.read_bytes()
