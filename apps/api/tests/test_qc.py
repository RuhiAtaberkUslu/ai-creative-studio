"""Quality Control testleri."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from _helpers import make_png
from app.schemas.brand import BrandCreate
from app.schemas.project import CampaignCreate, ProjectCreate, TourCreate
from app.services import brand as brand_service
from app.services import design as design_service
from app.services import project as project_service
from app.services import qc as qc_service
from app.services import templates as template_service
from app.storage.local import LocalStorage


def _setup_design(session: Session, tmp_path):
    template_service.ensure_default_templates(session)
    template = next(
        t for t in template_service.list_templates(session) if t.name == "Erova Kırmızı"
    )

    brand = brand_service.create_brand(session, BrandCreate(name="Erova"))
    logo = make_png((400, 200))
    brand_service.add_brand_asset(
        session, LocalStorage(tmp_path), brand=brand, data=logo,
        filename="logo.png", content_type="image/png", kind="logo", is_primary=True,
    )

    project = project_service.create_project(
        session, ProjectCreate(name="P", brand_id=brand.id, project_type="campaign")
    )
    tour = project_service.create_tour(
        session,
        project,
        TourCreate(
            name="Kars-Erzurum Doğu Ekspresi",
            destination="Kars / Erzurum",
            duration_days=2,
            price="7750.00",
            currency="TRY",
            booking_info={
                "phone": "0850 303 01 60",
                "whatsapp": "0532 490 16 16",
                "departure_dates": ["2027-01-09", "2027-01-23", "2027-02-06"],
            },
        ),
    )
    campaign = project_service.create_campaign(
        session, project, CampaignCreate(name="Kış", tour_id=tour.id)
    )

    design, _ = design_service.render_design(
        session,
        LocalStorage(tmp_path),
        template=template,
        project=project,
        tour=tour,
        campaign_id=campaign.id,
        hero_bytes=make_png((1080, 1080)),
        logo_bytes=logo,
    )
    return design


def test_qc_passes_for_complete_design(session: Session, tmp_path) -> None:
    design = _setup_design(session, tmp_path)
    report = qc_service.evaluate_design(session, design)
    by_id = {check.id: check for check in report.checks}

    assert report.failed == 0
    assert by_id["hero"].status == "pass"
    assert by_id["logo"].status == "pass"
    assert by_id["title"].status == "pass"
    assert by_id["price"].status == "pass"
    assert by_id["dates"].status == "pass"
    assert by_id["dimensions"].status == "pass"
    assert by_id["turkish"].status == "pass"


def test_qc_flags_placeholder_hero(session: Session, tmp_path) -> None:
    template_service.ensure_default_templates(session)
    template = template_service.list_templates(session)[0]
    project = project_service.create_project(
        session, ProjectCreate(name="P2", project_type="single")
    )
    tour = project_service.create_tour(
        session, project, TourCreate(name="Tur", destination="Ege")
    )
    design, _ = design_service.render_design(
        session, LocalStorage(tmp_path), template=template, project=project, tour=tour
    )
    report = qc_service.evaluate_design(session, design)
    by_id = {check.id: check for check in report.checks}
    assert by_id["hero"].status == "warn"
    assert by_id["hero"].suggestion


def test_design_qc_endpoint(client: TestClient) -> None:
    client.post("/api/v1/templates/seed")
    template_id = client.get("/api/v1/templates").json()[0]["id"]
    project_id = client.post(
        "/api/v1/projects", json={"name": "P", "project_type": "single"}
    ).json()["id"]
    design = client.post(
        f"/api/v1/projects/{project_id}/designs/render",
        json={"template_id": template_id},
    ).json()

    response = client.get(f"/api/v1/designs/{design['id']}/qc")
    assert response.status_code == 200
    body = response.json()
    assert body["design_id"] == design["id"]
    assert len(body["checks"]) >= 8
