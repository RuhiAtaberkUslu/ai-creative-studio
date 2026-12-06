"""AI sağlayıcı fabrikaları.

Yapılandırmaya göre somut sağlayıcı döner. Somut sağlayıcı `ProviderNotConfigured`
fırlatabilir; asla sahte üretim yapılmaz.
"""

from functools import lru_cache

from app.core.config import get_settings
from app.providers.base import (
    ImageProvider,
    ImageResult,
    ProviderHealth,
    TextProvider,
    TextResult,
    VideoProvider,
    VideoResult,
)
from app.providers.image import ComfyUIImageProvider, NoopImageProvider
from app.providers.text import NoopTextProvider, OllamaTextProvider
from app.providers.video import NoopVideoProvider, OpenRouterVideoProvider

__all__ = [
    "ImageProvider",
    "ImageResult",
    "ProviderHealth",
    "TextProvider",
    "TextResult",
    "VideoProvider",
    "VideoResult",
    "get_image_provider",
    "get_text_provider",
    "get_video_provider",
]


@lru_cache
def get_text_provider() -> TextProvider:
    settings = get_settings()
    if settings.text_provider == "ollama":
        return OllamaTextProvider(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            timeout=settings.ollama_timeout_seconds,
            num_ctx=settings.ollama_num_ctx,
            top_p=settings.ollama_top_p,
            top_k=settings.ollama_top_k,
        )
    return NoopTextProvider()


@lru_cache
def get_image_provider() -> ImageProvider:
    settings = get_settings()
    if settings.comfyui_enabled:
        return ComfyUIImageProvider(
            base_url=settings.comfyui_base_url,
            workflow_name=settings.comfyui_default_workflow,
        )
    return NoopImageProvider()


@lru_cache
def get_video_provider() -> VideoProvider:
    settings = get_settings()
    if settings.video_enabled and settings.video_provider == "openrouter" and settings.openrouter_api_key:
        return OpenRouterVideoProvider(
            base_url=settings.openrouter_base_url,
            api_key=settings.openrouter_api_key,
            model=settings.openrouter_video_model,
        )
    # Kapalı / anahtar yoksa: sahte video üretilmez.
    return NoopVideoProvider()
