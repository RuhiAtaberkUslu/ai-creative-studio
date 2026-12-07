"""Faz 1 / P4 testleri: onay yaşam döngüsü (durum makinesi) + marka hafızası beslemesi."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.schemas.brand import BrandCreate
from app.schemas.project import CampaignCreate, ProjectCreate
from app.services import approval as approval_service
from app.services import brand as brand_service
from app.services import brand_memory as memory_service
from app.services import project as project_service


def _ctx(session: Session):
    brand = brand_service.create_brand(session, BrandCreate(name="RevBrand"))
    project = project_service.create_project(
        session, ProjectCreate(name="RevProj", project_type="campaign", brand_id=brand.id)
    )
    campaign = project_service.create_campaign(session, project, CampaignCreate(name="RevCamp"))
    return brand, project, campaign


def _submit(session: Session, campaign) -> object:
    return approval_service.submit_for_approval(
        session, subject_type="campaign", subject_id=campaign.id
    )


def test_submit_and_approve_feeds_like_memory(session: Session) -> None:
    brand, _, campaign = _ctx(session)
    approval = _submit(session, campaign)
    assert approval.state == "in_review"

    approval_service.decide(session, approval, approve=True, comment="Net fiyat ve tarih güzel")
    session.refresh(approval)
    assert approval.state == "approved"

    likes = memory_service.list_memory_items(session, brand.id, kind="like")
    assert any("Net fiyat" in item.text for item in likes)


def test_request_changes_feeds_reject_and_resubmit(session: Session) -> None:
    brand, _, campaign = _ctx(session)
    approval = _submit(session, campaign)

    approval_service.request_changes(session, approval, note="Aşırı abartılı ifadeler var")
    session.refresh(approval)
    assert approval.state == "changes_requested"
    assert approval.change_note

    rejects = memory_service.list_memory_items(session, brand.id, kind="reject")
    assert any("abartılı" in item.text for item in rejects)

    approval_service.resubmit(session, approval)
    session.refresh(approval)
    assert approval.state == "in_review"


def test_schedule_requires_approval_then_publish(session: Session) -> None:
    _, _, campaign = _ctx(session)
    approval = _submit(session, campaign)

    with pytest.raises(ValidationError):
        approval_service.schedule(session, approval)

    approval_service.decide(session, approval, approve=True)
    approval_service.schedule(session, approval)
    session.refresh(approval)
    assert approval.state == "scheduled"

    approval_service.publish(session, approval)
    session.refresh(approval)
    assert approval.state == "published"


def test_fail_sets_error(session: Session) -> None:
    _, _, campaign = _ctx(session)
    approval = _submit(session, campaign)
    approval_service.decide(session, approval, approve=True)
    approval_service.schedule(session, approval)
    approval_service.fail(session, approval, error="Meta API 500")
    session.refresh(approval)
    assert approval.state == "failed"
    assert approval.error == "Meta API 500"


def test_review_api_flow(client: TestClient) -> None:
    project_id = client.post(
        "/api/v1/projects", json={"name": "API Proje", "project_type": "campaign"}
    ).json()["id"]
    campaign_id = client.post(
        f"/api/v1/projects/{project_id}/campaigns", json={"name": "API Kampanya"}
    ).json()["id"]

    approval = client.post(
        "/api/v1/approvals", json={"subject_type": "campaign", "subject_id": campaign_id}
    ).json()
    assert approval["state"] == "in_review"

    changed = client.post(
        f"/api/v1/approvals/{approval['id']}/request-changes",
        json={"note": "Başlığı düzelt"},
    ).json()
    assert changed["state"] == "changes_requested"

    approved = client.post(
        f"/api/v1/approvals/{approval['id']}/approve", json={"comment": "iyi"}
    ).json()
    assert approved["state"] == "approved"

    listed = client.get("/api/v1/approvals?state=approved").json()
    assert any(item["id"] == approval["id"] for item in listed)
