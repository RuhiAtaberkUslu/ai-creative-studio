"""Depolama arka ucu arayüzü.

İlk sürümde yalnızca yerel dosya sistemi kullanılır; ileride S3 uyumlu bir
implementasyon aynı arayüzü doldurur ve çağıran kod değişmez.
"""

from abc import ABC, abstractmethod
from pathlib import Path


class StorageError(Exception):
    """Depolama katmanı hatalarının taban sınıfı."""


class FileAlreadyExistsError(StorageError):
    """Aynı anahtar zaten var ve üzerine yazma kapalı.

    Orijinal dosyaların AI çıktılarıyla ezilmesini engellemek için kullanılır.
    """


class FileNotFoundInStorageError(StorageError):
    """İstenen anahtar depoda yok."""


class PathTraversalError(StorageError):
    """Kök dizin dışına çıkan anahtar reddedildi."""


class StorageBackend(ABC):
    @abstractmethod
    def save(self, storage_key: str, data: bytes, *, overwrite: bool = False) -> str:
        """Veriyi kaydeder ve anahtarı döndürür."""

    @abstractmethod
    def read(self, storage_key: str) -> bytes:
        """Veriyi okur."""

    @abstractmethod
    def delete(self, storage_key: str) -> None:
        """Anahtarı siler (yoksa sessizce geçer)."""

    @abstractmethod
    def exists(self, storage_key: str) -> bool:
        """Anahtar mevcut mu?"""

    @abstractmethod
    def path(self, storage_key: str) -> Path:
        """Fiziksel yolu döndürür (yerel backend için)."""
