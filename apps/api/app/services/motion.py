"""Motion Studio — storyboard'dan gerçek, kaliteli video (MP4) üretimi.

Kinetik tipografi (FFmpeg drawtext/drawbox, tek geçiş) + Ken Burns + crossfade +
markalı kapanış + opsiyonel müzik.

Sahne tipleri:
  - metin sahnesi: arka plan (gerçek/AI görsel, Ken Burns) + kelime-kelime beliren
    başlık + büyüyen aksan çizgisi
  - kapanış sahnesi: markalı kart (logo + rezervasyon), sabit
"""

from __future__ import annotations

import io
import re
import subprocess
import tempfile
import uuid
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError, ProviderNotConfigured
from app.models.brand import Brand
from app.models.job import AIJob
from app.models.media import MediaFile
from app.models.project import Tour
from app.models.video import Video
from app.providers import ImageProvider, get_image_provider, get_video_provider
from app.services import brand as brand_service
from app.services.jobs import mark_failed, mark_running, mark_succeeded
from app.services.media import save_upload
from app.services.motion_design import compose_scene_overlay, scrim_cover
from app.services.template_render import _font, _wrap_lines, placeholder_hero
from app.storage import get_storage
from app.storage.base import StorageBackend

_ASPECTS = {"9:16": (1080, 1920), "4:5": (1080, 1350), "1:1": (1080, 1080), "16:9": (1920, 1080)}
FPS = 30
FADE = 0.6
ACCENT_DEFAULT = (226, 58, 46)
TEXT_Y = 0.78


def _dimensions(aspect: str) -> tuple[int, int]:
    return _ASPECTS.get(aspect, (1080, 1920))


def _hex_tuple(color: str) -> tuple[int, int, int]:
    value = color.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _accent(db: Session, project) -> tuple[int, int, int]:
    if project and project.brand_id:
        brand = db.get(Brand, project.brand_id)
        guideline = brand.guideline if brand else None
        colors = (guideline.colors if guideline else None) or []
        if colors:
            try:
                return _hex_tuple(str(colors[0].get("hex", "")))
            except (ValueError, TypeError):
                pass
    return ACCENT_DEFAULT


def _cover(image_bytes: bytes, width: int, height: int) -> Image.Image:
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    return ImageOps.fit(image, (width, height), method=Image.LANCZOS, centering=(0.5, 0.45))


def _scrim(canvas: Image.Image) -> Image.Image:
    width, height = canvas.size
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    for y in range(int(height * 0.5), height):
        t = (y - height * 0.5) / (height * 0.5)
        draw.line([(0, y), (width, y)], fill=int(180 * t))
    top = ImageDraw.Draw(mask)
    for y in range(0, int(height * 0.2)):
        top.line([(0, y), (width, y)], fill=int(90 * (1 - y / (height * 0.2))))
    return Image.composite(Image.new("RGB", (width, height), (8, 10, 16)), canvas, mask)


def _layout_words(words: list[str], width: int, base_size: int) -> tuple[int, list[float]]:
    """Tek satır için punto ve her kelimenin merkez x'ini döndürür."""
    measure = ImageDraw.Draw(Image.new("L", (4, 4)))
    size = base_size
    for _ in range(40):
        font = _font(size, True, "display")
        gap = int(size * 0.28)
        widths = [measure.textbbox((0, 0), w, font=font)[2] for w in words]
        total = sum(widths) + gap * (len(words) - 1)
        if total <= width * 0.9 or size <= 24:
            start = (width - total) / 2
            centers: list[float] = []
            cursor = start
            for w in widths:
                centers.append(cursor + w / 2)
                cursor += w + gap
            return size, centers
        size -= 4
    return size, [width / 2 for _ in words]


