"""ComfyUI görsel üretim işi.

Üretilen görseller ``ai_generated`` origin'i ile ``media_files``'a kaydedilir;
orijinallerden ayrı tutulur. Metin görselin içine bastırılmaz (bkz. 2.4/2.5).
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.models.job import AIJob
from app.providers import ImageProvider, image_provider_from_settings
from app.services.audit import record_audit
from app.services.jobs import mark_failed, mark_running, mark_succeeded
from app.services.media import save_upload
from app.services.tenant import (
    default_tenant_id,
    provider_settings_for_project,
    tenant_id_for_project,
)
from app.storage import get_storage
from app.storage.base import StorageBackend

DEFAULT_WIDTH = 1024
DEFAULT_HEIGHT = 1024


def create_image_job(
    db: Session,
    *,
    project_id: uuid.UUID | None,
    prompt: str,
    negative_prompt: str | None = None,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    seed: int | None = None,
    count: int = 1,
) -> AIJob:
    settings = get_settings()
    job = AIJob(
        tenant_id=tenant_id_for_project(db, project_id) or default_tenant_id(db),
        provider="comfyui" if settings.comfyui_enabled else "disabled",
        job_type="image_gen",
        status="queued",
        progress=0,
        stage="Kuyruğa alındı",
        project_id=project_id,
        params={
            "prompt": prompt,
            "negative_prompt": negative_prompt,
            "width": width,
            "height": height,
            "seed": seed,
            "count": count,
        },
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def run_image_job(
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
    prompt = params.get("prompt")
    if not prompt:
        mark_failed(job, "Prompt bulunamadı.")
        db.commit()
        return job

    width = int(params.get("width", DEFAULT_WIDTH))
    height = int(params.get("height", DEFAULT_HEIGHT))
    count = max(1, int(params.get("count", 1)))
    negative = params.get("negative_prompt")
    seed = params.get("seed")

    try:
        active_provider = provider or image_provider_from_settings(
            provider_settings_for_project(db, job.project_id)
        )
        active_storage = storage or get_storage()

        media_ids: list[str] = []
        for index in range(count):
            mark_running(
                db, job, f"Görsel {index + 1}/{count} üretiliyor", 20 + int(60 * index / count)
            )
            db.commit()

            result = active_provider.generate(
                prompt,
                width=width,
                height=height,
                seed=seed,
                negative_prompt=negative,
            )
            for position, data in enumerate(result.images):
                record, _ = save_upload(
                    db,
                    active_storage,
                    data=data,
                    filename=f"ai_{job.id}_{index}_{position}.png",
                    content_type="image/png",
                    origin="ai_generated",
                    project_id=job.project_id,
                    source_provider=active_provider.name,
                )
                media_ids.append(str(record.id))

        job.result = {
            "media_ids": media_ids,
            "prompt": prompt,
            "width": width,
            "height": height,
        }
        mark_succeeded(job)
        record_audit(
            db,
            action="image.generate",
            entity_type="ai_job",
            entity_id=job.id,
            detail={"count": len(media_ids)},
        )
    except AppError as exc:
        mark_failed(job, exc.message)
    except Exception as exc:  # noqa: BLE001 - iş durumuna yaz
        mark_failed(job, str(exc)[:500])

    db.commit()
    db.refresh(job)
    return job
