"""Tek tıkla kampanya üretimi (One-Click Campaign).

Bir kampanya + tur verisinden tek arka plan işiyle:
1) AI brief  2) AI hero görsel  3) seçilen formatlarda tasarımlar  4) paylaşım metni
üretir. Tüm adımlar `ai_jobs` ilerlemesine yazılır; tur gerçekleri korunur.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError, ValidationError
from app.models.job import AIJob
from app.models.media import MediaFile
from app.models.project import Campaign, Project, Tour
from app.models.template import Template
from app.providers import (
    ImageProvider,
    TextProvider,
    image_provider_from_settings,
    text_provider_from_settings,
)
from app.services import brand as brand_service
from app.services.brand_memory import brand_context as build_brand_context
from app.services import caption as caption_service
from app.services.audit import record_audit
from app.services.brief import generate_brief
from app.services.design import render_design
from app.services.jobs import mark_failed, mark_running, mark_succeeded
from app.services.media import save_upload
from app.services.tenant import default_tenant_id, provider_settings_for_project
from app.services.templates import FORMATS
from app.storage import get_storage
from app.storage.base import StorageBackend

_VALID_FORMATS = {item["id"] for item in FORMATS}


def create_one_click_job(
    db: Session,
    *,
    project: Project,
    campaign: Campaign,
    template_id: uuid.UUID | None,
    formats: list[str],
    generate_hero: bool,
) -> AIJob:
    clean = [f for f in formats if f in _VALID_FORMATS]
    if not clean:
        raise ValidationError("Geçerli bir çıktı formatı seçin.")
    job = AIJob(
        tenant_id=project.tenant_id or default_tenant_id(db),
        provider=get_settings().text_provider,
        job_type="campaign_run",
        status="queued",
        progress=0,
        stage="Kuyruğa alındı",
        project_id=project.id,
        params={
            "campaign_id": str(campaign.id),
            "project_id": str(project.id),
            "template_id": str(template_id) if template_id else None,
            "formats": clean,
            "generate_hero": generate_hero,
        },
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _default_template(db: Session, template_id: uuid.UUID | None) -> Template:
    if template_id:
        template = db.get(Template, template_id)
        if template is None:
            raise NotFoundError("Şablon bulunamadı.")
        return template
    template = db.execute(select(Template).order_by(Template.created_at.asc())).scalars().first()
    if template is None:
        raise NotFoundError("Şablon bulunamadı; önce /templates/seed çalıştırın.")
    return template


def _ascii_hint(value: str) -> str:
    text = str(value or "").strip()
    if text and len(text) <= 40 and all(ord(ch) < 128 for ch in text):
        return text
    return ""


def _hero_prompt(tour: Tour | None, campaign: Campaign) -> str:
    # Türkçe özel adlar görsel prompt'a GİRMEZ (SDXL/İngilizce). Yalnızca ASCII
    # destinasyon ipucu eklenir; yoksa jenerik İngilizce sahne kullanılır.
    hint = _ascii_hint(tour.destination if tour else "")
    scene = (
        "breathtaking cinematic travel photograph, golden hour light, wide landscape, "
        "highly detailed, professional tourism photography, no text, no watermark, "
        "no people close-up"
    )
    return f"{hint}, {scene}" if hint else scene


def run_one_click_job(
    db: Session,
    job_id: uuid.UUID,
    *,
    text_provider: TextProvider | None = None,
    image_provider: ImageProvider | None = None,
    storage: StorageBackend | None = None,
) -> AIJob:
    job = db.get(AIJob, job_id)
    if job is None:
        raise NotFoundError("İş bulunamadı.")

    params = job.params or {}
    campaign = db.get(Campaign, uuid.UUID(params["campaign_id"])) if params.get("campaign_id") else None
    project = db.get(Project, uuid.UUID(params["project_id"])) if params.get("project_id") else None
    if campaign is None or project is None:
        mark_failed(job, "Kampanya veya proje bulunamadı.")
        db.commit()
        return job

    tour = db.get(Tour, campaign.tour_id) if campaign.tour_id else None
    formats = params.get("formats") or ["portrait"]
    generate_hero = bool(params.get("generate_hero", True))
    active_storage = storage or get_storage()
    provider_cfg = provider_settings_for_project(db, project.id)

    media_ids: list[str] = []
    design_ids: list[str] = []

    try:
        # 1) Brief
        mark_running(db, job, "Kampanya brief'i oluşturuluyor", 10)
        db.commit()
        brief = generate_brief(
            text_provider or text_provider_from_settings(provider_cfg),
            campaign=campaign,
            tour=tour,
            brand_context=build_brand_context(db, project.brand_id),
        )
        campaign.brief = brief.model_dump(mode="json")
        campaign.status = "review"
        db.commit()

        # Logo (varsa)
        logo_bytes = None
        if project.brand_id:
            logo_id = brand_service.primary_logo_media_id(db, project.brand_id)
            if logo_id:
                logo_media = db.get(MediaFile, logo_id)
                if logo_media is not None:
                    logo_bytes = active_storage.read(logo_media.storage_key)

        template = _default_template(
            db, uuid.UUID(params["template_id"]) if params.get("template_id") else None
        )

        # 2) AI hero
        hero_bytes = None
        if generate_hero:
            mark_running(db, job, "AI hero fotoğrafı üretiliyor", 35)
            db.commit()
            provider = image_provider or image_provider_from_settings(provider_cfg)
            result = provider.generate(_hero_prompt(tour, campaign), width=1024, height=1024)
            if result.images:
                hero_bytes = result.images[0]
                record, _ = save_upload(
                    db, active_storage, data=hero_bytes, filename="hero.png",
                    content_type="image/png", origin="ai_generated",
                    project_id=project.id, source_provider=provider.name,
                )
                media_ids.append(str(record.id))

        # 3) Tasarımlar
        total = len(formats)
        for index, fmt in enumerate(formats):
            mark_running(db, job, f"Tasarım {index + 1}/{total} ({fmt})", 55 + int(30 * index / total))
            db.commit()
            design, media = render_design(
                db, active_storage, template=template, project=project, tour=tour,
                campaign_id=campaign.id, hero_bytes=hero_bytes, logo_bytes=logo_bytes,
                format_id=fmt,
            )
            design_ids.append(str(design.id))
            media_ids.append(str(media.id))

        # 4) Paylaşım metni
        mark_running(db, job, "Paylaşım metni hazırlanıyor", 92)
        db.commit()
        caption = caption_service.build_caption(tour, campaign)

        job.result = {
            "caption": caption,
            "design_ids": design_ids,
            "media_ids": media_ids,
            "formats": formats,
            "has_hero": hero_bytes is not None,
        }
        mark_succeeded(job)
        record_audit(
            db, action="campaign.one_click", entity_type="campaign",
            entity_id=campaign.id, detail={"formats": formats, "designs": len(design_ids)},
        )
    except AppError as exc:
        mark_failed(job, exc.message)
    except Exception as exc:  # noqa: BLE001
        mark_failed(job, str(exc)[:500])

    db.commit()
    db.refresh(job)
    return job
