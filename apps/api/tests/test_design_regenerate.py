"""Tasarım 'yeniden üret' (regenerate) testi."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.schemas.brand import BrandCreate
from app.schemas.project import ProjectCreate, TourCreate
from app.services import brand as brand_service
from app.services import project as project_service
from app.services import templates as template_service
from app.services.design import regenerate_design, render_design
from app.storage.local import LocalStorage


def test_regenerate_design_creates_new_record(session: Session, tmp_path: Path) -> None:
    template_service.ensure_default_templates(session)
    brand = brand_service.create_brand(session, BrandCreate(name="Regen Brand"))
    project = project_service.create_project(
        session, ProjectCreate(name="Regen Proj", project_type="campaign", brand_id=brand.id)
    )
    tour = project_service.create_tour(
        session, project, TourCreate(name="Regen Tur", destination="Kars")
    )
    template = template_service.list_templates(session)[0]
    storage = LocalStorage(tmp_path)

    design, _ = render_design(
        session, storage, template=template, project=project, tour=tour, format_id="portrait"
    )
    new_design, _media = regenerate_design(session, storage, design)

    assert new_design.id != design.id
    assert new_design.project_id == project.id
    assert (new_design.format or {}).get("width") == 1080
    assert (new_design.format or {}).get("height") == 1350
