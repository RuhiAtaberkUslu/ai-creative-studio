"""Yerel Ollama görü (vision) sağlayıcısı.

``/api/chat`` uç noktasına base64 görsel gönderir; kısa bir betim döndürür.
Model yoksa ``ProviderNotConfigured`` fırlatır.
"""

from __future__ import annotations

import base64
import contextlib

import httpx

from app.core.errors import ProviderNotConfigured, ProviderUnavailable
from app.providers.base import ProviderHealth, VisionProvider

DEFAULT_PROMPT = (
    "Describe this social media design in 1-2 sentences. Cover: overall style, "
    "dominant colors, layout (where text/logo sit), typography, and mood. "
    "Be concrete and concise. Answer in English."
)


class OllamaVisionProvider(VisionProvider):
    name = "ollama-vision"

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout: float = 300.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._client = client

    def _client_ctx(self) -> contextlib.AbstractContextManager[httpx.Client]:
        if self._client is not None:
            return contextlib.nullcontext(self._client)
        return httpx.Client(timeout=self.timeout)

    def describe(self, image_bytes: bytes, *, prompt: str | None = None) -> str:
        if not self.model:
            raise ProviderNotConfigured("Ollama görü modeli tanımlı değil (OLLAMA_VISION_MODEL).")
        image_b64 = base64.b64encode(image_bytes).decode("ascii")
        payload = {
            "model": self.model,
            "messages": [
                {"role": "user", "content": prompt or DEFAULT_PROMPT, "images": [image_b64]}
            ],
            "stream": False,
            "options": {"temperature": 0.2},
        }
        with self._client_ctx() as client:
            try:
                response = client.post(f"{self.base_url}/api/chat", json=payload)
            except httpx.HTTPError as exc:
                raise ProviderUnavailable(f"Ollama'ya ulaşılamadı: {exc}") from exc
        if response.status_code != 200:
            raise ProviderUnavailable(
                f"Ollama görü hatası (HTTP {response.status_code}): {response.text[:200]}"
            )
        content = (response.json().get("message", {}).get("content") or "").strip()
        if not content:
            raise ProviderUnavailable("Ollama görü boş yanıt döndürdü.")
        return content

    def health(self) -> ProviderHealth:
        configured = bool(self.model)
        try:
            with self._client_ctx() as client:
                response = client.get(f"{self.base_url}/api/tags")
        except Exception as exc:  # noqa: BLE001 - durum raporu
            return ProviderHealth(self.name, configured, False, type(exc).__name__)
        reachable = response.status_code == 200
        detail = f"model: {self.model}" if reachable else f"HTTP {response.status_code}"
        return ProviderHealth(self.name, configured, reachable, detail)
