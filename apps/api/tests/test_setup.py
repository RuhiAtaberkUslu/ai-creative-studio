"""Faz 1 / P7 testleri: kurulum sihirbazı + Erova seed."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.schemas.brand import BrandCreate
from app.services import brand as brand_service
from app.services import brand_memory as memory
from app.services import onboarding
from app.services import seed as seed_service


def test_create_business_creates_brand_and_draft_profile(session: Session) -> None:
    brand = onboarding.create_business(
        session, name="Acente Test", website="acente.com", instagram="@acente"
    )
    assert brand.slug == "acente-test"
    assert brand.meta.get("website") == "acente.com"
    profile = memory.get_voice_profile(session, brand.id)
    assert profile is not None
    assert profile.status == "draft"


def test_create_business_idempotent(session: Session) -> None:
    first = onboarding.create_business(session, name="Tekrar Ltd")
    second = onboarding.create_business(session, name="Tekrar Ltd", website="tekrar.com")
    assert first.id == second.id
    assert second.meta.get("website") == "tekrar.com"


def test_erova_seed_applies_and_is_idempotent(session: Session) -> None:
    brand = brand_service.create_brand(
        session, BrandCreate(name="Erova Travel", slug="erova-travel")
    )
    result = seed_service.ensure_brand_seed(session, brand)
    assert result["voice_applied"] is True
    assert result["memory_added"] >= 1

    profile = memory.get_voice_profile(session, brand.id)
    assert profile.status == "approved"
    assert "afiş" in (profile.summary or "")

    again = seed_service.ensure_brand_seed(session, brand)
    assert again["memory_added"] == 0


def test_erova_name_triggers_seed(session: Session) -> None:
    brand = onboarding.create_business(session, name="Erova Travel")
    profile = memory.get_voice_profile(session, brand.id)
    assert profile.status == "approved"


def test_setup_api(client: TestClient) -> None:
    response = client.post(
        "/api/v1/setup", json={"business_name": "Yeni Acente", "website": "y.com"}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["slug"] == "yeni-acente"
    assert body["website"] == "y.com"
