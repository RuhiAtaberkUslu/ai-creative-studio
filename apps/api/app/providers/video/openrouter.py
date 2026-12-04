"""OpenRouter bulut video sağlayıcısı.

Asenkron akış: ``POST /api/v1/videos`` → job + ``polling_url``; poll → ``unsigned_urls``;
indir (API anahtarıyla). Anahtar yoksa ``ProviderNotConfigured``.
"""

from __future__ import annotations

import contextlib
import time

import httpx

from app.core.errors import ProviderNotConfigured, ProviderUnavailable
from app.providers.base import ProviderHealth, VideoProvider, VideoResult


class OpenRouterVideoProvider(VideoProvider):
    name = "openrouter"

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 600.0,
        poll_interval: float = 12.0,
        max_wait: float = 900.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.poll_interval = poll_interval
        self.max_wait = max_wait
        self._client = client

    def _client_ctx(self) -> contextlib.AbstractContextManager[httpx.Client]:
        if self._client is not None:
            return contextlib.nullcontext(self._client)
        return httpx.Client(timeout=self.timeout)

    def _check_configured(self) -> None:
        if not self.api_key:
            raise ProviderNotConfigured("OpenRouter API anahtarı yok (OPENROUTER_API_KEY).")
        if not self.model:
            raise ProviderNotConfigured("OpenRouter video modeli tanımlı değil.")

    @staticmethod
    def _aspect(width: int, height: int) -> str:
        from math import gcd

        divisor = gcd(width, height) or 1
        return f"{width // divisor}:{height // divisor}"

    def generate(
        self,
        prompt: str,
        *,
        image_bytes: bytes | None = None,
        duration_seconds: int = 5,
        width: int = 1080,
        height: int = 1920,
    ) -> VideoResult:
        self._check_configured()
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": self.model,
            "prompt": prompt,
            "duration": int(duration_seconds),
            "aspect_ratio": self._aspect(width, height),
        }

        with self._client_ctx() as client:
            try:
                submit = client.post(f"{self.base_url}/videos", json=payload, headers=headers)
            except httpx.HTTPError as exc:
                raise ProviderUnavailable(f"OpenRouter'a ulaşılamadı: {exc}") from exc
            if submit.status_code != 200:
                raise ProviderUnavailable(
                    f"OpenRouter /videos HTTP {submit.status_code}: {submit.text[:200]}"
                )
            data = submit.json()
            job_id = data.get("id")
            polling_url = data.get("polling_url") or f"{self.base_url}/videos/{job_id}"

            deadline = time.monotonic() + self.max_wait
            result = data
            while result.get("status") not in ("completed", "failed", "cancelled", "expired"):
                if time.monotonic() >= deadline:
                    raise ProviderUnavailable("OpenRouter video zaman aşımı.")
                time.sleep(self.poll_interval)
                poll = client.get(polling_url, headers=headers)
                if poll.status_code != 200:
                    raise ProviderUnavailable(f"OpenRouter poll HTTP {poll.status_code}.")
                result = poll.json()

            if result.get("status") != "completed":
                raise ProviderUnavailable(
                    f"OpenRouter video tamamlanmadı: {result.get('status')}"
                )

            urls = result.get("unsigned_urls") or []
            if not urls:
                raise ProviderUnavailable("OpenRouter video URL'i döndürmedi.")
            download = client.get(urls[0], headers=headers)
            if download.status_code != 200:
                raise ProviderUnavailable(f"OpenRouter indirme HTTP {download.status_code}.")

        return VideoResult(videos=[download.content], prompt=prompt, model=self.model, raw=result)

    def health(self) -> ProviderHealth:
        configured = bool(self.api_key and self.model)
        if not configured:
            return ProviderHealth(self.name, False, False, "anahtar/model yok")
        try:
            with self._client_ctx() as client:
                response = client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
        except Exception as exc:  # noqa: BLE001
            return ProviderHealth(self.name, configured, False, type(exc).__name__)
        reachable = response.status_code == 200
        detail = f"model: {self.model}" if reachable else f"HTTP {response.status_code}"
        return ProviderHealth(self.name, configured, reachable, detail)
