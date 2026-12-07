"""Yapılandırılmamış metin sağlayıcısı.

Üretim istenirse ``ProviderNotConfigured`` fırlatır — asla sahte metin üretmez.
"""

from app.core.errors import ProviderNotConfigured
from app.providers.base import ProviderHealth, TextProvider, TextResult


class NoopTextProvider(TextProvider):
    name = "disabled"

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
        raise ProviderNotConfigured(
            "Metin sağlayıcısı yapılandırılmadı (TEXT_PROVIDER)."
        )

    def health(self) -> ProviderHealth:
        return ProviderHealth(self.name, configured=False, reachable=False, detail="kapalı")
