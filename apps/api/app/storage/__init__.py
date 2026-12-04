"""Depolama arka ucu seçimi."""

from functools import lru_cache

from app.core.config import get_settings
from app.storage.base import StorageBackend
from app.storage.local import LocalStorage


@lru_cache
def get_storage() -> StorageBackend:
    """Yapılandırmaya göre depolama arka ucunu döndürür."""

    settings = get_settings()
    if settings.storage_backend == "local":
        return LocalStorage(settings.storage_root)
    raise ValueError(f"Desteklenmeyen depolama arka ucu: {settings.storage_backend}")
