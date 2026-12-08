"""Faz 2 — istatistik toplayıcı testleri (mock client)."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.approval import Approval
from app.models.brand_memory import BrandMemoryItem
from app.models.design import Design
from app.services import analytics


class _StubClient:
    user = "test_prof"

    def is_configured(self) -> bool:
        return True

    def get_post_analytics(self, request_id: str, *, platform: str | None = None) -> dict:
        return {
            "success": True,
            "post": {"request_id": request_id, "profile_username": "test_prof"},
            "platforms": {
                "instagram": {
                    "success": True,
                    "platform_post_id": "17995171947076995",
                    "post_url": "https://www.instagram.com/p/TEST123/",
                    "post_metrics": {"likes": 5, "total_interactions": 7, "reach": 100},
                    "post_metrics_source": "platform_api",
                }
            },
        }

    def get_total_impressions(self, *, platform: str | None = None) -> dict:
        return {"success": True, "profile_username": "test_prof", "views_total": 12}


def _published_design(
    session: Session, brand, project, media_file, *, request_id: str = "req-1"
) -> Approval:
    design = Design(
        project_id=project.id,
        media_file_id=media_file.id,
        kind="post",
        status="approved",
    )
    session.add(design)
    session.commit()
    approval = Approval(
        subject_type="design",
        subject_id=design.id,
        status="approved",
        state="published",
        meta={"publisher": "upload-post", "result": {"request_id": request_id}},
    )
    session.add(approval)
    session.commit()
    return approval


def test_collect_approval_stores_snapshot(
    session: Session, brand, project, media_file
) -> None:
    approval = _published_design(session, brand, project, media_file)
    snapshots = analytics.collect_approval(session, approval, client=_StubClient())

    assert len(snapshots) == 1
    snap = snapshots[0]
    assert snap.platform == "instagram"
    assert snap.request_id == "req-1"
    assert snap.platform_post_id == "17995171947076995"
    assert snap.metrics["likes"] == 5
    assert snap.brand_id == brand.id
    assert snap.approval_id == approval.id

    latest = analytics.approval_metrics(session, approval.id)
    assert latest["instagram"].metrics["total_interactions"] == 7


def test_collect_approval_generates_brand_insight(
    session: Session, brand, project, media_file
) -> None:
    approval = _published_design(session, brand, project, media_file)
    analytics.collect_approval(session, approval, client=_StubClient())

    items = (
        session.query(BrandMemoryItem)
        .filter(BrandMemoryItem.brand_id == brand.id, BrandMemoryItem.source == "metrics")
        .all()
    )
    assert len(items) == 1
    assert "etkileşim" in items[0].text

    # İkinci toplama aynı içgörüyü TEKRAR eklemez (dedupe).
    analytics.collect_approval(session, approval, client=_StubClient())
    again = (
        session.query(BrandMemoryItem)
        .filter(BrandMemoryItem.brand_id == brand.id, BrandMemoryItem.source == "metrics")
        .all()
    )
    assert len(again) == 1


def test_collect_skips_when_no_request_id(
    session: Session, brand, project, media_file
) -> None:
    design = Design(
        project_id=project.id, media_file_id=media_file.id, kind="post", status="approved"
    )
    session.add(design)
    session.commit()
    approval = Approval(
        subject_type="design",
        subject_id=design.id,
        status="approved",
        state="published",
        meta={"publisher": "upload-post", "result": {}},
    )
    session.add(approval)
    session.commit()

    assert analytics.collect_approval(session, approval, client=_StubClient()) == []


def test_client_summary_returns_raw() -> None:
    summary = analytics.client_summary(client=_StubClient())
    assert summary["views_total"] == 12


def test_no_engagement_no_insight(
    session: Session, brand, project, media_file
) -> None:
    approval = _published_design(session, brand, project, media_file)

    class _ZeroClient(_StubClient):
        def get_post_analytics(self, request_id: str, *, platform=None) -> dict:
            data = super().get_post_analytics(request_id, platform=platform)
            data["platforms"]["instagram"]["post_metrics"] = {"likes": 0, "total_interactions": 0}
            return data

    analytics.collect_approval(session, approval, client=_ZeroClient())
    items = (
        session.query(BrandMemoryItem)
        .filter(BrandMemoryItem.brand_id == brand.id, BrandMemoryItem.source == "metrics")
        .all()
    )
    assert items == []
