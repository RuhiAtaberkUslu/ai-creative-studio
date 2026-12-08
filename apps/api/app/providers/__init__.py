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
    VisionProvider,
)
from app.providers.image import ComfyUIImageProvider, NoopImageProvider
from app.providers.text import NoopTextProvider, OllamaTextProvider, OpenRouterTextProvider
from app.providers.video import NoopVideoProvider, OpenRouterVideoProvider
from app.providers.vision import NoopVisionProvider, OllamaVisionProvider

__all__ = [
    "ImageProvider",
    "ImageResult",
    "ProviderHealth",
    "TextProvider",
    "TextResult",
    "VideoProvider",
    "VideoResult",
    "VisionProvider",
    "get_image_provider",
    "get_text_provider",
    "get_video_provider",
    "get_vision_provider",
    "text_provider_from_settings",
    "text_provider_for_brain",
    "image_provider_from_settings",
]


def text_provider_from_settings(provider_settings: dict | None = None) -> TextProvider:
    """Kiracı sağlayıcı ayarına göre metin sağlayıcısı döndürür.

    Anahtarlar kiracı ayarında TUTULMAZ; yalnızca sağlayıcı/model seçimi gelir,
    anahtar global ortam değişkeninden okunur. Seçim uç kullanıcıya gösterilmez.
    """
    settings = get_settings()
    cfg = provider_settings or {}
    kind = str(cfg.get("text_provider") or settings.text_provider).lower()
    model = cfg.get("text_model") or None
    if kind == "openrouter":
        return OpenRouterTextProvider(
            base_url=settings.openrouter_base_url,
            api_key=settings.openrouter_api_key,
            model=model or settings.openrouter_text_model,
        )
    if kind == "ollama":
        return OllamaTextProvider(
            base_url=settings.ollama_base_url,
            model=model or settings.ollama_model,
            timeout=settings.ollama_timeout_seconds,
            num_ctx=settings.ollama_num_ctx,
            top_p=settings.ollama_top_p,
            top_k=settings.ollama_top_k,
        )
    return NoopTextProvider()


@lru_cache
def get_text_provider() -> TextProvider:
    return text_provider_from_settings(None)


def text_provider_for_brain(provider_settings: dict | None = None) -> TextProvider:
    """Akıl gerektiren metin işleri (sohbet, plan, brief, storyboard) için sağlayıcı.

    ``CHAT_PROVIDER=openrouter`` ise güçlü bulut modeli; değilse yerel seçim.
    Görsel/video üretimi bundan etkilenmez (yerelde kalır).
    """
    settings = get_settings()
    if settings.chat_provider.lower() == "openrouter":
        return OpenRouterTextProvider(
            base_url=settings.openrouter_base_url,
            api_key=settings.openrouter_api_key,
            model=settings.chat_model or settings.openrouter_text_model,
        )
    return text_provider_from_settings(provider_settings)


def image_provider_from_settings(provider_settings: dict | None = None) -> ImageProvider:
    """Kiracı sağlayıcı ayarına göre görsel sağlayıcısı döndürür."""
    settings = get_settings()
    cfg = provider_settings or {}
    default_kind = "comfyui" if settings.comfyui_enabled else "disabled"
    kind = str(cfg.get("image_provider") or default_kind).lower()
    if kind == "comfyui":
        return ComfyUIImageProvider(
            base_url=settings.comfyui_base_url,
            workflow_name=settings.comfyui_default_workflow,
        )
    return NoopImageProvider()


@lru_cache
def get_image_provider() -> ImageProvider:
    return image_provider_from_settings(None)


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


@lru_cache
def get_vision_provider() -> VisionProvider:
    settings = get_settings()
    if settings.ollama_vision_model:
        return OllamaVisionProvider(
            base_url=settings.ollama_base_url,
            model=settings.ollama_vision_model,
        )
    return NoopVisionProvider()
