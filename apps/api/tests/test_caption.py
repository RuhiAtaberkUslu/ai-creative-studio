"""Paylaşım metni (caption) testleri."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.schemas.project import CampaignCreate, ProjectCreate, TourCreate
from app.services import caption as caption_service
from app.services import project as project_service


def _tour_with_campaign(session: Session):
    project = project_service.create_project(
        session, ProjectCreate(name="P", project_type="campaign")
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
            inclusions=["1 Gece Konaklama", "Ulaşım"],
            exclusions=["Öğle yemekleri"],
            transport={"note": "Tren yolculuğu yataklı değildir"},
            booking_info={
                "phone": "0850 303 01 60",
                "whatsapp": "0532 490 16 16",
                "departure_dates": ["2027-01-09", "2027-01-23"],
            },
        ),
    )
    campaign = project_service.create_campaign(
        session, project, CampaignCreate(name="Kış", tour_id=tour.id)
    )
    return tour, campaign


def test_build_caption_uses_tour_facts(session: Session) -> None:
    tour, campaign = _tour_with_campaign(session)
    text = caption_service.build_caption(tour, campaign)

    assert "7.750" in text            # fiyat tur verisinden
    assert "09 OCAK" in text          # çıkış tarihi
    assert "FİYATA DAHİL OLANLAR" in text
    assert "DAHİL OLMAYANLAR" in text
    assert "0850 303 01 60" in text   # iletişim
    assert "yataklı değildir" in text  # not


def test_caption_endpoint(client: TestClient) -> None:
    project_id = client.post(
        "/api/v1/projects", json={"name": "P", "project_type": "campaign"}
    ).json()["id"]
    tour_id = client.post(
        f"/api/v1/projects/{project_id}/tours",
        json={"name": "Ege Turu", "price": "4999.00", "currency": "TRY"},
    ).json()["id"]
    campaign_id = client.post(
        f"/api/v1/projects/{project_id}/campaigns",
        json={"name": "Yaz", "tour_id": tour_id},
    ).json()["id"]

    response = client.get(
        f"/api/v1/projects/{project_id}/campaigns/{campaign_id}/caption"
    )
    assert response.status_code == 200
    assert "4.999" in response.json()["caption"]
