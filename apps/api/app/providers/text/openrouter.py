"""OpenRouter bulut metin sağlayıcısı.

``POST /chat/completions`` üzerinden çalışır. Anahtar yalnızca ortam
değişkeninden gelir (``OPENROUTER_API_KEY``); yoksa ``ProviderNotConfigured``
fırlatır, sahte metin üretmez. Yerel Ollama varsayılandır; bu sağlayıcı yönetici
ayarıyla etkinleşir.
"""

from __future__ import annotations

import contextlib
import json

import httpx

from app.core.errors import ProviderNotConfigured, ProviderUnavailable
from app.providers.base import (
    ChatResponse,
    ProviderHealth,
    TextProvider,
    TextResult,
    ToolCall,
)


class OpenRouterTextProvider(TextProvider):
    name = "openrouter"

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 300.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self._client = client

    def _client_ctx(self) -> contextlib.AbstractContextManager[httpx.Client]:
        if self._client is not None:
            return contextlib.nullcontext(self._client)
        return httpx.Client(timeout=self.timeout)

    def _check_configured(self) -> None:
        if not self.api_key:
            raise ProviderNotConfigured("OpenRouter API anahtarı yok (OPENROUTER_API_KEY).")
        if not self.model:
            raise ProviderNotConfigured("OpenRouter metin modeli tanımlı değil.")

    @staticmethod
    def _sanitize(messages: list[dict]) -> list[dict]:
        """OpenAI formatı: tool_call ``arguments`` JSON STRING olmalı."""
        out: list[dict] = []
        for message in messages:
            item = dict(message)
            if item.get("tool_calls"):
                fixed = []
                for call in item["tool_calls"]:
                    fn = dict(call.get("function") or {})
                    args = fn.get("arguments")
                    if not isinstance(args, str):
                        args = json.dumps(args or {}, ensure_ascii=False)
                    fn["arguments"] = args
                    fixed.append({**call, "type": "function", "function": fn})
                item["tool_calls"] = fixed
            out.append(item)
        return out

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        json_format: bool = False,
        think: bool | None = None,
    ) -> TextResult:
        self._check_configured()
        messages: list[dict] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload: dict = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        if json_format:
            payload["response_format"] = {"type": "json_object"}

        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        with self._client_ctx() as client:
            try:
                response = client.post(
                    f"{self.base_url}/chat/completions", json=payload, headers=headers
                )
            except httpx.HTTPError as exc:
                raise ProviderUnavailable(f"OpenRouter'a ulaşılamadı: {exc}") from exc

        if response.status_code != 200:
            raise ProviderUnavailable(
                f"OpenRouter hata döndürdü (HTTP {response.status_code}): {response.text[:200]}"
            )

        data = response.json()
        choices = data.get("choices") or []
        content = ""
        if choices:
            content = (choices[0].get("message", {}).get("content") or "").strip()
        if not content:
            raise ProviderUnavailable("OpenRouter boş yanıt döndürdü.")
        return TextResult(text=content, model=self.model, raw=data)

    def chat(
        self,
        messages: list[dict],
        *,
        tools: list[dict] | None = None,
        temperature: float = 0.4,
    ) -> ChatResponse:
        self._check_configured()
        payload: dict = {
            "model": self.model,
            "messages": self._sanitize(messages),
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        with self._client_ctx() as client:
            try:
                response = client.post(
                    f"{self.base_url}/chat/completions", json=payload, headers=headers
                )
            except httpx.HTTPError as exc:
                raise ProviderUnavailable(f"OpenRouter'a ulaşılamadı: {exc}") from exc
        if response.status_code != 200:
            raise ProviderUnavailable(
                f"OpenRouter hata döndürdü (HTTP {response.status_code}): {response.text[:200]}"
            )
        data = response.json()
        choices = data.get("choices") or []
        message = choices[0].get("message", {}) if choices else {}
        text = (message.get("content") or "").strip()
        calls: list[ToolCall] = []
        for i, call in enumerate(message.get("tool_calls") or []):
            fn = call.get("function") or {}
            args = fn.get("arguments")
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {"_raw": args}
            if not isinstance(args, dict):
                args = {}
            calls.append(
                ToolCall(id=str(call.get("id") or f"call_{i}"), name=fn.get("name") or "", arguments=args)
            )
        return ChatResponse(text=text, tool_calls=calls, raw=data)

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
        except Exception as exc:  # noqa: BLE001 - durum raporu
            return ProviderHealth(self.name, configured, False, type(exc).__name__)
        reachable = response.status_code == 200
        detail = f"model: {self.model}" if reachable else f"HTTP {response.status_code}"
        return ProviderHealth(self.name, configured, reachable, detail)
