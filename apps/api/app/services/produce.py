"""Manuel üretim servisi: tur şablonu + ek prompt → tasarım (+ AI görsel).

Akış insan tarafından tetiklenir; hiçbir şey otomatik sürmez. Ek prompt içeriğin
amacını (vurgu, mevsim, kampanya) anlatır; AI görsel istenirse ComfyUI ile tur
destinasyonu + ek prompt'tan HERO üretilir (insan yasağı sağlayıcıda zorunlu).
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.models.design import Design
from app.models.project import Project, Tour
from app.models.template import Template
from app.services import imagegen
from app.services import templates as template_service
from app.services.design import render_design
from app.services.qc import evaluate_design
from app.storage import get_storage


def _default_template(db: Session, project: Project, template_id: uuid.UUID | None) -> Template:
    if template_id:
        template = db.get(Template, template_id)
        if template is None:
            raise NotFoundError("Şablon bulunamadı.")
        return template
    rows = template_service.list_templates(db)
    if not rows:
        raise NotFoundError("Şablon yok; önce şablon tohumlaması yapın.")
    return rows[0]


def _hero_prompt(tour: Tour | None, extra_prompt: str | None) -> str:
    parts: list[str] = []
    if tour is not None and tour.destination:
        parts.append(f"{tour.destination}, Turkey — scenic tourism landscape photograph")
    if extra_prompt:
        parts.append(extra_prompt)
    if not parts:
        parts.append("Turkey tourism landscape photograph, golden hour")
    return ", ".join(parts)


def produce(
    db: Session,
    *,
    project_id: uuid.UUID,
    tour_id: uuid.UUID | None = None,
    template_id: uuid.UUID | None = None,
    format_id: str | None = None,
    extra_prompt: str | None = None,
    generate_hero: bool = True,
    kind: str = "post",
    submit_for_approval: bool = True,
) -> dict:
    """Manuel üretim: (opsiyonel AI hero) + şablon render → onaya gönder."""
    project = db.get(Project, project_id)
    if project is None:
        raise NotFoundError("Proje bulunamadı.")
    tour = db.get(Tour, tour_id) if tour_id else None
    storage = get_storage()

    hero_bytes: bytes | None = None
    hero_media_id: uuid.UUID | None = None
    if generate_hero:
        job = imagegen.create_image_job(
            db, project_id=project_id, prompt=_hero_prompt(tour, extra_prompt), count=1
        )
        imagegen.run_image_job(db, job.id)
        media_ids = (job.result or {}).get("media_ids") or []
        if media_ids:
            from app.models.media import MediaFile

            media = db.get(MediaFile, uuid.UUID(str(media_ids[0])))
            hero_bytes = storage.read(media.storage_key) if media else None
            hero_media_id = uuid.UUID(str(media_ids[0]))
        else:
            raise AppError(
                f"AI görsel üretilemedi ({job.stage or job.status}).",
                status_code=502, code="hero_failed",
            )

    template = _default_template(db, project, template_id)

    from app.services import brand as brand_service
    from app.models.media import MediaFile

    logo_bytes = None
    if project.brand_id:
        logo_id = brand_service.primary_logo_media_id(db, project.brand_id)
        if logo_id:
            logo_media = db.get(MediaFile, logo_id)
            logo_bytes = storage.read(logo_media.storage_key) if logo_media else None

    design, media = render_design(
        db, storage,
        template=template, project=project, tour=tour,
        hero_bytes=hero_bytes, logo_bytes=logo_bytes,
        format_id=format_id or "portrait",
        overrides={"note": extra_prompt} if extra_prompt else None,
    )

    approval_id: uuid.UUID | None = None
    if submit_for_approval:
        from app.services.approval import submit_for_approval as _submit

        approval = _submit(db, subject_type="design", subject_id=design.id)
        approval_id = approval.id
    report = evaluate_design(db, design)

    return {
        "design_id": design.id,
        "media_id": media.id,
        "approval_id": approval_id,
        "hero_media_id": hero_media_id,
        "qc": report.status,
    }
