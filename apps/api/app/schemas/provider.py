"""Sağlayıcı durum ve üretim şemaları."""

from pydantic import BaseModel, Field


class ProviderStatus(BaseModel):
    name: str
    configured: bool
    reachable: bool
    detail: str = ""


class ProvidersStatus(BaseModel):
    text: ProviderStatus
    image: ProviderStatus
    video: ProviderStatus


class TextGenerateRequest(BaseModel):
    prompt: str = Field(min_length=1)
    system: str | None = None
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=1)


class TextGenerateResponse(BaseModel):
    text: str
    model: str
