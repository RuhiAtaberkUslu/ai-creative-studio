"""Metin sağlayıcıları."""

from app.providers.text.noop import NoopTextProvider
from app.providers.text.ollama import OllamaTextProvider

__all__ = ["NoopTextProvider", "OllamaTextProvider"]
