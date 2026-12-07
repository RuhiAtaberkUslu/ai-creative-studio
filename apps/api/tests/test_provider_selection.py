"""Faz 1 / P2 testleri: OpenRouter metin sağlayıcısı + kiracı bazlı seçim."""

from __future__ import annotations

import json

import httpx
import pytest

from app.core.errors import ProviderNotConfigured
from app.providers import image_provider_from_settings, text_provider_from_settings
from app.providers.image.noop import NoopImageProvider
from app.providers.text.noop import NoopTextProvider
from app.providers.text.ollama import OllamaTextProvider
from app.providers.text.openrouter import OpenRouterTextProvider


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


# --- OpenRouter metin sağlayıcısı ---


def test_openrouter_generate_returns_text() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/chat/completions")
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "Merhaba"}}]})

    provider = OpenRouterTextProvider(
        base_url="https://openrouter.ai/api/v1", api_key="k", model="qwen/qwen3-30b-a3b",
        client=_client(handler),
    )
    result = provider.generate("Selam", system="Sen asistansın")
    assert result.text == "Merhaba"
    assert captured["model"] == "qwen/qwen3-30b-a3b"
    assert captured["messages"][0]["role"] == "system"
    assert "response_format" not in captured


def test_openrouter_json_format_sets_response_format() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    provider = OpenRouterTextProvider(
        base_url="https://openrouter.ai/api/v1", api_key="k", model="m", client=_client(handler)
    )
    provider.generate("Selam", json_format=True)
    assert captured["response_format"] == {"type": "json_object"}


def test_openrouter_missing_key_raises() -> None:
    provider = OpenRouterTextProvider(base_url="https://x/api/v1", api_key="", model="m")
    with pytest.raises(ProviderNotConfigured):
        provider.generate("Selam")


def test_openrouter_health_unconfigured() -> None:
    provider = OpenRouterTextProvider(base_url="https://x/api/v1", api_key="", model="m")
    health = provider.health()
    assert health.configured is False and health.reachable is False


# --- Kiracı bazlı sağlayıcı seçimi ---


def test_text_provider_selection_openrouter() -> None:
    provider = text_provider_from_settings({"text_provider": "openrouter"})
    assert isinstance(provider, OpenRouterTextProvider)


def test_text_provider_selection_ollama_default() -> None:
    provider = text_provider_from_settings({"text_provider": "ollama"})
    assert isinstance(provider, OllamaTextProvider)


def test_text_provider_selection_disabled() -> None:
    provider = text_provider_from_settings({"text_provider": "kapali"})
    assert isinstance(provider, NoopTextProvider)


def test_image_provider_selection_disabled() -> None:
    provider = image_provider_from_settings({"image_provider": "disabled"})
    assert isinstance(provider, NoopImageProvider)
