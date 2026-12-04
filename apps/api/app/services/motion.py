"""Motion Studio — storyboard'dan gerçek, kaliteli video (MP4) üretimi.

Pipeline (sahne başına):
  1. Görsel kaynağı: AI (ComfyUI, scene.image_prompt) ya da mevcut hero
  2. Tasarım karesi: cover-fit + okunabilirlik degradesi
  3. Metin katmanı: aksan çizgisi + Oswald başlık (ayrı şeffaf katman)
  4. Hareket: Ken Burns (zoom-in/zoom-out), sahneye göre
  5. Geçiş: sahneler arası crossfade (xfade)
  6. Kapanış: markalı outro kartı (logo + rezervasyon)

Ses: `music` baytları verilirse video altına eklenir.
"""

from __future__ import annotations

import io
import subprocess
import tempfile
import uuid
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError, ProviderNotConfigured
from app.models.brand import Brand
from app.models.job import AIJob
from app.models.media import MediaFile
from app.models.project import Tour
from app.models.video import Video
from app.providers import ImageProvider, get_image_provider
from app.services import brand as brand_service
from app.services.jobs import mark_failed, mark_running, mark_succeeded
from app.services.media import save_upload
from app.services.template_render import _font, placeholder_hero
from app.storage import get_storage
from app.storage.base import StorageBackend

_ASPECTS = {"9:16": (1080, 1920), "4:5": (1080, 1350), "1:1": (1080, 1080), "16:9": (1920, 1080)}
FPS = 30
FADE = 0.6  # sahne geçiş süresi (sn)
ACCENT_DEFAULT = (226, 58, 46)
TEXTAREA_Y = 0.80  # metin bölgesi (yükseklik oranı)


def _dimensions(aspect: str) -> tuple[int, int]:
    return _ASPECTS.get(aspect, (1080, 1920))


