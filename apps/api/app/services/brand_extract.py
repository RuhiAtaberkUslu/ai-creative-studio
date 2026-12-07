"""Marka kimliği çıkarımı — kullanıcının yüklediği referans tasarımlardan.

Akış:
1. Her görselden **baskın renk paleti** ve boyut (deterministik, PIL).
2. Her görsel için **görü modeli** kısa betim üretir (varsa).
3. Metin modeli bu gözlemlerden **Türkçe marka kimliği taslağı** sentezler.
4. Taslak markaya uygulanır (rehber renkleri + ses profili `draft`).

Uydurma yok: yalnızca yüklenen görsellerden çıkarım yapar.
"""

from __future__ import annotations

import io
import uuid

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError, ProviderNotConfigured
from app.models.brand import Brand, BrandGuideline
from app.models.job import AIJob
from app.models.media import MediaFile
from app.providers import TextProvider, VisionProvider, get_text_provider, get_vision_provider
from app.services import brand_memory as memory
from app.services.brief import extract_json
from app.services.jobs import mark_failed, mark_running, mark_succeeded
from app.storage import get_storage
from app.storage.base import StorageBackend


def _palette(data: bytes, n: int = 6) -> list[str]:
    try:
        image = Image.open(io.BytesIO(data)).convert("RGB").resize((160, 160))
    except Exception:  # noqa: BLE001 - bozuk görsel
        return []
    quant = image.quantize(colors=n, method=Image.MEDIANCUT)
    palette = quant.getpalette() or []
    colors = []
    for _count, index in sorted(quant.getcolors() or [], reverse=True)[:n]:
        r, g, b = palette[index * 3 : index * 3 + 3]
        colors.append("#%02X%02X%02X" % (r, g, b))
    return colors


def _top_palette(all_colors: list[str], n: int = 6) -> list[str]:
    counts: dict[str, int] = {}
    for color in all_colors:
        counts[color] = counts.get(color, 0) + 1
    return [c for c, _ in sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:n]]


def _vivid_score(hex_color: str) -> float:
    try:
        r = int(hex_color[1:3], 16)
        g = int(hex_color[3:5], 16)
        b = int(hex_color[5:7], 16)
    except (ValueError, IndexError):
        return 0.0
    mx, mn = max(r, g, b), min(r, g, b)
    saturation = 0.0 if mx == 0 else (mx - mn) / mx
    return saturation * (mx / 255)


def _vivid_first(colors: list[str]) -> list[str]:
    """En canlı rengi başa alır (aksan rengi = palet[0])."""
    return sorted(colors, key=_vivid_score, reverse=True)


def _build_prompt(brand_name: str, observations: list[dict], palette: list[str]) -> tuple[str, str]:
    system = (
        "Sen bir marka stratejistisin. YALNIZCA verilen gözlemleri kullan; uydurma. "
        "Yanıtı SADECE geçerli JSON olarak ver."
    )
    lines = []
    for i, obs in enumerate(observations, start=1):
        desc = obs.get("description") or "(görü betimi yok)"
        colors = ", ".join(obs.get("colors") or []) or "-"
        lines.append(f"- Görsel {i}: {desc} | renkler: {colors} | boyut: {obs.get('size')}")
    example = '{"tone":"...","summary":"...","do_list":["..."],"dont_list":["..."],"palette":["#RRGGBB"]}'
    user = (
        f"İşletme: {brand_name}\n\n"
        "Yüklenen referans tasarımların gözlemleri:\n" + "\n".join(lines) + "\n\n"
        f"Baskın renk paleti: {', '.join(palette) or '-'}\n\n"
        "Bu gözlemlerden marka kimliğini çıkar. Kısa, Türkçe.\n"
        f"ÇIKTI (tek JSON): {example}"
    )
    return system, user


