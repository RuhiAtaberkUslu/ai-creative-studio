"""Sağlayıcı durumu ve doğrudan üretim uç noktaları.

Bu uç noktalar sağlayıcıların gerçekten çalıştığını doğrulamak içindir.
Yapılandırılmamış sağlayıcı 409 (``provider_not_configured``) döndürür.
"""

from fastapi import APIRouter, Depends

from app.providers import (
    ImageProvider,
    TextProvider,
    VideoProvider,
    get_image_provider,
    get_text_provider,
    get_video_provider,
)
from app.providers.base import ProviderHealth
from app.schemas.provider import (
    ProvidersStatus,
    ProviderStatus,
    TextGenerateRequest,
    TextGenerateResponse,
)

router = APIRouter(prefix="/providers", tags=["providers"])


def _to_status(health: ProviderHealth) -> ProviderStatus:
    return ProviderStatus(
        name=health.name,
        configured=health.configured,
        reachable=health.reachable,
        detail=health.detail,
    )


@router.get("/status", response_model=ProvidersStatus)
def providers_status(
    text_provider: TextProvider = Depends(get_text_provider),
    image_provider: ImageProvider = Depends(get_image_provider),
    video_provider: VideoProvider = Depends(get_video_provider),
) -> ProvidersStatus:
    return ProvidersStatus(
        text=_to_status(text_provider.health()),
        image=_to_status(image_provider.health()),
        video=_to_status(video_provider.health()),
    )


@router.post("/text/generate", response_model=TextGenerateResponse)
def text_generate(
    data: TextGenerateRequest,
    provider: TextProvider = Depends(get_text_provider),
) -> TextGenerateResponse:
    result = provider.generate(
        data.prompt,
        system=data.system,
        temperature=data.temperature,
        max_tokens=data.max_tokens,
    )
    return TextGenerateResponse(text=result.text, model=result.model)
