"""Proje, tur ve kampanya iş mantığı (sürüm kaydı ile)."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models.project import Campaign, Project, Tour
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
)
from app.services.audit import record_audit
from app.services.tenant import default_tenant_id
from app.services.version import record_version


def _snapshot(model: type, entity) -> dict:
    return model.model_validate(entity).model_dump(mode="json")


# --- Proje ---


def create_project(db: Session, data: ProjectCreate) -> Project:
    project = Project(
        tenant_id=default_tenant_id(db),
        name=data.name,
        brand_id=data.brand_id,
        project_type=data.project_type,
        status=data.status,
        description=data.description,
    )
    db.add(project)
    db.flush()
    db.refresh(project)
    record_version(
        db,
        entity_type="project",
        entity_id=project.id,
        snapshot=_snapshot(ProjectRead, project),
        change_note="Proje oluşturuldu",
    )
    record_audit(db, action="project.create", entity_type="project", entity_id=project.id)
    db.commit()
    db.refresh(project)
    return project


def list_projects(db: Session, *, status: str | None = None) -> list[Project]:
    stmt = select(Project).order_by(Project.created_at.desc())
    if status:
        stmt = stmt.where(Project.status == status)
    return list(db.execute(stmt).scalars().all())


def get_project_or_404(db: Session, project_id: uuid.UUID) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise NotFoundError("Proje bulunamadı.")
    return project


def update_project(db: Session, project: Project, data: ProjectUpdate) -> Project:
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(project, field, value)
    db.flush()
    db.refresh(project)
    record_version(
        db,
        entity_type="project",
        entity_id=project.id,
        snapshot=_snapshot(ProjectRead, project),
        change_note="Proje güncellendi",
    )
    record_audit(
        db,
        action="project.update",
        entity_type="project",
        entity_id=project.id,
        detail={"fields": sorted(changes.keys())},
    )
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project: Project) -> None:
    record_audit(db, action="project.delete", entity_type="project", entity_id=project.id)
    db.delete(project)
    db.commit()


# --- Tur ---


def list_tours(db: Session, project: Project) -> list[Tour]:
    stmt = (
        select(Tour)
        .where(Tour.project_id == project.id)
        .order_by(Tour.created_at.desc())
    )
    return list(db.execute(stmt).scalars().all())


def get_tour_or_404(db: Session, project: Project, tour_id: uuid.UUID) -> Tour:
    tour = db.get(Tour, tour_id)
    if tour is None or tour.project_id != project.id:
        raise NotFoundError("Tur bulunamadı.")
    return tour


def create_tour(db: Session, project: Project, data: TourCreate) -> Tour:
    tour = Tour(project_id=project.id, **data.model_dump())
    db.add(tour)
    db.flush()
    db.refresh(tour)
    record_version(
        db,
        entity_type="tour",
        entity_id=tour.id,
        snapshot=_snapshot(TourRead, tour),
        change_note="Tur oluşturuldu",
    )
    record_audit(db, action="tour.create", entity_type="tour", entity_id=tour.id)
    db.commit()
    db.refresh(tour)
    return tour


def update_tour(db: Session, tour: Tour, data: TourUpdate) -> Tour:
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(tour, field, value)
    db.flush()
    db.refresh(tour)
    record_version(
        db,
        entity_type="tour",
        entity_id=tour.id,
        snapshot=_snapshot(TourRead, tour),
        change_note="Tur güncellendi",
    )
    record_audit(
        db,
        action="tour.update",
        entity_type="tour",
        entity_id=tour.id,
        detail={"fields": sorted(changes.keys())},
    )
    db.commit()
    db.refresh(tour)
    return tour


def delete_tour(db: Session, tour: Tour) -> None:
    record_audit(db, action="tour.delete", entity_type="tour", entity_id=tour.id)
    db.delete(tour)
    db.commit()


# --- Kampanya ---


def list_campaigns(db: Session, project: Project) -> list[Campaign]:
    stmt = (
        select(Campaign)
        .where(Campaign.project_id == project.id)
        .order_by(Campaign.created_at.desc())
    )
    return list(db.execute(stmt).scalars().all())


def get_campaign_or_404(
    db: Session, project: Project, campaign_id: uuid.UUID
) -> Campaign:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None or campaign.project_id != project.id:
        raise NotFoundError("Kampanya bulunamadı.")
    return campaign


def create_campaign(db: Session, project: Project, data: CampaignCreate) -> Campaign:
    campaign = Campaign(project_id=project.id, **data.model_dump())
    db.add(campaign)
    db.flush()
    db.refresh(campaign)
    record_version(
        db,
        entity_type="campaign",
        entity_id=campaign.id,
        snapshot=_snapshot(CampaignRead, campaign),
        change_note="Kampanya oluşturuldu",
    )
    record_audit(
        db, action="campaign.create", entity_type="campaign", entity_id=campaign.id
    )
    db.commit()
    db.refresh(campaign)
    return campaign


def update_campaign(
    db: Session, campaign: Campaign, data: CampaignUpdate
) -> Campaign:
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(campaign, field, value)
    db.flush()
    db.refresh(campaign)
    record_version(
        db,
        entity_type="campaign",
        entity_id=campaign.id,
        snapshot=_snapshot(CampaignRead, campaign),
        change_note="Kampanya güncellendi",
    )
    record_audit(
        db,
        action="campaign.update",
        entity_type="campaign",
        entity_id=campaign.id,
        detail={"fields": sorted(changes.keys())},
    )
    db.commit()
    db.refresh(campaign)
    return campaign


def delete_campaign(db: Session, campaign: Campaign) -> None:
    record_audit(
        db, action="campaign.delete", entity_type="campaign", entity_id=campaign.id
    )
    db.delete(campaign)
    db.commit()
