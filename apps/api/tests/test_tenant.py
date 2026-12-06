"""Faz 1 / P1 testleri: çok kiracılı + marka iskeleti."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.schemas.brand import BrandCreate
from app.schemas.project import ProjectCreate
from app.services import brand as brand_service
from app.services import project as project_service
from app.services import tenant as tenant_service


def test_default_tenant_is_idempotent(session: Session) -> None:
    first = tenant_service.ensure_default_tenant(session)
    second = tenant_service.ensure_default_tenant(session)
    assert first.id == second.id
    assert first.slug == "erova"


def test_create_project_assigns_default_tenant(session: Session) -> None:
    project = project_service.create_project(
        session, ProjectCreate(name="Proje", project_type="single")
    )
    tenant = tenant_service.ensure_default_tenant(session)
    assert project.tenant_id == tenant.id


def test_create_brand_assigns_default_tenant(session: Session) -> None:
    brand = brand_service.create_brand(session, BrandCreate(name="Marka"))
    assert brand.tenant_id is not None


def test_create_tenant_service(session: Session) -> None:
    tenant = tenant_service.create_tenant(session, name="Acente X")
    assert tenant.slug == "acente-x"
    assert tenant.plan == "local"


def test_tenants_api(client: TestClient) -> None:
    default = client.get("/api/v1/tenants/default")
    assert default.status_code == 200
    assert default.json()["slug"] == "erova"

    created = client.post("/api/v1/tenants", json={"name": "Acente Y", "plan": "starter"})
    assert created.status_code == 201
    tenant_id = created.json()["id"]

    listed = client.get("/api/v1/tenants").json()
    assert any(t["name"] == "Acente Y" for t in listed)

    patched = client.patch(
        f"/api/v1/tenants/{tenant_id}", json={"provider_settings": {"text_provider": "openrouter"}}
    )
    assert patched.status_code == 200
    assert patched.json()["provider_settings"]["text_provider"] == "openrouter"


def test_tenant_id_visible_in_project_response(client: TestClient) -> None:
    created = client.post(
        "/api/v1/projects", json={"name": "P", "project_type": "single"}
    ).json()
    assert created.get("tenant_id")
