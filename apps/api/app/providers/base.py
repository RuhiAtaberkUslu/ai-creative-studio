"""AI sağlayıcı arayüzleri.

Sağlayıcıdan bağımsız sözleşmeler. Somut sağlayıcılar (Ollama, ComfyUI vb.)
bu arayüzleri doldurur; çekirdek kod değişmeden yeni sağlayıcı eklenebilir.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class TextResult:
    text: str
    model: str
    raw: dict = field(default_factory=dict)


@dataclass
class ImageResult:
    images: list[bytes]
    prompt: str
    model: str = "comfyui"
    raw: dict = field(default_factory=dict)


@dataclass
class VideoResult:
    videos: list[bytes]  # mp4/webm baytları
    prompt: str
    model: str = "video"
    raw: dict = field(default_factory=dict)


@dataclass
class ProviderHealth:
    name: str
    configured: bool
    reachable: bool
    detail: str = ""


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict = field(default_factory=dict)


@dataclass
class ChatResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw: dict = field(default_factory=dict)


class TextProvider(ABC):
    name: str

    @abstractmethod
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
        """Metin üretir. Yapılandırma yoksa ``ProviderNotConfigured`` fırlatır."""

    def chat(
        self,
        messages: list[dict],
        *,
        tools: list[dict] | None = None,
        temperature: float = 0.4,
    ) -> ChatResponse:
        """Tool-calling destekli çok-turlu sohbet. Destek yoksa hata fırlatır."""
        from app.core.errors import ProviderNotConfigured

        raise ProviderNotConfigured(
            f"{self.name} sağlayıcısı tool-calling (chat) desteklemiyor."
        )

    @abstractmethod
    def health(self) -> ProviderHealth:
        """Sağlayıcının yapılandırma ve erişilebilirlik durumunu döndürür."""


class ImageProvider(ABC):
    name: str

    @abstractmethod
    def generate(
        self,
        prompt: str,
        *,
        width: int = 1024,
        height: int = 1024,
        seed: int | None = None,
        negative_prompt: str | None = None,
    ) -> ImageResult:
        """Görsel üretir. Yapılandırma yoksa ``ProviderNotConfigured`` fırlatır."""

    @abstractmethod
    def health(self) -> ProviderHealth:
        """Sağlayıcının yapılandırma ve erişilebilirlik durumunu döndürür."""


class VideoProvider(ABC):
    name: str
    @abstractmethod
    def generate(
        self,
        prompt: str,
        *,
        image_bytes: bytes | None = None,
        duration_seconds: int = 5,
        width: int = 1080,
        height: int = 1920,
    ) -> VideoResult:
        """Video üretir (fotoğraftan/ metinden). Yapılandırma yoksa
        ``ProviderNotConfigured`` fırlatır."""

    @abstractmethod
    def health(self) -> ProviderHealth:
        """Sağlayıcının yapılandırma ve erişilebilirlik durumunu döndürür."""


class VisionProvider(ABC):
    """Görseli betimleyen (görü) sağlayıcı — marka referans analizi için."""

    name: str

    @abstractmethod
    def describe(self, image_bytes: bytes, *, prompt: str | None = None) -> str:
        """Görseli kısa metinle betimler. Yapılandırma yoksa
        ``ProviderNotConfigured`` fırlatır."""