def analyze_references(
    db: Session,
    *,
    brand_id: uuid.UUID,
    media_ids: list[uuid.UUID],
    text_provider: TextProvider | None = None,
    vision_provider: VisionProvider | None = None,
    storage: StorageBackend | None = None,
) -> dict:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise NotFoundError("Marka bulunamadı.")
    storage = storage or get_storage()
    vision = vision_provider or get_vision_provider()

    observations: list[dict] = []
    all_colors: list[str] = []
    for media_id in media_ids:
        media = db.get(MediaFile, media_id)
        if media is None or media.category != "image":
            continue
        try:
            data = storage.read(media.storage_key)
        except Exception:  # noqa: BLE001
            continue
        colors = _palette(data)
        all_colors.extend(colors)
        desc = None
        try:
            desc = vision.describe(data)
        except ProviderNotConfigured:
            desc = None
        except Exception:  # noqa: BLE001 - görü hatası çıkarımı durdurmasın
            desc = None
        observations.append({
            "description": desc,
            "colors": colors,
            "size": f"{media.width}x{media.height}" if media.width else "-",
        })

    palette = _top_palette(all_colors)
    if not observations:
        raise NotFoundError("Analiz edilecek görsel bulunamadı.")

    provider = text_provider or get_text_provider()
    system, user = _build_prompt(brand.name, observations, palette)
    result = provider.generate(user, system=system, temperature=0.4, json_format=True)
    identity = extract_json(result.text)

    # Uygula: rehber renkleri (aksan = en canlı renk başta) + ses profili (draft).
    final_palette = _vivid_first(identity.get("palette") or palette)
    guideline = db.execute(
        select(BrandGuideline).where(BrandGuideline.brand_id == brand_id)
    ).scalars().first()
    if guideline is None:
        guideline = BrandGuideline(brand_id=brand_id)
        db.add(guideline)
    guideline.colors = [
        {"name": f"Renk {i + 1}", "hex": str(c)}
        for i, c in enumerate(final_palette)
        if c
    ]
    db.commit()

    memory.update_voice_profile(
        db,
        brand_id,
        tone=identity.get("tone"),
        summary=identity.get("summary"),
        do_list=identity.get("do_list") or [],
        dont_list=identity.get("dont_list") or [],
        status="draft",
    )

    return {
        "tone": identity.get("tone"),
        "summary": identity.get("summary"),
        "do_list": identity.get("do_list") or [],
        "dont_list": identity.get("dont_list") or [],
        "palette": final_palette,
        "images": len(observations),
        "vision_used": any(o.get("description") for o in observations),
    }


# --- İş yönetimi ---


def create_brand_extract_job(
    db: Session, *, brand_id: uuid.UUID, media_ids: list[uuid.UUID]
) -> AIJob:
    brand = db.get(Brand, brand_id)
    settings = get_settings()
    job = AIJob(
        tenant_id=brand.tenant_id if brand else None,
        provider=settings.ollama_vision_model or settings.text_provider,
        job_type="brand_extract",
        status="queued",
        progress=0,
        stage="Kuyruğa alındı",
        params={
            "brand_id": str(brand_id),
            "media_ids": [str(m) for m in media_ids],
        },
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def run_brand_extract_job(
    db: Session,
    job_id: uuid.UUID,
    *,
    text_provider: TextProvider | None = None,
    vision_provider: VisionProvider | None = None,
    storage: StorageBackend | None = None,
) -> AIJob:
    job = db.get(AIJob, job_id)
    if job is None:
        raise NotFoundError("İş bulunamadı.")
    params = job.params or {}
    brand_id = uuid.UUID(params["brand_id"])
    media_ids = [uuid.UUID(m) for m in params.get("media_ids", [])]
    try:
        mark_running(db, job, "Referanslar inceleniyor", 25)
        db.commit()
        identity = analyze_references(
            db, brand_id=brand_id, media_ids=media_ids,
            text_provider=text_provider, vision_provider=vision_provider, storage=storage,
        )
        job.result = identity
        mark_succeeded(job)
    except AppError as exc:
        mark_failed(job, exc.message)
    except Exception as exc:  # noqa: BLE001
        mark_failed(job, str(exc)[:500])
    db.commit()
    db.refresh(job)
    return job
