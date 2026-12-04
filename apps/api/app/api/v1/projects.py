"""Proje, tur, kampanya ve sürüm API endpoint'leri."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.media import MediaFile
from app.models.project import Tour
from app.models.video import Video
from app.schemas.design import DesignRead, DesignRenderRequest
from app.schemas.image import ImageGenerateRequest
from app.schemas.job import JobCreated
from app.schemas.oneclick import OneClickRequest
from app.schemas.video import StoryboardRequest, VideoRead
from app.schemas.project import (
    CampaignCreate,
    CampaignRead,
    CampaignUpdate,
    ProjectCreate,
    ProjectRead,
    ProjectUpdate,
    TourCreate,
    TourRead,
    TourUpdate,
    VersionRead,
)
from app.services import brand as brand_service
from app.services import brief as brief_service
from app.services import caption as caption_service
from app.services import design as design_service
from app.services import imagegen as imagegen_service
from app.services import oneclick as oneclick_service
from app.services import project as project_service
from app.services import storyboard as storyboard_service
from app.services import templates as template_service
from app.services import version as version_service
from app.storage import get_storage
from app.storage.base import StorageBackend
from app.tasks.brief import generate_brief_task
from app.tasks.imagegen import generate_image_task
from app.tasks.oneclick import run_campaign_task
from app.tasks.storyboard import run_storyboard_task

router = APIRouter(prefix="/projects", tags=["projects"])


# --- Proje ---


@router.get("", response_model=list[ProjectRead])
def list_projects(
    status: str | None = Query(None), db: Session = Depends(get_db)
) -> list[ProjectRead]:
    return [
        ProjectRead.model_validate(p)
        for p in project_service.list_projects(db, status=status)
    ]


@router.post("", response_model=ProjectRead, status_code=201)
def create_project(
    data: ProjectCreate, db: Session = Depends(get_db)
) -> ProjectRead:
    return ProjectRead.model_validate(project_service.create_project(db, data))


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: uuid.UUID, db: Session = Depends(get_db)) -> ProjectRead:
    return ProjectRead.model_validate(
        project_service.get_project_or_404(db, project_id)
    )


@router.patch("/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: uuid.UUID, data: ProjectUpdate, db: Session = Depends(get_db)
) -> ProjectRead:
    project = project_service.get_project_or_404(db, project_id)
    return ProjectRead.model_validate(
        project_service.update_project(db, project, data)
    )


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    project = project_service.get_project_or_404(db, project_id)
    project_service.delete_project(db, project)
    return Response(status_code=204)


@router.get("/{project_id}/versions", response_model=list[VersionRead])
def list_project_versions(
    project_id: uuid.UUID, db: Session = Depends(get_db)
) -> list[VersionRead]:
    project = project_service.get_project_or_404(db, project_id)
    return [
        VersionRead.model_validate(v)
        for v in version_service.list_versions(db, "project", project.id)
    ]


# --- Tur ---


@router.get("/{project_id}/tours", response_model=list[TourRead])
def list_tours(project_id: uuid.UUID, db: Session = Depends(get_db)) -> list[TourRead]:
    project = project_service.get_project_or_404(db, project_id)
    return [TourRead.model_validate(t) for t in project_service.list_tours(db, project)]


@router.post("/{project_id}/tours", response_model=TourRead, status_code=201)
def create_tour(
    project_id: uuid.UUID, data: TourCreate, db: Session = Depends(get_db)
) -> TourRead:
    project = project_service.get_project_or_404(db, project_id)
    return TourRead.model_validate(project_service.create_tour(db, project, data))


@router.get("/{project_id}/tours/{tour_id}", response_model=TourRead)
def get_tour(
    project_id: uuid.UUID, tour_id: uuid.UUID, db: Session = Depends(get_db)
) -> TourRead:
    project = project_service.get_project_or_404(db, project_id)
    return TourRead.model_validate(project_service.get_tour_or_404(db, project, tour_id))


@router.patch("/{project_id}/tours/{tour_id}", response_model=TourRead)
def update_tour(
    project_id: uuid.UUID,
    tour_id: uuid.UUID,
    data: TourUpdate,
    db: Session = Depends(get_db),
) -> TourRead:
    project = project_service.get_project_or_404(db, project_id)
    tour = project_service.get_tour_or_404(db, project, tour_id)
    return TourRead.model_validate(project_service.update_tour(db, tour, data))


@router.delete("/{project_id}/tours/{tour_id}", status_code=204)
def delete_tour(
    project_id: uuid.UUID, tour_id: uuid.UUID, db: Session = Depends(get_db)
) -> Response:
    project = project_service.get_project_or_404(db, project_id)
    tour = project_service.get_tour_or_404(db, project, tour_id)
    project_service.delete_tour(db, tour)
    return Response(status_code=204)


@router.get("/{project_id}/tours/{tour_id}/versions", response_model=list[VersionRead])
def list_tour_versions(
    project_id: uuid.UUID, tour_id: uuid.UUID, db: Session = Depends(get_db)
) -> list[VersionRead]:
    project = project_service.get_project_or_404(db, project_id)
    tour = project_service.get_tour_or_404(db, project, tour_id)
    return [
        VersionRead.model_validate(v)
        for v in version_service.list_versions(db, "tour", tour.id)
    ]


# --- Kampanya ---


@router.get("/{project_id}/campaigns", response_model=list[CampaignRead])
def list_campaigns(
    project_id: uuid.UUID, db: Session = Depends(get_db)
) -> list[CampaignRead]:
    project = project_service.get_project_or_404(db, project_id)
    return [
        CampaignRead.model_validate(c)
        for c in project_service.list_campaigns(db, project)
    ]


@router.post("/{project_id}/campaigns", response_model=CampaignRead, status_code=201)
def create_campaign(
    project_id: uuid.UUID, data: CampaignCreate, db: Session = Depends(get_db)
) -> CampaignRead:
    project = project_service.get_project_or_404(db, project_id)
    return CampaignRead.model_validate(
        project_service.create_campaign(db, project, data)
    )


@router.patch(
    "/{project_id}/campaigns/{campaign_id}", response_model=CampaignRead
)
def update_campaign(
    project_id: uuid.UUID,
    campaign_id: uuid.UUID,
    data: CampaignUpdate,
    db: Session = Depends(get_db),
) -> CampaignRead:
    project = project_service.get_project_or_404(db, project_id)
    campaign = project_service.get_campaign_or_404(db, project, campaign_id)
    return CampaignRead.model_validate(
        project_service.update_campaign(db, campaign, data)
    )


@router.delete("/{project_id}/campaigns/{campaign_id}", status_code=204)
def delete_campaign(
    project_id: uuid.UUID, campaign_id: uuid.UUID, db: Session = Depends(get_db)
) -> Response:
    project = project_service.get_project_or_404(db, project_id)
    campaign = project_service.get_campaign_or_404(db, project, campaign_id)
    project_service.delete_campaign(db, campaign)
    return Response(status_code=204)


# --- Kampanya brief'i ---


@router.post(
    "/{project_id}/campaigns/{campaign_id}/brief",
    response_model=JobCreated,
    status_code=202,
)
def generate_campaign_brief(
    project_id: uuid.UUID, campaign_id: uuid.UUID, db: Session = Depends(get_db)
) -> JobCreated:
    project = project_service.get_project_or_404(db, project_id)
    campaign = project_service.get_campaign_or_404(db, project, campaign_id)
    job = brief_service.create_brief_job(db, campaign)
    generate_brief_task.delay(str(job.id))
    return JobCreated(job_id=job.id, status=job.status)


@router.get("/{project_id}/campaigns/{campaign_id}/brief", response_model=dict)
def get_campaign_brief(
    project_id: uuid.UUID, campaign_id: uuid.UUID, db: Session = Depends(get_db)
) -> dict:
    project = project_service.get_project_or_404(db, project_id)
    campaign = project_service.get_campaign_or_404(db, project, campaign_id)
    return campaign.brief or {}


@router.get("/{project_id}/campaigns/{campaign_id}/caption", response_model=dict)
def get_campaign_caption(
    project_id: uuid.UUID, campaign_id: uuid.UUID, db: Session = Depends(get_db)
) -> dict:
    project = project_service.get_project_or_404(db, project_id)
    campaign = project_service.get_campaign_or_404(db, project, campaign_id)
    tour = db.get(Tour, campaign.tour_id) if campaign.tour_id else None
    return {"caption": caption_service.build_caption(tour, campaign)}


# --- Tek tıkla kampanya ---


@router.post(
    "/{project_id}/campaigns/{campaign_id}/one-click",
    response_model=JobCreated,
    status_code=202,
)
def one_click_campaign(
    project_id: uuid.UUID,
    campaign_id: uuid.UUID,
    data: OneClickRequest,
    db: Session = Depends(get_db),
) -> JobCreated:
    project = project_service.get_project_or_404(db, project_id)
    campaign = project_service.get_campaign_or_404(db, project, campaign_id)
    job = oneclick_service.create_one_click_job(
        db,
        project=project,
        campaign=campaign,
        template_id=data.template_id,
        formats=data.formats,
        generate_hero=data.generate_hero,
    )
    run_campaign_task.delay(str(job.id))
    return JobCreated(job_id=job.id, status=job.status)


# --- Motion Studio (storyboard + videolar) ---


@router.post("/{project_id}/videos/storyboard", response_model=JobCreated, status_code=202)
def create_storyboard(
    project_id: uuid.UUID, data: StoryboardRequest, db: Session = Depends(get_db)
) -> JobCreated:
    project = project_service.get_project_or_404(db, project_id)
    campaign = (
        project_service.get_campaign_or_404(db, project, data.campaign_id)
        if data.campaign_id
        else None
    )
    tour = None
    if data.tour_id:
        tour = project_service.get_tour_or_404(db, project, data.tour_id)
    elif campaign is not None and campaign.tour_id:
        tour = db.get(Tour, campaign.tour_id)
    job = storyboard_service.create_storyboard_job(
        db, project=project, campaign=campaign, tour=tour
    )
    run_storyboard_task.delay(str(job.id))
    return JobCreated(job_id=job.id, status=job.status)


@router.get("/{project_id}/videos", response_model=list[VideoRead])
def list_project_videos(
    project_id: uuid.UUID, db: Session = Depends(get_db)
) -> list[VideoRead]:
    project = project_service.get_project_or_404(db, project_id)
    rows = (
        db.execute(
            select(Video)
            .where(Video.project_id == project.id)
            .order_by(Video.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [VideoRead.model_validate(v) for v in rows]


# --- Görsel üretimi ---


@router.post("/{project_id}/images/generate", response_model=JobCreated, status_code=202)
def generate_images(
    project_id: uuid.UUID,
    data: ImageGenerateRequest,
    db: Session = Depends(get_db),
) -> JobCreated:
    project = project_service.get_project_or_404(db, project_id)
    job = imagegen_service.create_image_job(
        db,
        project_id=project.id,
        prompt=data.prompt,
        negative_prompt=data.negative_prompt,
        width=data.width,
        height=data.height,
        seed=data.seed,
        count=data.count,
    )
    generate_image_task.delay(str(job.id))
    return JobCreated(job_id=job.id, status=job.status)


# --- Tasarım (şablon) render ---


@router.post("/{project_id}/designs/render", response_model=DesignRead, status_code=201)
def render_design(
    project_id: uuid.UUID,
    data: DesignRenderRequest,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> DesignRead:
    project = project_service.get_project_or_404(db, project_id)
    template = template_service.get_template_or_404(db, data.template_id)
    tour = (
        project_service.get_tour_or_404(db, project, data.tour_id)
        if data.tour_id
        else None
    )

    hero_bytes = None
    if data.hero_media_id:
        media = db.get(MediaFile, data.hero_media_id)
        if media is not None:
            hero_bytes = storage.read(media.storage_key)

    logo_bytes = None
    if project.brand_id:
        logo_media_id = brand_service.primary_logo_media_id(db, project.brand_id)
        if logo_media_id:
            logo_media = db.get(MediaFile, logo_media_id)
            if logo_media is not None:
                logo_bytes = storage.read(logo_media.storage_key)

    design, _media = design_service.render_design(
        db,
        storage,
        template=template,
        project=project,
        tour=tour,
        campaign_id=data.campaign_id,
        hero_bytes=hero_bytes,
        logo_bytes=logo_bytes,
        overrides=data.overrides,
        palette=data.palette,
        format_id=data.format_id,
    )
    return DesignRead.model_validate(design)
