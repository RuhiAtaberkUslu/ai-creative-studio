"""Medya servisi ve API testleri."""

import io
import random

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.core import config
from app.core.errors import ValidationError
from app.main import app
from app.services.media import save_upload
from app.storage import get_storage
from app.storage.local import LocalStorage


def make_png(size: tuple[int, int] = (800, 600), unique: bool = True) -> bytes:
    """Benzersiz PNG üretir; ``unique=False`` sabit içerik verir."""

    color = (
        (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))
        if unique
        else (200, 50, 50)
    )
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


# --- Servis testleri (ayrı test DB + geçici depolama) ---


def test_save_image_generates_thumbnail(session: Session, tmp_path) -> None:
    storage = LocalStorage(tmp_path)
    record, deduplicated = save_upload(
        session,
        storage,
        data=make_png((800, 600)),
        filename="tur.png",
        content_type="image/png",
    )

    assert deduplicated is False
    assert record.category == "image"
    assert record.origin == "uploaded"
    assert (record.width, record.height) == (800, 600)
    assert record.checksum
    assert record.storage_key.startswith("originals/")
    assert storage.exists(record.storage_key)

    thumbnail_key = record.meta["thumbnail_key"]
    assert thumbnail_key.startswith("thumbs/")
    assert storage.exists(thumbnail_key)


def test_same_content_is_deduplicated(session: Session, tmp_path) -> None:
    storage = LocalStorage(tmp_path)
    data = make_png()

    first, dedup1 = save_upload(
        session, storage, data=data, filename="a.png", content_type="image/png"
    )
    second, dedup2 = save_upload(
        session, storage, data=data, filename="a.png", content_type="image/png"
    )

    assert dedup1 is False
    assert dedup2 is True
    assert first.id == second.id


def test_ai_generated_goes_to_generated_folder(session: Session, tmp_path) -> None:
    storage = LocalStorage(tmp_path)
    record, _ = save_upload(
        session,
        storage,
        data=make_png(),
        filename="ai.png",
        content_type="image/png",
        origin="ai_generated",
        source_provider="comfyui",
    )
    assert record.origin == "ai_generated"
    assert record.storage_key.startswith("generated/")
    assert record.source_provider == "comfyui"


def test_unsupported_type_rejected(session: Session, tmp_path) -> None:
    storage = LocalStorage(tmp_path)
    with pytest.raises(ValidationError):
        save_upload(
            session,
            storage,
            data=b"MZ\x90\x00",
            filename="virus.exe",
            content_type="application/x-msdownload",
        )


def test_corrupt_image_rejected(session: Session, tmp_path) -> None:
    storage = LocalStorage(tmp_path)
    with pytest.raises(ValidationError):
        save_upload(
            session,
            storage,
            data=b"bu bir resim degil",
            filename="bozuk.png",
            content_type="image/png",
        )


def test_too_large_rejected(session: Session, tmp_path, monkeypatch) -> None:
    storage = LocalStorage(tmp_path)
    monkeypatch.setattr(config.get_settings(), "max_upload_mb", 0)
    with pytest.raises(ValidationError):
        save_upload(
            session, storage, data=make_png(), filename="b.png", content_type="image/png"
        )


def test_invalid_origin_rejected(session: Session, tmp_path) -> None:
    storage = LocalStorage(tmp_path)
    with pytest.raises(ValidationError):
        save_upload(
            session,
            storage,
            data=make_png(),
            filename="a.png",
            content_type="image/png",
            origin="gecersiz",
        )


# --- API testleri (uç noktalar + geçici depolama) ---


@pytest.fixture()
def client(tmp_path):
    app.dependency_overrides[get_storage] = lambda: LocalStorage(tmp_path)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_upload_fetch_and_delete_via_api(client: TestClient) -> None:
    files = {"file": ("tur.png", make_png(), "image/png")}
    response = client.post("/api/v1/media/upload", files=files)

    assert response.status_code == 201
    body = response.json()
    assert body["deduplicated"] is False
    media_id = body["media_file"]["id"]
    assert body["media_file"]["origin"] == "uploaded"
    assert body["thumbnail_key"]

    content = client.get(f"/api/v1/media/{media_id}/content")
    assert content.status_code == 200
    assert content.headers["content-type"].startswith("image/")

    thumbnail = client.get(f"/api/v1/media/{media_id}/thumbnail")
    assert thumbnail.status_code == 200

    listing = client.get("/api/v1/media", params={"origin": "uploaded"})
    assert listing.status_code == 200
    assert listing.json()["total"] >= 1

    # Test sonrası temizlik (gerçek DB'yi kirletmemek için).
    deleted = client.delete(f"/api/v1/media/{media_id}")
    assert deleted.status_code == 204


def test_upload_rejects_unsupported_file(client: TestClient) -> None:
    files = {"file": ("x.exe", b"MZ\x90\x00", "application/x-msdownload")}
    response = client.post("/api/v1/media/upload", files=files)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_upload_rejects_corrupt_image(client: TestClient) -> None:
    """Bozuk görsel 500 değil, temiz 422 dönmeli (regresyon)."""

    files = {"file": ("bozuk.png", b"bu bir resim degil", "image/png")}
    response = client.post("/api/v1/media/upload", files=files)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