def _text_filter(words: list[str], width: int, height: int, accent: tuple[int, int, int], work: Path, index: int) -> str:
    if not words:
        return ""
    measure = ImageDraw.Draw(Image.new("L", (4, 4)))
    size, centers = _layout_words(words, width, int(width * 0.072))
    font = _font(size, True, "display")
    box = measure.textbbox((0, 0), "Ag", font=font)
    y = int(height * TEXT_Y)
    accent_hex = "0x%02X%02X%02X" % accent
    parts: list[str] = []
    # Akan aksan çizgisi (ortadan büyür)
    bar_w = int(width * 0.16)
    bar_y = y - int(size * 0.75)
    parts.append(
        f"drawbox=x='(w-{bar_w}*min(1,max(0,(t-0.15)/0.5)))/2':y={bar_y}:"
        f"w='{bar_w}*min(1,max(0,(t-0.15)/0.5))':h={max(5, int(width*0.006))}:"
        f"color={accent_hex}@1:t=fill:enable='gte(t,0.15)'"
    )
    for i, word in enumerate(words):
        ts = 0.3 + i * 0.14
        path = work / f"s{index}_w{i}.txt"
        path.write_text(word, encoding="utf-8")
        cx = centers[i]
        parts.append(
            f"drawtext=fontfile={_FONT_DISPLAY}:textfile={path.as_posix()}:fontsize={size}:"
            f"fontcolor=white:borderw={max(2, int(width*0.004))}:bordercolor=black@0.5:"
            f"x='{cx:.1f}-text_w/2':"
            f"y='{y}+if(gte(t,{ts}),max(0,(1-(t-{ts})/0.4))*{box[3]} ,{box[3]})':"
            f"alpha='if(lt(t,{ts}),0,min(1,(t-{ts})/0.35))':enable='gte(t,{ts})'"
        )
    return ",".join(parts)


_FONT_DISPLAY = str((Path(__file__).resolve().parent.parent / "assets" / "fonts" / "Oswald.ttf"))


