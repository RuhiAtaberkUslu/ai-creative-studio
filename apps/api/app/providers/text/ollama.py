"""Yerel Ollama metin sağlayıcısı."""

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


class OllamaTextProvider(TextProvider):
    name = "ollama"

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout: float = 300.0,
        think: bool = False,
        num_ctx: int = 8192,
        top_p: float = 0.9,
        top_k: int = 40,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.think = think
        self.num_ctx = num_ctx
        self.top_p = top_p
        self.top_k = top_k
        self._client = client

    def _client_ctx(self) -> contextlib.AbstractContextManager[httpx.Client]:
        if self._client is not None:
            return contextlib.nullcontext(self._client)
        return httpx.Client(timeout=self.timeout)

    @staticmethod
    def _sanitize(messages: list[dict]) -> list[dict]:
        """Ollama formatına uyarlar: tool mesajında tool_call_id olmaz; tool_call
        ``arguments`` bir OBJE olmalı (JSON string değil)."""
        out: list[dict] = []
        for message in messages:
            item = dict(message)
            item.pop("tool_call_id", None)
            if item.get("tool_calls"):
                fixed = []
                for call in item["tool_calls"]:
                    fn = dict(call.get("function") or {})
                    args = fn.get("arguments")
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except ValueError:
                            args = {"_raw": args}
                    fn["arguments"] = args if isinstance(args, dict) else {}
                    fixed.append({"function": fn})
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
        if not self.model:
            raise ProviderNotConfigured("Ollama modeli tanımlı değil (OLLAMA_MODEL).")

        effective_think = self.think if think is None else think

        # qwen3 gibi modellerde düşünme (thinking) çıktısı ayrı tutulur ve
        # ``/no_think`` yumuşak anahtarıyla yalnızca nihai yanıt alınır.
        user_content = prompt
        if not effective_think and "qwen" in self.model.lower() and "/no_think" not in prompt:
            user_content = f"{prompt} /no_think"

        messages: list[dict] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": user_content})

        options: dict = {
            "temperature": temperature,
            "num_ctx": self.num_ctx,
            "top_p": self.top_p,
            "top_k": self.top_k,
        }
        # Yapılandırılmış çıktı (JSON şeması) istenirse Ollama'ya format bildir.
        if json_format:
            options["format"] = "json"
        # Düşünme tokenları da bütçeden harcanır. Sınır verilmezse model
        # bitene kadar çalışır (doğru sonuç için önerilen). Sınır verilirse
        # düşünme için ek pay bırakılır.
        if max_tokens:
            options["num_predict"] = max_tokens + 2048

        payload: dict = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": options,
        }
        if effective_think:
            payload["think"] = True

        with self._client_ctx() as client:
            try:
                response = client.post(f"{self.base_url}/api/chat", json=payload)
            except httpx.HTTPError as exc:
                raise ProviderUnavailable(f"Ollama'ya ulaşılamadı: {exc}") from exc

        if response.status_code != 200:
            raise ProviderUnavailable(
                f"Ollama hata döndürdü (HTTP {response.status_code}): "
                f"{response.text[:200]}"
            )

        data = response.json()
        content = (data.get("message", {}).get("content") or "").strip()
        if not content:
            raise ProviderUnavailable(
                "Ollama boş yanıt döndürdü (düşünme bütçesi yetersiz olabilir)."
            )
        return TextResult(text=content, model=self.model, raw=data)

    def chat(
        self,
        messages: list[dict],
        *,
        tools: list[dict] | None = None,
        temperature: float = 0.4,
    ) -> ChatResponse:
        if not self.model:
            raise ProviderNotConfigured("Ollama modeli tanımlı değil (OLLAMA_MODEL).")
        payload: dict = {
            "model": self.model,
            "messages": self._sanitize(messages),
            "stream": False,
            "options": {"temperature": temperature, "num_ctx": self.num_ctx},
        }
        if tools:
            payload["tools"] = tools
        with self._client_ctx() as client:
            try:
                response = client.post(f"{self.base_url}/api/chat", json=payload)
            except httpx.HTTPError as exc:
                raise ProviderUnavailable(f"Ollama'ya ulaşılamadı: {exc}") from exc
        if response.status_code != 200:
            raise ProviderUnavailable(
                f"Ollama hata döndürdü (HTTP {response.status_code}): {response.text[:200]}"
            )
        data = response.json()
        message = data.get("message", {}) or {}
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
        configured = bool(self.model)
        try:
            with self._client_ctx() as client:
                response = client.get(f"{self.base_url}/api/tags")
        except Exception as exc:  # noqa: BLE001 - durum raporu
            return ProviderHealth(self.name, configured, False, type(exc).__name__)

        if response.status_code != 200:
            return ProviderHealth(
                self.name, configured, False, f"HTTP {response.status_code}"
            )

        models = [m.get("name") for m in response.json().get("models", [])]
        detail = f"{len(models)} model yüklü"
        if self.model and self.model not in models:
            detail += f"; '{self.model}' yüklü değil"
        return ProviderHealth(self.name, configured, True, detail)
