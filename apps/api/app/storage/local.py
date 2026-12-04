"""Yerel dosya sistemi depolama arka ucu."""

from pathlib import Path

from app.storage.base import (
    FileAlreadyExistsError,
    FileNotFoundInStorageError,
    PathTraversalError,
    StorageBackend,
)


class LocalStorage(StorageBackend):
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, storage_key: str) -> Path:
        # Kök dizin dışına çıkan anahtarları (../..) reddet.
        candidate = (self.root / storage_key).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise PathTraversalError(f"Geçersiz depolama anahtarı: {storage_key}")
        return candidate

    def save(self, storage_key: str, data: bytes, *, overwrite: bool = False) -> str:
        target = self._resolve(storage_key)
        if target.exists() and not overwrite:
            raise FileAlreadyExistsError(
                f"Dosya zaten var, üzerine yazılmadı: {storage_key}"
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return storage_key

    def read(self, storage_key: str) -> bytes:
        target = self._resolve(storage_key)
        if not target.exists():
            raise FileNotFoundInStorageError(storage_key)
        return target.read_bytes()

    def delete(self, storage_key: str) -> None:
        target = self._resolve(storage_key)
        if target.exists():
            target.unlink()

    def exists(self, storage_key: str) -> bool:
        return self._resolve(storage_key).exists()

    def path(self, storage_key: str) -> Path:
        return self._resolve(storage_key)
