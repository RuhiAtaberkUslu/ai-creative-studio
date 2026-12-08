"""Track 0 testleri: telefon/hitap/çıkış şehirleri/hashtag/think/gerçek foto."""

from __future__ import annotations

import json
from types import SimpleNamespace

import httpx

from app.providers.text.ollama import OllamaTextProvider
from app.services import caption as caption_service
from app.services.brief import build_prompt
from app.services.design import build_design_data
from app.services.facts import serialize_facts

DEFAULT_PHONE = "0850 303 01 60"


def _tour(**overrides) -> SimpleNamespace:
    base = dict(
        name="Kars Turu",
        destination="Kars",
        duration_days=2,
        price="7750.00",
        currency="TRY",
        inclusions=[],
        exclusions=[],
        accommodation={},
        transport={},
        itinerary=[],
        target_audience={},
        booking_info={},
        campaign_goal=None,
        start_date=None,
        end_date=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _campaign() -> SimpleNamespace:
    return SimpleNamespace(name="Kampanya", objective=None)


# P0a + P0c: telefon ve çıkış şehirleri


def test_facts_default_phone_and_cities() -> None:
    text = serialize_facts(_tour(), _campaign())
    assert f"telefon {DEFAULT_PHONE}" in text
    assert "çıkış şehirleri: Taşova, Erbaa, Niksar, Tokat" in text


def test_design_phone_fallback() -> None:
    data = build_design_data(_tour())
    assert data["phone"] == DEFAULT_PHONE


def test_caption_phone_fallback() -> None:
    text = caption_service.build_caption(_tour(), _campaign())
    assert DEFAULT_PHONE in text


# P0b + P0d: hitap ve hashtag kuralları


def test_brief_prompt_rules() -> None:
    system, user = build_prompt(None, _campaign())
    assert "Hitap" in system and "sen" in system and "siz" in system
    assert "Reels/reklam" in user  # hashtag yalnızca Reels/reklam


# P0e: think modu


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_ollama_think_override() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": "ok"}})

    provider = OllamaTextProvider(
        base_url="http://o:11434", model="qwen3:30b", think=False, client=_client(handler)
    )
    provider.generate("Selam", think=True)
    assert captured["think"] is True
    assert "/no_think" not in captured["messages"][-1]["content"]


def test_ollama_think_off_appends_no_think() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": "ok"}})

    provider = OllamaTextProvider(
        base_url="http://o:11434", model="qwen3:30b", think=True, client=_client(handler)
    )
    provider.generate("Selam", think=False)
    assert "think" not in captured
    assert "/no_think" in captured["messages"][-1]["content"]


# P0f: yüklenen gerçek fotoğraf hero olabilir


def test_project_hero_uses_uploaded_image(session, tmp_path) -> None:
    import io

    from PIL import Image

    from app.services.design import project_hero_bytes
    from app.schemas.project import ProjectCreate
    from app.services import project as project_service
    from app.services.media import save_upload
    from app.storage.local import LocalStorage

    project = project_service.create_project(
        session, ProjectCreate(name="Foto Proje", project_type="campaign")
    )
    storage = LocalStorage(tmp_path)
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), (10, 20, 30)).save(buf, format="PNG")
    save_upload(
        session, storage, data=buf.getvalue(), filename="gercek_foto.png",
        content_type="image/png", origin="uploaded", project_id=project.id,
    )
    hero = project_hero_bytes(session, storage, project.id)
    assert hero is not None
