"""Faz B — topluluk (yorum/DM) testleri."""

from __future__ import annotations

import datetime as _dt
import types

import pytest
from sqlalchemy.orm import Session

from app.agent import tools_registry
from app.core.errors import AppError
from app.models.analytics import PerformanceSnapshot
from app.models.approval import Approval
from app.models.design import Design
from app.services import community


class _StubClient:
    def is_configured(self) -> bool:
        return True

    def list_comments(self, post_id: str, *, platform: str = "instagram", limit: int = 50) -> dict:
        return {"comments": [
            {"id": "c1", "text": "Harika tur!", "username": "ayse"},
            {"id": "c2", "text": "Fiyat nedir?", "username": "mehmet"},
        ]}

    def list_dm_conversations(self, *, platform: str = "instagram", limit: int = 25) -> dict:
        return {"conversations": [
            {"conversation_id": "d1", "messages": [{"text": "Merhaba, müsait misiniz?"}]}
        ]}


class _StubProvider:
    def generate(self, prompt, *, system=None, temperature=0.0, json_format=False):  # noqa: ANN001
        return types.SimpleNamespace(text="Teşekkürler, size özelden yazıyoruz!")


def _published(session: Session, project, media_file, post_id: str = "123") -> None:
    design = Design(project_id=project.id, media_file_id=media_file.id, kind="post", status="approved")
    session.add(design)
    session.commit()
    approval = Approval(
        subject_type="design", subject_id=design.id, status="approved", state="published"
    )
    session.add(approval)
    session.commit()
    session.add(PerformanceSnapshot(
        approval_id=approval.id, subject_type="design", subject_id=design.id,
        platform="instagram", platform_post_id=post_id,
        metrics={"total_interactions": 0},
        collected_at=_dt.datetime.now(_dt.timezone.utc),
    ))
    session.commit()


def test_sync_community(session: Session, project, media_file) -> None:
    _published(session, project, media_file)
    result = community.sync(session, project.id, client=_StubClient())
    assert result["comments"] == 2
    assert result["dms"] == 1
    items = community.list_items(session, project_id=project.id)
    assert len(items) == 3
    # idempotent: ikinci sync yeni eklemez
    again = community.sync(session, project.id, client=_StubClient())
    assert again["comments"] == 0 and again["dms"] == 0


def test_draft_reply(session: Session, project, media_file) -> None:
    _published(session, project, media_file)
    community.sync(session, project.id, client=_StubClient())
    item = community.list_items(session, project_id=project.id)[0]
    community.draft_reply(session, item, provider=_StubProvider())
    assert item.status == "drafted"
    assert "Teşekkürler" in item.draft_reply


def test_send_disabled_by_default(session: Session, project, media_file) -> None:
    _published(session, project, media_file)
    community.sync(session, project.id, client=_StubClient())
    item = community.list_items(session, project_id=project.id)[0]
    community.draft_reply(session, item, provider=_StubProvider())
    community.set_status(session, item, "approved")
    with pytest.raises(AppError):
        community.send_reply(session, item, client=_StubClient())


def test_sync_tool_card(session: Session, project, media_file, monkeypatch) -> None:
    _published(session, project, media_file)
    monkeypatch.setattr(
        community, "get_upload_post_publisher", lambda: _StubClient()
    )
    r = tools_registry.execute(session, project.id, "sync_community", {})
    assert r["card"]["type"] == "community"
    assert len(r["card"]["items"]) == 3


def test_community_api(client, project, session, media_file) -> None:
    _published(session, project, media_file)
    community.sync(session, project.id, client=_StubClient())
    r = client.get(f"/api/v1/community?project_id={project.id}")
    assert r.status_code == 200
    assert len(r.json()) == 3
    item_id = r.json()[0]["id"]
    r2 = client.patch(f"/api/v1/community/{item_id}", json={"status": "ignored"})
    assert r2.json()["status"] == "ignored"
