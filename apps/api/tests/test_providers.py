"""AI sağlayıcı adapter testleri (HTTP mock ile, ağ erişimi olmadan)."""

from __future__ import annotations

import httpx
import pytest

from app.core.errors import ProviderNotConfigured, ProviderUnavailable
from app.main import app
from app.providers import get_image_provider, get_text_provider
from app.providers.base import (
    ImageProvider,
    ImageResult,
    ProviderHealth,
    TextProvider,
    TextResult,
)
from app.providers.image.comfyui import ComfyUIImageProvider
from app.providers.image.noop import NoopImageProvider
from app.providers.text.noop import NoopTextProvider
from app.providers.text.ollama import OllamaTextProvider


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


# --- Noop sağlayıcılar sahte üretim yapmaz ---


def test_noop_text_provider_raises() -> None:
    with pytest.raises(ProviderNotConfigured):
        NoopTextProvider().generate("merhaba")


def test_noop_image_provider_raises() -> None:
    with pytest.raises(ProviderNotConfigured):
        NoopImageProvider().generate("merhaba")


# --- Ollama metin sağlayıcısı ---


def test_ollama_generate_returns_text() -> None:
    import json

    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": "Merhaba dünya"}})

    provider = OllamaTextProvider(
        base_url="http://ollama:11434", model="qwen3:30b", client=_client(handler)
    )
    result = provider.generate("Selam")
    assert result.text == "Merhaba dünya"
    assert result.model == "qwen3:30b"
    # qwen3 için düşünme kapatma anahtarı eklenmeli.
    assert captured["messages"][-1]["content"].endswith("/no_think")


def test_ollama_empty_content_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": {"content": ""}})

    provider = OllamaTextProvider(
        base_url="http://ollama:11434", model="qwen3:30b", client=_client(handler)
    )
    with pytest.raises(ProviderUnavailable):
        provider.generate("Selam")


def test_ollama_unconfigured_model_raises() -> None:
    provider = OllamaTextProvider(base_url="http://ollama:11434", model="")
    with pytest.raises(ProviderNotConfigured):
        provider.generate("Selam")


def test_ollama_server_error_raises_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    provider = OllamaTextProvider(
        base_url="http://ollama:11434", model="qwen3:30b", client=_client(handler)
    )
    with pytest.raises(ProviderUnavailable):
        provider.generate("Selam")


def test_ollama_health_reachable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"models": [{"name": "qwen3:30b"}]})

    provider = OllamaTextProvider(
        base_url="http://ollama:11434", model="qwen3:30b", client=_client(handler)
    )
    health = provider.health()
    assert health.reachable is True
    assert health.configured is True


# --- ComfyUI görsel sağlayıcısı ---


def test_comfyui_build_graph_injects_parameters() -> None:
    provider = ComfyUIImageProvider(base_url="http://comfy:8188")
    graph = provider._build_graph("kapadokya balon turu", "bulanık", 768, 1024, 42)
    assert graph["6"]["inputs"]["text"] == "kapadokya balon turu"
    assert graph["7"]["inputs"]["text"] == "bulanık"
    assert graph["5"]["inputs"]["width"] == 768
    assert graph["5"]["inputs"]["height"] == 1024
    assert graph["3"]["inputs"]["seed"] == 42


def test_comfyui_generate_full_flow() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/prompt":
            return httpx.Response(200, json={"prompt_id": "abc"})
        if path == "/history/abc":
            return httpx.Response(
                200,
                json={
                    "abc": {
                        "outputs": {
                            "9": {
                                "images": [
                                    {"filename": "acs_1.png", "subfolder": "", "type": "output"}
                                ]
                            }
                        }
                    }
                },
            )
        if path == "/view":
            return httpx.Response(200, content=b"\x89PNG\r\n\x1a\nFAKE")
        return httpx.Response(404)

    provider = ComfyUIImageProvider(
        base_url="http://comfy:8188",
        client=_client(handler),
        poll_interval=0.0,
        max_wait=1.0,
    )
    result = provider.generate("kapadokya", width=512, height=512, seed=1)
    assert len(result.images) == 1
    assert result.images[0].startswith(b"\x89PNG")


def test_comfyui_missing_workflow_raises(tmp_path) -> None:
    provider = ComfyUIImageProvider(
        base_url="http://comfy:8188", workflow_name="yok", workflow_dir=tmp_path
    )
    with pytest.raises(ProviderNotConfigured):
        provider.generate("x")


def _comfy_health_handler(ckpt_names: list[str]):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/system_stats":
            return httpx.Response(200, json={})
        if request.url.path == "/object_info/CheckpointLoaderSimple":
            return httpx.Response(
                200,
                json={
                    "CheckpointLoaderSimple": {
                        "input": {"required": {"ckpt_name": [ckpt_names]}}
                    }
                },
            )
        return httpx.Response(404)

    return handler


def test_comfyui_health_with_checkpoint() -> None:
    provider = ComfyUIImageProvider(
        base_url="http://comfy:8188",
        client=_client(_comfy_health_handler(["v1-5-pruned-emaonly.safetensors"])),
    )
    health = provider.health()
    assert health.reachable is True
    assert health.configured is True


def test_comfyui_health_missing_checkpoint() -> None:
    provider = ComfyUIImageProvider(
        base_url="http://comfy:8188", client=_client(_comfy_health_handler([]))
    )
    health = provider.health()
    assert health.reachable is True
    assert health.configured is False
    assert "checkpoint" in health.detail


# --- Fabrika ---


def test_factory_returns_ollama_when_configured(monkeypatch) -> None:
    from app.core import config

    settings = config.get_settings()
    monkeypatch.setattr(settings, "text_provider", "ollama")
    get_text_provider.cache_clear()
    try:
        provider = get_text_provider()
        assert isinstance(provider, OllamaTextProvider)
    finally:
        get_text_provider.cache_clear()


# --- API (dependency override ile) ---


class _StubText(TextProvider):
    name = "stub"

    def generate(self, prompt, **kwargs) -> TextResult:  # noqa: ANN003
        return TextResult(text="stub metin", model="stub")

    def health(self) -> ProviderHealth:
        return ProviderHealth("stub", True, True, "ok")


class _StubImage(ImageProvider):
    name = "stub"

    def generate(self, prompt, **kwargs) -> ImageResult:  # noqa: ANN003
        return ImageResult(images=[b"x"], prompt=prompt)

    def health(self) -> ProviderHealth:
        return ProviderHealth("stub", True, True, "ok")


def test_providers_status_endpoint(client) -> None:
    app.dependency_overrides[get_text_provider] = lambda: _StubText()
    app.dependency_overrides[get_image_provider] = lambda: _StubImage()
    try:
        response = client.get("/api/v1/providers/status")
    finally:
        app.dependency_overrides.pop(get_text_provider, None)
        app.dependency_overrides.pop(get_image_provider, None)

    assert response.status_code == 200
    body = response.json()
    assert body["text"]["reachable"] is True
    assert body["image"]["name"] == "stub"


def test_text_generate_endpoint(client) -> None:
    app.dependency_overrides[get_text_provider] = lambda: _StubText()
    try:
        response = client.post(
            "/api/v1/providers/text/generate", json={"prompt": "merhaba"}
        )
    finally:
        app.dependency_overrides.pop(get_text_provider, None)

    assert response.status_code == 200
    assert response.json()["text"] == "stub metin"
