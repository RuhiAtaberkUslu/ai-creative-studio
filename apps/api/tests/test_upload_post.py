"""Upload-Post yayın sağlayıcısı + yayın akışı testleri."""

from __future__ import annotations

import json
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
from app.services.upload_post import UploadPostPublisher, UploadPostResult
from app.storage.local import LocalStorage


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_upload_post_image_request() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["auth"] = request.headers.get("authorization")
        captured["body"] = request.content
        return httpx.Response(200, json={"success": True, "id": "up1"})

    publisher = UploadPostPublisher(
        api_key="key123", user="erova",
        base_url="https://api.upload-post.com", client=_client(handler),
    )
    result = publisher.publish_image(b"\xff\xd8\xffJPEGDATA", "Merhaba")
    assert captured["path"] == "/api/upload_photos"
    assert captured["auth"] == "Apikey key123"
    assert b"erova" in captured["body"]  # user alanı formda
    assert result.raw["id"] == "up1"


class _StubUploadPost:
    def is_configured(self) -> bool:
        return True

    def publish_image(self, data: bytes, caption: str | None = None) -> UploadPostResult:
        return UploadPostResult(raw={"success": True, "id": "up-img"})

    def publish_video(
        self, data: bytes, caption: str | None = None, *, media_type: str = "REELS"
    ) -> UploadPostResult:
        return UploadPostResult(raw={"success": True, "id": "up-vid"})


def _design(session: Session, tmp_path: Path):
    template_service.ensure_default_templates(session)
    brand = brand_service.create_brand(session, BrandCreate(name="UP Brand"))
    project = project_service.create_project(
        session, ProjectCreate(name="UP Proj", project_type="campaign", brand_id=brand.id)
    )
    tour = project_service.create_tour(
        session, project, TourCreate(name="UP Tur", destination="Kars")
    )
    template = template_service.list_templates(session)[0]
    design, _ = render_design(
        session, LocalStorage(tmp_path), template=template, project=project, tour=tour,
        format_id="portrait",
    )
    return design


def test_publish_via_upload_post(session: Session, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "publishing_enabled", True)
    design = _design(session, tmp_path)
    approval = approval_service.submit_for_approval(
        session, subject_type="design", subject_id=design.id
    )
    approval_service.decide(session, approval, approve=True)

    result = publishing.publish_approval(
        session, approval,
        upload_post=_StubUploadPost(), storage=LocalStorage(tmp_path),
    )
    assert result.state == "published"
    assert result.meta["publisher"] == "upload-post"
    assert result.meta["result"]["id"] == "up-img"


def test_publishing_disabled_by_default(
    session: Session, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(get_settings(), "publishing_enabled", False)
    design = _design(session, tmp_path)
    approval = approval_service.submit_for_approval(
        session, subject_type="design", subject_id=design.id
    )
    approval_service.decide(session, approval, approve=True)

    with pytest.raises(AppError):
        publishing.publish_approval(
            session, approval, upload_post=_StubUploadPost(), storage=LocalStorage(tmp_path)
        )


def test_publishing_blocks_live_when_test_user_set(
    session: Session, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(get_settings(), "publishing_enabled", True)
    monkeypatch.setattr(get_settings(), "publishing_test_user", "test_prof")
    monkeypatch.setattr(get_settings(), "upload_post_user", "erova")  # canlı hesap
    design = _design(session, tmp_path)
    approval = approval_service.submit_for_approval(
        session, subject_type="design", subject_id=design.id
    )
    approval_service.decide(session, approval, approve=True)

    with pytest.raises(AppError):
        publishing.publish_approval(
            session, approval, upload_post=_StubUploadPost(), storage=LocalStorage(tmp_path)
        )
