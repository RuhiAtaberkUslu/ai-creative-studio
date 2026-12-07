"""Faz 1 / P3 testleri: marka hafızası + ses profili + prompt entegrasyonu."""

from __future__ import annotations

from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.schemas.brand import BrandCreate
from app.services import brand as brand_service
from app.services import brand_memory as memory_service
from app.services.brief import build_prompt


def test_brand_creation_creates_draft_voice_profile(session: Session) -> None:
    brand = brand_service.create_brand(session, BrandCreate(name="Marka A"))
    profile = memory_service.get_voice_profile(session, brand.id)
    assert profile is not None
    assert profile.status == "draft"
    assert profile.language == "tr"


def test_memory_items_and_context(session: Session) -> None:
    brand = brand_service.create_brand(session, BrandCreate(name="Marka B"))
    memory_service.add_memory_item(session, brand_id=brand.id, kind="like", text="Sıcak, davetkâr ton")
    memory_service.add_memory_item(session, brand_id=brand.id, kind="reject", text="Agresif satış dili")
    memory_service.update_voice_profile(session, brand.id, tone="Samimi ve güven veren", status="approved")

    context = memory_service.brand_context(session, brand.id)
    assert "MARKA SESİ" in context
    assert "Sıcak, davetkâr ton" in context
    assert "Agresif satış dili" in context
    assert "Samimi ve güven veren" in context


def test_draft_voice_excluded_but_memory_included(session: Session) -> None:
    brand = brand_service.create_brand(session, BrandCreate(name="Marka C"))
    memory_service.update_voice_profile(session, brand.id, tone="Taslak ton")  # draft kalır
    memory_service.add_memory_item(session, brand_id=brand.id, kind="like", text="Beğenilen örnek")
    context = memory_service.brand_context(session, brand.id)
    assert "Taslak ton" not in context
    assert "Beğenilen örnek" in context


def test_brand_context_empty_when_brand_none(session: Session) -> None:
    assert memory_service.brand_context(session, None) == ""


def test_brief_prompt_includes_brand_context() -> None:
    campaign = SimpleNamespace(name="Kampanya", objective=None)
    _, user = build_prompt(None, campaign, brand_context="MARKA SESİ (uy):\n- Ton: sıcak")
    assert "MARKA SESİ" in user


def test_brand_memory_api(client: TestClient) -> None:
    brand_id = client.post("/api/v1/brands", json={"name": "Marka API"}).json()["id"]

    created = client.post(
        f"/api/v1/brands/{brand_id}/memory",
        json={"kind": "like", "text": "Net fiyat bilgisi"},
    )
    assert created.status_code == 201

    listed = client.get(f"/api/v1/brands/{brand_id}/memory?kind=like").json()
    assert any(i["text"] == "Net fiyat bilgisi" for i in listed)

    voice = client.get(f"/api/v1/brands/{brand_id}/voice").json()
    assert voice["status"] == "draft"

    patched = client.patch(
        f"/api/v1/brands/{brand_id}/voice",
        json={"tone": "Profesyonel", "status": "approved"},
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "approved"
