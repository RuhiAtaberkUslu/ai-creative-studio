"""Faz B — sohbet çekirdeği testleri (tool-calling döngüsü + araçlar)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.agent import tools_registry
from app.providers.base import ChatResponse, ToolCall
from app.services import chat as chat_service
from app.services import holidays as holidays_service


class _StubChatProvider:
    name = "stub"

    def chat(self, messages, *, tools=None, temperature=0.4) -> ChatResponse:  # noqa: ANN001
        # Araç sonucu geldiyse nihai cevabı ver.
        if any(m.get("role") == "tool" for m in messages):
            return ChatResponse(text="Özel günleri listeledim.", tool_calls=[])
        return ChatResponse(
            text="",
            tool_calls=[
                ToolCall(id="c1", name="upcoming_holidays", arguments={"days": 360})
            ],
        )


def _offline_holidays(monkeypatch) -> None:
    monkeypatch.setattr(holidays_service, "_nager_year", lambda year, country: [])


def test_respond_runs_tool_loop(session: Session, project, monkeypatch) -> None:
    _offline_holidays(monkeypatch)
    chat = chat_service.create_session(session, project_id=project.id, title="Test")
    assistant = chat_service.respond(
        session, chat, "Yaklaşan özel günleri göster", provider=_StubChatProvider()
    )

    assert assistant.role == "assistant"
    assert assistant.content == "Özel günleri listeledim."
    assert any(c.get("type") == "holidays" for c in assistant.cards)

    messages = chat_service.list_messages(session, chat.id)
    roles = [m.role for m in messages]
    # user → assistant(tool_call) → tool → assistant(final)
    assert roles == ["user", "assistant", "tool", "assistant"]
    assert messages[1].tool_calls[0]["name"] == "upcoming_holidays"
    assert messages[2].tool_name == "upcoming_holidays"


def test_tool_get_status_brief(session: Session, project) -> None:
    result = tools_registry.execute(session, project.id, "get_status_brief", {})
    assert result["card"]["type"] == "brief"
    assert "Durum" in result["summary"]


def test_tool_upcoming_holidays_offline_uses_curated(session: Session, monkeypatch) -> None:
    _offline_holidays(monkeypatch)
    result = tools_registry.execute(session, None, "upcoming_holidays", {"days": 360})
    names = [i["name"] for i in result["data"]["items"]]
    assert "Dünya Turizm Günü" in names  # küratörlü liste ağ olmadan da gelir
    assert result["card"]["type"] == "holidays"


def test_tool_unknown_returns_error(session: Session) -> None:
    result = tools_registry.execute(session, None, "yok_boyle_arac", {})
    assert result.get("error") is True


def test_chat_sessions_share_state(session: Session, project, monkeypatch) -> None:
    """İki oturum aynı kanonik durumu görür (senkron)."""
    _offline_holidays(monkeypatch)
    s1 = chat_service.create_session(session, project_id=project.id)
    s2 = chat_service.create_session(session, project_id=project.id)

    # Bir ajan turu (karar) oluştur → her iki oturumun araçları da görür.
    from app.agent import decisions as decisions_mod
    from app.agent import orchestrator
    from app.schemas.agent import AgentPlan

    dec = decisions_mod.record_from_plan(
        session,
        orchestrator.create_run(session, project_id=project.id, goal="x"),
        AgentPlan(diagnosis="test", summary="s", tasks=[]),
        {},
    )
    assert dec and s1.id != s2.id
    r1 = tools_registry.execute(session, project.id, "list_recent_decisions", {})
    r2 = tools_registry.execute(session, project.id, "list_recent_decisions", {})
    assert r1["data"]["items"] == r2["data"]["items"]
    assert len(r1["data"]["items"]) >= 1


def test_chat_api_create_and_list(client, project) -> None:
    r = client.post("/api/v1/chat/sessions", json={"project_id": str(project.id), "title": "API"})
    assert r.status_code == 201
    sid = r.json()["id"]

    r2 = client.get(f"/api/v1/chat/sessions/{sid}/messages")
    assert r2.status_code == 200
    assert r2.json() == []

    r3 = client.get(f"/api/v1/chat/sessions?project_id={project.id}")
    assert r3.status_code == 200
    assert any(s["id"] == sid for s in r3.json())


def test_add_event_recorded(session: Session, project) -> None:
    chat = chat_service.create_session(session, project_id=project.id)
    chat_service.add_event(session, chat, "Bir içeriği onayladın.")
    msgs = chat_service.list_messages(session, chat.id)
    assert msgs[-1].role == "event"
    assert "onayladın" in msgs[-1].content


def test_event_endpoint(client, project) -> None:
    sid = client.post("/api/v1/chat/sessions", json={"project_id": str(project.id)}).json()["id"]
    r = client.post(f"/api/v1/chat/sessions/{sid}/events", json={"text": "test olay"})
    assert r.status_code == 200
    assert r.json()["role"] == "event"


def test_live_cards_endpoint(client, project) -> None:
    r = client.post(
        "/api/v1/chat/cards", json={"type": "brief", "project_id": str(project.id)}
    )
    assert r.status_code == 200
    assert r.json()["card"]["type"] == "brief"

    r2 = client.post(
        "/api/v1/chat/cards", json={"type": "approvals", "project_id": str(project.id)}
    )
    assert r2.status_code == 200


def test_plan_card_live(session: Session, project) -> None:
    from app.models.agent import AgentRun

    run = AgentRun(
        project_id=project.id, goal="x", trigger="manual", status="planned",
        plan={"tasks": [{"kind": "poster", "format": "4:5"}, {"kind": "story", "format": "9:16"}]},
        steps=[], budget={},
    )
    session.add(run)
    session.commit()
    result = tools_registry.execute(session, project.id, "plan_card", {"run_id": str(run.id)})
    assert result["card"]["type"] == "plan"
    assert len(result["card"]["items"]) == 2


def test_chat_provider_switch_openrouter(session: Session, project, monkeypatch) -> None:
    from app.core.config import get_settings
    from app.providers.text import OpenRouterTextProvider

    settings = get_settings()
    monkeypatch.setattr(settings, "chat_provider", "openrouter")
    monkeypatch.setattr(settings, "openrouter_api_key", "test-key")
    monkeypatch.setattr(settings, "chat_model", "openai/gpt-4o-mini")

    chat = chat_service.create_session(session, project_id=project.id)
    provider = chat_service._resolve_provider(session, chat)
    assert isinstance(provider, OpenRouterTextProvider)
    assert provider.model == "openai/gpt-4o-mini"


def test_chat_provider_defaults_local(session: Session, project, monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "chat_provider", "ollama")
    chat = chat_service.create_session(session, project_id=project.id)
    provider = chat_service._resolve_provider(session, chat)
    assert provider.name == "ollama"


def test_to_llm_tool_message_includes_tool_call_id() -> None:
    """OpenRouter çok-turlu geçmişte tool mesajlarında tool_call_id ister."""
    import uuid as _uuid

    from app.models.chat import ChatMessage

    msg = ChatMessage(
        session_id=_uuid.uuid4(), role="tool", content="ok",
        meta={"tool_call_id": "abc123"},
    )
    payload = chat_service._to_llm(msg)
    assert payload["tool_call_id"] == "abc123"
