"""Yapılandırılmamış görsel sağlayıcısı.

Üretim istenirse ``ProviderNotConfigured`` fırlatır — asla sahte görsel üretmez.
"""

from app.core.errors import ProviderNotConfigured
from app.providers.base import ImageProvider, ImageResult, ProviderHealth


class NoopImageProvider(ImageProvider):
    name = "disabled"

    def generate(
        self,
        prompt: str,
        *,
        width: int = 1024,
        height: int = 1024,
        seed: int | None = None,
        negative_prompt: str | None = None,
    ) -> ImageResult:
        raise ProviderNotConfigured(
            "Görsel sağlayıcısı yapılandırılmadı (COMFYUI_ENABLED)."
        )

    def health(self) -> ProviderHealth:
        return ProviderHealth(self.name, configured=False, reachable=False, detail="kapalı")
