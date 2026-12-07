"""Yapılandırılmamış görü sağlayıcısı."""

from __future__ import annotations

from app.core.errors import ProviderNotConfigured
from app.providers.base import ProviderHealth, VisionProvider


class NoopVisionProvider(VisionProvider):
    name = "disabled"

    def describe(self, image_bytes: bytes, *, prompt: str | None = None) -> str:
        raise ProviderNotConfigured(
            "Görü sağlayıcısı yapılandırılmadı (OLLAMA_VISION_MODEL)."
        )

    def health(self) -> ProviderHealth:
        return ProviderHealth(self.name, configured=False, reachable=False, detail="kapalı")
