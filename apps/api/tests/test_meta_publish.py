"""Faz 1 / P8 testleri: Meta yayın sağlayıcısı + yayın orkestrasyonu."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.schemas.brand import BrandCreate
from app.schemas.project import ProjectCreate, TourCreate
from app.services import approval as approval_service
from app.services import brand as brand_service
from app.services import project as project_service
from app.services import publishing
from app.services import templates as template_service
from app.services.design import render_design
from app.services.meta_publish import MetaPublisher, PublishResult
from app.storage.local import LocalStorage


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_meta_publisher_flow() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path.endswith("/media"):
            return httpx.Response(200, json={"id": "container1"})
        if "container1" in request.url.path:
            return httpx.Response(200, json={"status_code": "FINISHED"})
        if request.url.path.endswith("/media_publish"):
            return httpx.Response(200, json={"id": "ig_media9"})
        return httpx.Response(404)

    publisher = MetaPublisher(
        host="graph.facebook.com", version="v23.0",
        access_token="tok", ig_user_id="ig123", client=_client(handler),
    )
    result = publisher.publish_media(
        media_url="https://x/ig.jpg", caption="merhaba", kind="image"
    )
    assert result.media_id == "ig_media9"
    assert any(p.endswith("/media") for p in calls)
    assert any(p.endswith("/media_publish") for p in calls)


def test_meta_publisher_not_configured() -> None:
    publisher = MetaPublisher(
        host="graph.facebook.com", version="v23.0", access_token="", ig_user_id=""
    )
    with pytest.raises(AppError):
        publisher.publish_media(media_url="https://x/ig.jpg", kind="image")


class _StubPublisher:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    def is_configured(self) -> bool:
        return True

    def publish_media(self, **kwargs) -> PublishResult:  # noqa: ANN003
        if self.fail:
            raise AppError("Meta container hazırlanamadı: ERROR", status_code=502, code="meta_container")
        return PublishResult(media_id="ig_media1", container_id="container1")


class _NoUploadPost:
    """Upload-Post yapılandırılmamış gibi davranır (test izolasyonu)."""

    def is_configured(self) -> bool:
        return False


def _design(session: Session, tmp_path: Path):
    template_service.ensure_default_templates(session)
    brand = brand_service.create_brand(session, BrandCreate(name="Pub Brand"))
    project = project_service.create_project(
        session, ProjectCreate(name="Pub Proj", project_type="campaign", brand_id=brand.id)
    )
    tour = project_service.create_tour(
        session, project, TourCreate(name="Pub Tur", destination="Kars")
    )
    template = template_service.list_templates(session)[0]
    design, _ = render_design(
        session, LocalStorage(tmp_path), template=template, project=project, tour=tour,
        format_id="portrait",
    )
    return design


def test_publish_approval_success(session: Session, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "public_media_base_url", "https://tunnel.example")
    monkeypatch.setattr(get_settings(), "publishing_enabled", True)
    monkeypatch.setattr(get_settings(), "publishing_test_user", "")
    design = _design(session, tmp_path)
    approval = approval_service.submit_for_approval(
        session, subject_type="design", subject_id=design.id
    )
    approval_service.decide(session, approval, approve=True)

    result = publishing.publish_approval(
        session, approval, publisher=_StubPublisher(), upload_post=_NoUploadPost()
    )
    assert result.state == "published"
    assert result.meta["ig_media_id"] == "ig_media1"


def test_publish_approval_failure_marks_failed(
    session: Session, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(get_settings(), "public_media_base_url", "https://tunnel.example")
    monkeypatch.setattr(get_settings(), "publishing_enabled", True)
    monkeypatch.setattr(get_settings(), "publishing_test_user", "")
    design = _design(session, tmp_path)
    approval = approval_service.submit_for_approval(
        session, subject_type="design", subject_id=design.id
    )
    approval_service.decide(session, approval, approve=True)

    result = publishing.publish_approval(
        session, approval, publisher=_StubPublisher(fail=True), upload_post=_NoUploadPost()
    )
    assert result.state == "failed"
    assert result.error