def _accent(db: Session, project) -> tuple[int, int, int]:
    if project and project.brand_id:
        brand = db.get(Brand, project.brand_id)
        guideline = brand.guideline if brand else None
        colors = (guideline.colors if guideline else None) or []
        if colors:
            hex_value = str(colors[0].get("hex", "")).lstrip("#")
            if len(hex_value) == 6:
                return tuple(int(hex_value[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    return ACCENT_DEFAULT


# --- Görsel kareler ---


def _cover(image_bytes: bytes, width: int, height: int) -> Image.Image:
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    return ImageOps.fit(image, (width, height), method=Image.LANCZOS, centering=(0.5, 0.45))


def _scrim(canvas: Image.Image) -> Image.Image:
    width, height = canvas.size
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    for y in range(int(height * 0.5), height):
        t = (y - height * 0.5) / (height * 0.5)
        draw.line([(0, y), (width, y)], fill=int(175 * t))
    top = ImageDraw.Draw(mask)
    for y in range(0, int(height * 0.22)):
        t = 1 - y / (height * 0.22)
        top.line([(0, y), (width, y)], fill=int(90 * t))
    return Image.composite(Image.new("RGB", (width, height), (8, 10, 16)), canvas, mask)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = str(text).split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if not current or draw.textbbox((0, 0), trial, font=font)[2] <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _text_layer(text: str, width: int, height: int, accent: tuple[int, int, int]) -> bytes:
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    base_y = int(height * TEXTAREA_Y)
    if text:
        size = int(width * 0.072)
        font = _font(size, True, "display")
        lines = _wrap(draw, text, font, int(width * 0.82))
        line_h = int(size * 1.16)
        block_h = line_h * len(lines)
        start = base_y - block_h // 2
        # aksan çizgisi (metnin üstünde)
        bar_w = int(width * 0.16)
        bar_y = start - int(size * 0.7)
        draw.rectangle(
            [(width - bar_w) // 2, bar_y, (width + bar_w) // 2, bar_y + max(4, int(width * 0.006))],
            fill=accent + (255,),
        )
        for index, line in enumerate(lines):
            box = draw.textbbox((0, 0), line, font=font)
            x = (width - (box[2] - box[0])) // 2 - box[0]
            y = start + index * line_h
            draw.text((x + 3, y + 3), line, font=font, fill=(0, 0, 0, 180))
            draw.text((x, y), line, font=font, fill=(255, 255, 255, 255))
    buffer = io.BytesIO()
    layer.save(buffer, format="PNG")
    return buffer.getvalue()


def _outro_frame(
    logo_bytes: bytes | None, contact: str, width: int, height: int, accent: tuple[int, int, int]
) -> tuple[bytes, bytes]:
    base = Image.new("RGB", (width, height), (12, 15, 22))
    draw_base = ImageDraw.Draw(base)
    for y in range(height):
        t = y / height
        color = tuple(int(12 + (26 - 12) * t) for _ in range(3))
        draw_base.line([(0, y), (width, y)], fill=color)
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    if logo_bytes:
        logo = Image.open(io.BytesIO(logo_bytes)).convert("RGBA")
        target_h = int(height * 0.12)
        ratio = target_h / logo.height
        logo = logo.resize((int(logo.width * ratio), target_h))
        layer.paste(logo, ((width - logo.width) // 2, int(height * 0.34)), logo)
    if contact:
        font = _font(int(width * 0.05), True, "display")
        box = draw.textbbox((0, 0), contact, font=font)
        draw.text(
            ((width - (box[2] - box[0])) // 2 - box[0], int(height * 0.52)),
            contact, font=font, fill=(255, 255, 255, 255),
        )
    bar_w = int(width * 0.18)
    draw.rectangle(
        [(width - bar_w) // 2, int(height * 0.48), (width + bar_w) // 2, int(height * 0.48) + 5],
        fill=accent + (255,),
    )
    buffer = io.BytesIO()
    base.save(buffer, format="PNG")
    layer_buffer = io.BytesIO()
    layer.save(layer_buffer, format="PNG")
    return buffer.getvalue(), layer_buffer.getvalue()


def _run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        raise AppError(
            "FFmpeg hatası: " + result.stderr.decode("utf-8", "ignore")[-500:],
            status_code=500,
            code="ffmpeg_error",
        )


def _segment(
    base_path: Path, text_path: Path, duration: float, width: int, height: int,
    zoom_in: bool, out_path: Path,
) -> None:
    ffmpeg = get_settings().ffmpeg_path
    frames = max(1, int(duration * FPS))
    if zoom_in:
        zoom = "min(zoom+0.0016,1.28)"
    else:
        zoom = "if(lte(zoom,1.0),1.28,max(1.001,zoom-0.0016))"
    filter_complex = (
        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},"
        f"zoompan=z='{zoom}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"s={width}x{height}:fps={FPS},format=rgba[bg];"
        f"[1:v]format=rgba,fade=t=in:st=0:d={FADE}:alpha=1[tx];"
        f"[bg][tx]overlay=0:0:format=auto,format=yuv420p[v]"
    )
    _run([
        ffmpeg, "-y", "-i", str(base_path),
        "-loop", "1", "-t", f"{duration}", "-i", str(text_path),
        "-filter_complex", filter_complex, "-map", "[v]",
        "-t", f"{duration}", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
        "-pix_fmt", "yuv420p", str(out_path),
    ])


def _xfade(segments: list[Path], durations: list[float], out_path: Path) -> None:
    ffmpeg = get_settings().ffmpeg_path
    inputs: list[str] = []
    for segment in segments:
        inputs += ["-i", str(segment)]
    if len(segments) == 1:
        _run([ffmpeg, "-y", "-i", str(segments[0]), "-c:v", "libx264", "-preset", "veryfast",
              "-pix_fmt", "yuv420p", str(out_path)])
        return
    parts: list[str] = []
    prev = "0:v"
    offset = durations[0] - FADE
    for index in range(1, len(segments)):
        label = f"x{index}"
        parts.append(
            f"[{prev}][{index}:v]xfade=transition=fade:duration={FADE}:offset={offset:.3f}[{label}]"
        )
        prev = label
        offset += durations[index] - FADE
    filter_complex = ";".join(parts)
    _run([ffmpeg, "-y", *inputs, "-filter_complex", filter_complex, "-map", f"[{prev}]",
          "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(out_path)])


def render_motion(
    scenes: list[tuple[bytes, bytes, float, bool]], width: int, height: int,
    *, music: bytes | None = None,
) -> bytes:
    """(base_png, text_png, süre, zoom_in) listesinden MP4 üretir."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        segments: list[Path] = []
        durations: list[float] = []
        for index, (base_bytes, text_bytes, duration, zoom_in) in enumerate(scenes):
            base = work / f"base_{index}.png"
            text = work / f"text_{index}.png"
            base.write_bytes(base_bytes)
            text.write_bytes(text_bytes)
            segment = work / f"seg_{index}.mp4"
            _segment(base, text, duration, width, height, zoom_in, segment)
            segments.append(segment)
            durations.append(duration)

        combined = work / "combined.mp4"
        _xfade(segments, durations, combined)

        if music:
            music_path = work / "music.bin"
            music_path.write_bytes(music)
            out = work / "out.mp4"
            _run([
                get_settings().ffmpeg_path, "-y", "-i", str(combined), "-i", str(music_path),
                "-c:v", "copy", "-c:a", "aac", "-shortest", str(out),
            ])
            return out.read_bytes()
        return combined.read_bytes()


# --- İş yönetimi ---


def create_motion_job(
    db: Session, video: Video, generate_scenes: bool = False, music_media_id: uuid.UUID | None = None
) -> AIJob:
    job = AIJob(
        provider="ffmpeg",
        job_type="render",
        status="queued",
        progress=0,
        stage="Kuyruğa alındı",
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
        .order_by(MediaFile.created_at.desc())
        .limit(1)
    ).scalars().first()
    return storage.read(media.storage_key) if media else None


def run_motion_job(
    db: Session,
    job_id: uuid.UUID,
    *,
    provider: ImageProvider | None = None,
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

    project = None
    if video.project_id:
        from app.models.project import Project  # yerel import (döngüyü önler)

        project = db.get(Project, video.project_id)
    try:
        accent = _accent(db, project)
        hero = _project_hero(db, active_storage, video.project_id)
        music = None
        if params.get("music_media_id"):
            music_media = db.get(MediaFile, uuid.UUID(params["music_media_id"]))
            if music_media is not None:
                music = active_storage.read(music_media.storage_key)

        scenes: list[tuple[bytes, bytes, float, bool]] = []
        total = len(scene_specs)
        for index, scene in enumerate(scene_specs):
            mark_running(db, job, f"Sahne {index + 1}/{total} üretiliyor", 10 + int(70 * index / total))
            db.commit()
            image_bytes = None
            if generate_scenes:
                try:
                    result = provider.generate(scene["image_prompt"], width=width, height=height)
                    image_bytes = result.images[0] if result.images else None
                except ProviderNotConfigured:
                    image_bytes = None
            if image_bytes is None:
                image_bytes = hero or placeholder_hero(width, height)
            base = _scrim(_cover(image_bytes, width, height))
            base_buffer = io.BytesIO()
            base.save(base_buffer, format="PNG")
            text = _text_layer(scene.get("on_screen_text", ""), width, height, accent)
            scenes.append((
                base_buffer.getvalue(), text,
                float(scene.get("duration_seconds", 4)), index % 2 == 0,
            ))

        # Kapanış kartı (logo + rezervasyon)
        contact = ""
        if video.project_id:
            tour = db.execute(
                select(Tour).where(Tour.project_id == video.project_id)
                .order_by(Tour.created_at.desc()).limit(1)
            ).scalars().first()
            phone = ((tour.booking_info or {}) if tour else {}).get("phone")
            if phone:
                contact = f"Rezervasyon: {phone}"
        logo_bytes = None
        if project and project.brand_id:
            logo_id = brand_service.primary_logo_media_id(db, project.brand_id)
            if logo_id:
                logo_media = db.get(MediaFile, logo_id)
                if logo_media is not None:
                    logo_bytes = active_storage.read(logo_media.storage_key)
        outro_base, outro_text = _outro_frame(logo_bytes, contact, width, height, accent)
        scenes.append((outro_base, outro_text, 3.0, True))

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
        job.result = {
            "video_id": str(video.id), "media_id": str(media.id),
            "scenes": len(scenes), "width": width, "height": height,
        }
        mark_succeeded(job)
    except AppError as exc:
        mark_failed(job, exc.message)
    except Exception as exc:  # noqa: BLE001
        mark_failed(job, str(exc)[:500])

    db.commit()
    db.refresh(job)
    return job
