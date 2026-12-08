"""Basit sohbet (araç çağırmasız) testleri."""

from __future__ import annotations

import types

from sqlalchemy.orm import Session

from app.services import chat as chat_service


class _StubProvider:
    name = "stub"

    def generate(self, prompt, *, system=None, temperature=0.6, json_format=False):  # noqa: ANN001
        return types.SimpleNamespace(text="Elbette, yardımcı olabilirim!")


def test_respond_without_tools(session: Session, project) -> None:
    chat = chat_service.create_session(session, project_id=project.id)
    assistant = chat_service.respond(
        session, chat, "Merhaba", provider=_StubProvider()
    )
    assert assistant.role == "assistant"
    assert assistant.content == "Elbette, yardımcı olabilirim!"

    messages = chat_service.list_messages(session, chat.id)
    roles = [m.role for m in messages]
    assert roles == ["user", "assistant"]


def test_history_fed_to_prompt(session: Session, project) -> None:
    captured: dict = {}

    class _Capture:
        name = "cap"

        def generate(self, prompt, *, system=None, temperature=0.6, json_format=False):  # noqa: ANN001
            captured["prompt"] = prompt
            return types.SimpleNamespace(text="ok")

    chat = chat_service.create_session(session, project_id=project.id)
    chat_service.respond(session, chat, "birinci", provider=_Capture())
    chat_service.respond(session, chat, "ikinci", provider=_Capture())
    assert "birinci" in captured["prompt"]
    assert "YENİ MESAJ: ikinci" in captured["prompt"]


def test_chat_api(client, project) -> None:
    r = client.post("/api/v1/chat/sessions", json={"project_id": str(project.id)})
    assert r.status_code == 201
    sid = r.json()["id"]
    r2 = client.get(f"/api/v1/chat/sessions/{sid}/messages")
    assert r2.status_code == 200 and r2.json() == []
