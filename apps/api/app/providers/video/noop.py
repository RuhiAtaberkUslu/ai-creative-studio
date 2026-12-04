"""Yapılandırılmamış video sağlayıcısı.

Üretim istenirse ``ProviderNotConfigured`` fırlatır — asla sahte video üretmez.
"""

from app.core.errors import ProviderNotConfigured
from app.providers.base import ProviderHealth, VideoProvider, VideoResult


class NoopVideoProvider(VideoProvider):
    name = "disabled"

    def generate(
        self,
        prompt: str,
        *,
        image_bytes: bytes | None = None,
        duration_seconds: int = 5,
        width: int = 1080,
        height: int = 1920,
    ) -> VideoResult:
        raise ProviderNotConfigured(
            "Video sağlayıcısı yapılandırılmadı (VIDEO_PROVIDER)."
        )

    def health(self) -> ProviderHealth:
        return ProviderHealth(self.name, configured=False, reachable=False, detail="kapalı")
