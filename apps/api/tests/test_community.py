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
        return {"conversations": [{
            "id": "d1",
            "participants": {"data": [
                {"username": "me", "is_me": True, "id": "999"},
                {"username": "ayse", "is_me": False, "id": "111"},
            ]},
            "messages": {"m": [{"text": "Merhaba, müsait misiniz?", "from": {"username": "ayse"}}]},
        }]}

    def reply_comment(self, *, post_id: str, comment_id: str, text: str, platform: str = "instagram") -> dict:
        return {"success": True}

    def send_dm(self, *, recipient_id: str, text: str, platform: str = "instagram") -> dict:
        return {"success": True}


class _StubProvider:
    def __init__(self, auto: bool = True) -> None:
        self._auto = auto

    def generate(self, prompt, *, system=None, temperature=0.0, json_format=False):  # noqa: ANN001
        if json_format:
            verdict = "true" if self._auto else "false"
            return types.SimpleNamespace(text=f'{{"auto": {verdict}, "reason": "test"}}')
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


def test_send_disabled_by_default(session: Session, project, media_file, monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "community_send_enabled", False)
    _published(session, project, media_file)
    community.sync(session, project.id, client=_StubClient())
    item = community.list_items(session, project_id=project.id)[0]
    community.draft_reply(session, item, provider=_StubProvider())
    community.set_status(session, item, "approved")
    with pytest.raises(AppError):
        community.send_reply(session, item, client=_StubClient())


def test_auto_reply_new(session: Session, project, media_file, monkeypatch) -> None:
    from app.core.config import get_settings

    _published(session, project, media_file)
    community.sync(session, project.id, client=_StubClient())
    monkeypatch.setattr(get_settings(), "community_auto_reply_enabled", True)
    monkeypatch.setattr(get_settings(), "community_send_enabled", True)

    result = community.auto_reply_new(
        session, project.id, client=_StubClient(), provider=_StubProvider()
    )
    assert result["replied"] == 3
    items = community.list_items(session, project_id=project.id)
    assert all(i.status == "sent" for i in items)


def test_auto_reply_disabled_no_send(session: Session, project, media_file, monkeypatch) -> None:
    from app.core.config import get_settings

    _published(session, project, media_file)
    community.sync(session, project.id, client=_StubClient())
    monkeypatch.setattr(get_settings(), "community_auto_reply_enabled", False)
    result = community.auto_reply_new(session, project.id, client=_StubClient())
    assert result["replied"] == 0
    items = community.list_items(session, project_id=project.id)
    assert all(i.status == "new" for i in items)


def test_auto_reply_escalates_to_human(session: Session, project, media_file, monkeypatch) -> None:
    from app.core.config import get_settings

    _published(session, project, media_file)
    community.sync(session, project.id, client=_StubClient())
    monkeypatch.setattr(get_settings(), "community_auto_reply_enabled", True)
    monkeypatch.setattr(get_settings(), "community_send_enabled", True)

    # Triyaj "insana devret" derse otomatik göndermez.
    result = community.auto_reply_new(
        session, project.id, client=_StubClient(), provider=_StubProvider(auto=False)
    )
    assert result["replied"] == 0
    assert result["escalated"] == 3
    items = community.list_items(session, project_id=project.id)
    assert all(i.status == "needs_human" for i in items)


def test_handover_keyword_fast_path(session: Session, project, media_file) -> None:
    from app.models.community import CommunityItem

    item = CommunityItem(
        project_id=project.id, kind="dm", external_id="x1",
        text="Rezervasyon iptali ve iade istiyorum", status="new",
    )
    session.add(item)
    session.commit()
    verdict = community.classify(session, item)  # sağlayıcı çağrılmadan anahtar kelimeyle devir
    assert verdict["auto"] is False
    assert "hassas" in verdict["reason"]


def test_extract_conversations_dict_shape() -> None:
    from app.services.community import _extract_conversations

    data = {"conversations": [{
        "id": "c1",
        "participants": {"data": [
            {"username": "me", "is_me": True}, {"username": "cust", "is_me": False}
        ]},
        "messages": {
            "a": [{"created_time": "2026-01-01", "from": {"username": "me"}, "message": "selam"}],
            "b": [{"created_time": "2026-01-02", "from": {"username": "cust"}, "message": "soru"}],
        },
    }]}
    items = _extract_conversations(data)
    assert items[0]["id"] == "c1"
    assert items[0]["text"] == "soru"
    assert items[0]["author"] == "cust"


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
