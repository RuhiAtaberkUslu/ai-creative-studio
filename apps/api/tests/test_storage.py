"""Depolama arka ucu testleri."""

import pytest

from app.storage.base import (
    FileAlreadyExistsError,
    FileNotFoundInStorageError,
    PathTraversalError,
)
from app.storage.local import LocalStorage


def test_save_read_exists_delete(tmp_path) -> None:
    storage = LocalStorage(tmp_path)
    storage.save("originals/a.txt", b"hello")

    assert storage.exists("originals/a.txt")
    assert storage.read("originals/a.txt") == b"hello"

    storage.delete("originals/a.txt")
    assert not storage.exists("originals/a.txt")


def test_overwrite_refused_by_default(tmp_path) -> None:
    storage = LocalStorage(tmp_path)
    storage.save("originals/a.txt", b"one")

    with pytest.raises(FileAlreadyExistsError):
        storage.save("originals/a.txt", b"two")

    # Açıkça izin verilirse üzerine yazılır.
    storage.save("originals/a.txt", b"two", overwrite=True)
    assert storage.read("originals/a.txt") == b"two"


def test_path_traversal_rejected(tmp_path) -> None:
    storage = LocalStorage(tmp_path / "root")
    with pytest.raises(PathTraversalError):
        storage.save("../evil.txt", b"x")


def test_read_missing_raises(tmp_path) -> None:
    storage = LocalStorage(tmp_path)
    with pytest.raises(FileNotFoundInStorageError):
        storage.read("yok.txt")