def _map_image(
    from_label: str, to_label: str, width: int, height: int, accent: tuple[int, int, int]
) -> tuple[bytes, tuple[int, int], tuple[int, int]]:
    image = Image.new("RGB", (width, height), (14, 23, 38))
    draw = ImageDraw.Draw(image)
    for gx in range(0, width, max(1, int(width * 0.1))):
        draw.line([(gx, 0), (gx, height)], fill=(22, 34, 54))
    for gy in range(0, height, max(1, int(height * 0.08))):
        draw.line([(0, gy), (width, gy)], fill=(22, 34, 54))
    p0 = (int(width * 0.22), int(height * 0.66))
    p1 = (int(width * 0.78), int(height * 0.34))
    mid = (int(width * 0.5), int(height * 0.42))
    points = [
        (
            (1 - i / 60) ** 2 * p0[0] + 2 * (1 - i / 60) * (i / 60) * mid[0] + (i / 60) ** 2 * p1[0],
            (1 - i / 60) ** 2 * p0[1] + 2 * (1 - i / 60) * (i / 60) * mid[1] + (i / 60) ** 2 * p1[1],
        )
        for i in range(61)
    ]
    for i in range(0, len(points) - 1, 2):
        draw.line([points[i], points[i + 1]], fill=accent, width=max(4, int(width * 0.006)))
    radius = max(8, int(width * 0.014))
    for point in (p0, p1):
        draw.ellipse(
            [point[0] - radius, point[1] - radius, point[0] + radius, point[1] + radius],
            fill=(255, 255, 255),
        )
    font = _font(int(width * 0.045), True, "display")
    for point, label in ((p0, from_label), (p1, to_label)):
        box = draw.textbbox((0, 0), label, font=font)
        draw.text(
            (point[0] - (box[2] - box[0]) // 2, point[1] + radius + int(height * 0.012)),
            label, font=font, fill=(230, 235, 245),
        )
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue(), p0, p1


def _map_marker_filter(scene: dict) -> str:
    p0 = scene["map"]["p0"]
    p1 = scene["map"]["p1"]
    duration = float(scene["duration"])
    progress = f"min(1,max(0,t/{duration}))"
    x = f"{p0[0]}+({p1[0]}-{p0[0]})*{progress}"
    y = f"{p0[1]}+({p1[1]}-{p0[1]})*{progress}"
    glow = (
        f"drawbox=x='{x}-22':y='{y}-22':w=44:h=44:color=0xFFFFFF@0.28:t=fill:"
        f"enable='lte(t,{duration})'"
    )
    dot = (
        f"drawbox=x='{x}-9':y='{y}-9':w=18:h=18:color=0xFFFFFF@1:t=fill:"
        f"enable='lte(t,{duration})'"
    )
    return ",".join([glow, dot])


def _dark_card(width: int, height: int, accent: tuple[int, int, int]) -> Image.Image:
    base = Image.new("RGB", (width, height), (11, 14, 20))
    draw = ImageDraw.Draw(base)
    for y in range(height):
        t = y / height
        draw.line([(0, y), (width, y)], fill=(int(10 + 16 * t), int(13 + 18 * t), int(19 + 24 * t)))
    glow = Image.new("RGB", (width, height), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse(
        [-int(width * 0.1), int(height * 0.26), int(width * 1.1), int(height * 0.74)],
        fill=tuple(int(c * 0.30) for c in accent),
    )
    glow = glow.filter(ImageFilter.GaussianBlur(140))
    return ImageChops.add(base, glow)


def _center(draw: ImageDraw.ImageDraw, cx: int, y: int, text: str, font, fill, shadow: bool = True) -> int:
    box = draw.textbbox((0, 0), text, font=font)
    x = cx - (box[2] - box[0]) // 2 - box[0]
    if shadow:
        draw.text((x + 3, y + 3), text, font=font, fill=(0, 0, 0))
    draw.text((x, y), text, font=font, fill=fill)
    return box[3] - box[1]


def _fit_lines(draw, text: str, base: int, max_w: float, max_lines: int, bold: bool = True) -> tuple[list[str], int]:
    lines, size = [], base
    for size in range(int(base), 24, -2):
        font = _font(size, bold, "display")
        lines = _wrap_lines(draw, text.upper(), font, max_w)
        if len(lines) <= max_lines:
            break
    return lines, size


def _paste_logo(base: Image.Image, logo_bytes: bytes, target_h: int, top: int) -> int:
    logo = Image.open(io.BytesIO(logo_bytes)).convert("RGBA")
    ratio = target_h / logo.height
    logo = logo.resize((int(logo.width * ratio), target_h))
    base.paste(logo, ((base.width - logo.width) // 2, top), logo)
    return top + target_h


def _outro_image(
    logo_bytes: bytes | None,
    kicker: str,
    phone: str,
    whatsapp: str,
    width: int,
    height: int,
    accent: tuple[int, int, int],
) -> bytes:
    """Markalı kapanış kartı: logo + 'Rezervasyon' + telefon + WhatsApp + aksan çizgisi."""
    base = _dark_card(width, height, accent)
    draw = ImageDraw.Draw(base)
    cx = width // 2
    y = int(height * 0.30)
    if logo_bytes:
        y = _paste_logo(base, logo_bytes, int(height * 0.12), y) + int(height * 0.04)

    if kicker:
        y += _center(draw, cx, y, kicker, _font(int(width * 0.055), False, "script"), accent) + int(height * 0.03)
    if phone:
        y += _center(draw, cx, y, phone, _font(int(width * 0.075), True, "display"), (255, 255, 255)) + int(height * 0.012)
    bar_w = int(width * 0.20)
    draw.rectangle([cx - bar_w // 2, y, cx + bar_w // 2, y + max(5, int(width * 0.006))], fill=accent)
    y += int(height * 0.03)
    if whatsapp:
        _center(draw, cx, y, f"WhatsApp  {whatsapp}", _font(int(width * 0.032), False, "body"), (225, 230, 238), shadow=False)

    buffer = io.BytesIO()
    base.save(buffer, format="PNG")
    return buffer.getvalue()


def _intro_image(
    logo_bytes: bytes | None,
    title: str,
    kicker: str,
    width: int,
    height: int,
    accent: tuple[int, int, int],
) -> bytes:
    """Başlık kartı: logo (varsa) + script marka + büyük tur adı + aksan çizgisi."""
    base = _dark_card(width, height, accent)
    draw = ImageDraw.Draw(base)
    cx = width // 2
    y = int(height * 0.30)
    if logo_bytes:
        y = _paste_logo(base, logo_bytes, int(height * 0.11), y) + int(height * 0.04)

    if kicker:
        y += _center(draw, cx, y, kicker, _font(int(width * 0.052), False, "script"), accent) + int(height * 0.03)

    max_w = width * 0.82
    lines, size = _fit_lines(draw, title, int(width * 0.090), max_w, 3)
    line_h = int(size * 1.06)
    for line in lines:
        _center(draw, cx, y, line, _font(size, True, "display"), (255, 255, 255))
        y += line_h
    y += int(height * 0.02)
    bar_w = int(width * 0.22)
    draw.rectangle([cx - bar_w // 2, y, cx + bar_w // 2, y + max(5, int(width * 0.007))], fill=accent)

    buffer = io.BytesIO()
    base.save(buffer, format="PNG")
    return buffer.getvalue()


def _run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        raise AppError(
            "FFmpeg hatası: " + result.stderr.decode("utf-8", "ignore")[-500:],
            status_code=500,
            code="ffmpeg_error",
        )


def _segment(image_path: Path, extra: str, duration: float, width: int, height: int, zoom_in: bool, out_path: Path, zoom_speed: float = 0.0016) -> None:
    ffmpeg = get_settings().ffmpeg_path
    frames = max(1, int(duration * FPS))
    zoom = (
        f"min(zoom+{zoom_speed},1.28)"
        if zoom_in
        else f"if(lte(zoom,1.0),1.28,max(1.001,zoom-{zoom_speed}))"
    )
    chain = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
        f"zoompan=z='{zoom}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={FPS}"
    )
    if extra:
        chain += "," + extra
    chain += ",format=yuv420p"
    _run([
        ffmpeg, "-y", "-i", str(image_path), "-vf", chain, "-t", f"{duration}", "-r", str(FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(out_path),
    ])


def _segment_clip(clip_path: Path, extra: str, duration: float, width: int, height: int, out_path: Path) -> None:
    ffmpeg = get_settings().ffmpeg_path
    chain = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={FPS}"
    if extra:
        chain += "," + extra
    chain += ",format=yuv420p"
    _run([
        ffmpeg, "-y", "-stream_loop", "-1", "-i", str(clip_path), "-t", f"{duration}", "-an",
        "-vf", chain, "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
        "-pix_fmt", "yuv420p", str(out_path),
    ])


def _xfade(segments: list[Path], durations: list[float], transitions: list[str], out_path: Path) -> None:
    ffmpeg = get_settings().ffmpeg_path
    if len(segments) == 1:
        _run([ffmpeg, "-y", "-i", str(segments[0]), "-c:v", "libx264", "-preset", "veryfast",
              "-pix_fmt", "yuv420p", str(out_path)])
        return
    inputs: list[str] = []
    for segment in segments:
        inputs += ["-i", str(segment)]
    parts: list[str] = []
    prev = "0:v"
    offset = durations[0] - FADE
    for index in range(1, len(segments)):
        label = f"x{index}"
        transition = transitions[index] if index < len(transitions) else "fade"
        parts.append(
            f"[{prev}][{index}:v]xfade=transition={transition}:duration={FADE}:offset={offset:.3f}[{label}]"
        )
        prev = label
        offset += durations[index] - FADE
    _run([ffmpeg, "-y", *inputs, "-filter_complex", ";".join(parts), "-map", f"[{prev}]",
          "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(out_path)])


def _segment_design(
    base_path: Path,
    overlay_path: Path | None,
    bar: dict | None,
    duration: float,
    width: int,
    height: int,
    kind: str,
    zoom_speed: float,
    out_path: Path,
    *,
    pre_extra: str = "",
    enter: float = 0.15,
    accent_hex: str = "0xE23A2E",
) -> None:
    """Tek sahne: eased parallax/kırpma + film grade + poster metin katmanı + aksan çizgisi."""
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
        base = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
            f"zoompan=z='1+{zoom_amount:.4f}*{ease_bg}':d={frames}:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={FPS}"
        )
    base_chain = f"{base},{grade}"
    if pre_extra:
        base_chain += "," + pre_extra

    if overlay_path is not None:
        inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(overlay_path)]
        ease_txt = f"(1-pow(1-min(1,max(0,(t-{enter})/0.9)),3))"
        parts = [
            f"[0:v]{base_chain}[bg]",
            f"[1:v]format=rgba,fade=t=in:st={enter}:d=0.5:alpha=1[ov]",
            f"[bg][ov]overlay=x=0:y='44*(1-{ease_txt})':format=auto[v1]",
        ]
        last = "v1"
        if bar:
            ease_bar = f"min(1,max(0,(t-{enter + 0.3})/0.6))"
            parts.append(
                f"[v1]drawbox=x={bar['x']}:y={bar['y']}:w='{bar['w']}*{ease_bar}':h={bar['h']}:"
                f"color={accent_hex}@1:t=fill:enable='gte(t,{enter + 0.3})'[vout]"
            )
            last = "vout"
        chain = ";".join(parts)
    else:
        chain = f"[0:v]{base_chain}[vout]"
        last = "vout"

    _run([
        ffmpeg, "-y", *inputs, "-filter_complex", chain, "-map", f"[{last}]",
        "-t", f"{duration}", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
        "-pix_fmt", "yuv420p", str(out_path),
    ])


def render_motion(
    scenes: list[dict], width: int, height: int, *, music: bytes | None = None,
) -> bytes:
    """scenes: {media: bytes, kind, duration, overlay?, bar?, zoom_speed, transition}"""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        segments: list[Path] = []
        durations: list[float] = []
        transitions: list[str] = []
        for index, scene in enumerate(scenes):
            duration = float(scene["duration"])
            kind = scene.get("kind", "image")
            base_path = work / f"base_{index}.{'mp4' if kind == 'clip' else 'png'}"
            base_path.write_bytes(scene["media"])
            overlay_path = None
            if scene.get("overlay"):
                overlay_path = work / f"ov_{index}.png"
                overlay_path.write_bytes(scene["overlay"])
            segment = work / f"seg_{index}.mp4"
            _segment_design(
                base_path, overlay_path, scene.get("bar"), duration, width, height, kind,
                scene.get("zoom_speed", 0.0016), segment,
                pre_extra=scene.get("pre_extra", ""), enter=scene.get("enter", 0.15),
                accent_hex=scene.get("accent_hex", "0xE23A2E"),
            )
            segments.append(segment)
            durations.append(duration)
            transitions.append(scene.get("transition", "fade"))

        combined = work / "combined.mp4"
        _xfade(segments, durations, transitions, combined)
        if music:
            music_path = work / "music.bin"
            music_path.write_bytes(music)
            out = work / "out.mp4"
            total = max(1.0, sum(durations) - FADE * (len(segments) - 1))
            _run([
                get_settings().ffmpeg_path, "-y", "-i", str(combined), "-i", str(music_path),
                "-c:v", "copy", "-c:a", "aac", "-af",
                f"afade=t=in:st=0:d=1,afade=t=out:st={max(0.0, total - 1.2):.2f}:d=1.2",
                "-shortest", str(out),
            ])
            return out.read_bytes()
        return combined.read_bytes()


# --- İş yönetimi ---


def create_motion_job(
    db: Session, video: Video, generate_scenes: bool = False, music_media_id: uuid.UUID | None = None
) -> AIJob:
    job = AIJob(
        provider="ffmpeg", job_type="render", status="queued", progress=0, stage="Kuyruğa alındı",
        project_id=video.project_id,
        params={
            "video_id": str(video.id),
            "generate_scenes": generate_scenes,
            "music_media_id": str(music_media_id) if music_media_id else None,
        },
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _project_hero(db: Session, storage: StorageBackend, project_id: uuid.UUID) -> bytes | None:
    media = db.execute(
        select(MediaFile)
        .where(MediaFile.project_id == project_id, MediaFile.origin == "ai_generated")
        .order_by(MediaFile.created_at.desc()).limit(1)
    ).scalars().first()
    return storage.read(media.storage_key) if media else None


def _words_for(text: str) -> list[str]:
    tokens = [t for t in str(text).split() if t]
    return tokens if 1 <= len(tokens) <= 6 else ([str(text)] if text else [])


_STRIP = ".,!?:;·"


def _accent_word(title: str) -> str | None:
    """Başlıkta 1'den çok kelime varsa en uzun (≥5) kelimeyi aksanla renklendirir."""
    raw = [w.strip(_STRIP) for w in str(title).split()]
    cands = [w for w in raw if len(w) >= 5]
    if len(str(title).split()) < 2 or not cands:
        return None
    return max(cands, key=len)


def _variant_for(scene_type: str) -> str:
    return {"hook": "hero", "info": "standard", "map": "minimal", "cta": "center"}.get(
        scene_type, "standard"
    )


def _dest_clean(tour) -> str:
    dest = (tour.destination if tour else "") or ""
    return dest.replace(" / ", " · ").replace("/", "·")


def _price_pill(tour) -> str:
    if tour is None or not getattr(tour, "price", None):
        return ""
    try:
        value = float(tour.price)
    except (TypeError, ValueError):
        return ""
    symbol = {"TRY": "₺", "USD": "$", "EUR": "€"}.get(str(tour.currency or "TRY"), "₺")
    days = f"{tour.duration_days} gün · " if getattr(tour, "duration_days", None) else ""
    return f"{days}{symbol}{value:,.0f}".replace(",", ".") + "'den başlayan"


def run_motion_job(
    db: Session, job_id: uuid.UUID, *, provider: ImageProvider | None = None,
    storage: StorageBackend | None = None,
) -> AIJob:
    job = db.get(AIJob, job_id)
    if job is None:
        raise NotFoundError("İş bulunamadı.")

    params = job.params or {}
    video = db.get(Video, uuid.UUID(params["video_id"])) if params.get("video_id") else None
    if video is None:
        mark_failed(job, "Video bulunamadı.")
        db.commit()
        return job

    story = (video.timeline or {}).get("storyboard") or {}
    scene_specs = story.get("scenes") or []
    if not scene_specs:
        mark_failed(job, "Storyboard sahneleri yok.")
        db.commit()
        return job

    width, height = _dimensions(video.aspect_ratio)
    active_storage = storage or get_storage()
    generate_scenes = bool(params.get("generate_scenes", False))
    provider = provider or get_image_provider()

    from app.models.project import Project  # döngüyü önle

    project = db.get(Project, video.project_id) if video.project_id else None

    try:
        accent = _accent(db, project)
        hero = _project_hero(db, active_storage, video.project_id)
        brand_name = ""
        logo_bytes = None
        if project and project.brand_id:
            brand = db.get(Brand, project.brand_id)
            brand_name = brand.name if brand else ""
            logo_id = brand_service.primary_logo_media_id(db, project.brand_id)
            if logo_id:
                logo_media = db.get(MediaFile, logo_id)
                if logo_media is not None:
                    logo_bytes = active_storage.read(logo_media.storage_key)
        music = None
        if params.get("music_media_id"):
            music_media = db.get(MediaFile, uuid.UUID(params["music_media_id"]))
            if music_media is not None:
                music = active_storage.read(music_media.storage_key)

        scenes: list[dict] = []
        total = len(scene_specs)
        tour = None
        if video.project_id:
            tour = db.execute(
                select(Tour).where(Tour.project_id == video.project_id)
                .order_by(Tour.created_at.desc()).limit(1)
            ).scalars().first()
        dest_clean = _dest_clean(tour)
        price_pill = _price_pill(tour)
        accent_hex = "0x%02X%02X%02X" % accent

        intro_title = tour.name.upper() if (tour and tour.name) else ""
        scenes.append({
            "media": _intro_image(logo_bytes, intro_title, brand_name, width, height, accent),
            "kind": "image", "duration": 2.4,
            "zoom_speed": 0.0022, "transition": "fade", "accent_hex": accent_hex,
        })

        for index, scene in enumerate(scene_specs):
            mark_running(db, job, f"Sahne {index + 1}/{total} üretiliyor", 10 + int(70 * index / total))
            db.commit()
            scene_type = scene.get("type", "info")
            duration = float(scene.get("duration_seconds", 4))
            title = scene.get("on_screen_text") or scene.get("title") or ""
            variant = _variant_for(scene_type)
            overlay_png, bar = compose_scene_overlay(
                kicker="Kaçırma" if scene_type == "hook" else "",
                title=title,
                accent_word=_accent_word(title),
                meta=dest_clean,
                pill_text=price_pill if scene_type in ("hook", "cta") else "",
                width=width, height=height, accent=accent, variant=variant,
            )

            if scene_type == "map":
                dest = (tour.destination if tour else "") or ""
                parts = [p.strip() for p in re.split(r"[/·]", dest) if p.strip()]
                from_label = parts[0] if parts else "Başlangıç"
                to_label = parts[-1] if len(parts) > 1 else (parts[0] if parts else "Destinasyon")
                map_png, p0, p1 = _map_image(from_label, to_label, width, height, accent)
                map_scene = {
                    "media": map_png, "kind": "image", "duration": duration,
                    "map": {"p0": p0, "p1": p1},
                }
                scenes.append({
                    **map_scene, "pre_extra": _map_marker_filter(map_scene),
                    "overlay": overlay_png, "bar": bar, "zoom_speed": 0.0016,
                    "transition": "smoothleft", "accent_hex": accent_hex, "enter": 0.35,
                })
                continue

            media_bytes = None  # bytes (klip) ya da PIL.Image (görsel)
            kind = "image"
            # 1) Atanmış arşiv varlığı (elle seçilmiş) — öncelikli
            asset_id = scene.get("asset_id")
            if asset_id:
                media = db.get(MediaFile, uuid.UUID(asset_id))
                if media is not None:
                    data = active_storage.read(media.storage_key)
                    if media.category == "video":
                        kind, media_bytes = "clip", data
                    else:
                        media_bytes = scrim_cover(data, width, height)
            # 2) AI video (OpenRouter) — yalnızca istendiyse ve yapılandırılmışsa
            if media_bytes is None and scene.get("source") == "ai_video":
                try:
                    vprovider = get_video_provider()
                    vres = vprovider.generate(
                        scene.get("image_prompt") or scene.get("on_screen_text", ""),
                        duration_seconds=int(duration), width=width, height=height,
                    )
                    if vres.videos:
                        kind, media_bytes = "clip", vres.videos[0]
                except Exception:  # noqa: BLE001 - sağlayıcı yok/erişilemez → görsele düş
                    media_bytes = None
            # 3) AI görsel (ComfyUI) ya da mevcut hero
            if media_bytes is None:
                image = None
                if generate_scenes and scene.get("source") != "archive":
                    try:
                        result = provider.generate(scene.get("image_prompt", ""), width=width, height=height)
                        image = result.images[0] if result.images else None
                    except ProviderNotConfigured:
                        image = None
                if image is None:
                    image = hero or placeholder_hero(width, height)
                media_bytes = scrim_cover(image, width, height)

            if kind == "image":
                buffer = io.BytesIO()
                media_bytes.save(buffer, format="PNG")
                media_bytes = buffer.getvalue()
            transition = {"cta": "fadeblack"}.get(scene_type, "slideleft")
            zoom_speed = {"hook": 0.0022, "info": 0.0013}.get(scene_type, 0.0016)
            scenes.append({
                "media": media_bytes, "kind": kind, "duration": duration,
                "overlay": overlay_png, "bar": bar, "zoom_speed": zoom_speed,
                "transition": transition, "accent_hex": accent_hex,
            })

        # Kapanış kartı
        booking = (tour.booking_info or {}) if tour else {}
        phone = booking.get("phone") or ""
        whatsapp = booking.get("whatsapp") or ""
        scenes.append({
            "media": _outro_image(logo_bytes, "Rezervasyon", phone, whatsapp, width, height, accent),
            "kind": "image", "duration": 3.0,
            "zoom_speed": 0.0016, "transition": "fadeblack", "accent_hex": accent_hex,
        })

        mark_running(db, job, "Sahneler birleştiriliyor (FFmpeg)", 86)
        db.commit()
        mp4 = render_motion(scenes, width, height, music=music)

        media, _ = save_upload(
            db, active_storage, data=mp4, filename="animatic.mp4",
            content_type="video/mp4", origin="composed", project_id=video.project_id,
            source_provider="ffmpeg",
        )
        video.output_file_id = media.id
        video.status = "ready"
        job.result = {"video_id": str(video.id), "media_id": str(media.id), "scenes": len(scenes),
                      "width": width, "height": height}
        mark_succeeded(job)
    except AppError as exc:
        mark_failed(job, exc.message)
    except Exception as exc:  # noqa: BLE001
        mark_failed(job, str(exc)[:500])

    db.commit()
    db.refresh(job)
    return job
