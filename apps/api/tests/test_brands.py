"""Brand Intelligence testleri (servis + API)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from _helpers import make_png
from app.schemas.brand import BrandCreate, ColorEntry
from app.services.brand import create_brand, slugify
from pydantic import ValidationError as PydanticValidationError


# --- Servis testleri ---


def test_slugify_handles_turkish_characters() -> None:
    assert slugify("Kapadokya & Göreme Turu") == "kapadokya-goreme-turu"
    assert slugify("İstanbul Şöleni") == "istanbul-soleni"


def test_create_brand_generates_unique_slug(session: Session) -> None:
    first = create_brand(session, BrandCreate(name="Ege Turu"))
    second = create_brand(session, BrandCreate(name="Ege Turu"))

    assert first.slug == "ege-turu"
    assert second.slug == "ege-turu-2"


def test_color_entry_rejects_invalid_hex() -> None:
    with pytest.raises(PydanticValidationError):
        ColorEntry(name="Kırmızı", hex="FF0000")  # # eksik
    with pytest.raises(PydanticValidationError):
        ColorEntry(name="Kırmızı", hex="#GGGGGG")  # geçersiz


# --- API testleri ---


def test_brand_crud_flow(client: TestClient) -> None:
    created = client.post("/api/v1/brands", json={"name": "Akdeniz Turları"})
    assert created.status_code == 201
    brand = created.json()
    brand_id = brand["id"]
    assert brand["slug"] == "akdeniz-turlari"

    listed = client.get("/api/v1/brands")
    assert listed.status_code == 200
    assert any(item["id"] == brand_id for item in listed.json())

    fetched = client.get(f"/api/v1/brands/{brand_id}")
    assert fetched.status_code == 200

    patched = client.patch(
        f"/api/v1/brands/{brand_id}", json={"name": "Akdeniz Premium"}
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Akdeniz Premium"

    deleted = client.delete(f"/api/v1/brands/{brand_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/brands/{brand_id}").status_code == 404


def test_guideline_save_and_fetch(client: TestClient) -> None:
    brand_id = client.post("/api/v1/brands", json={"name": "Palet Test"}).json()["id"]

    payload = {
        "colors": [{"name": "Lacivert", "hex": "#1B2A4A", "rgb": [27, 42, 74]}],
        "fonts": [{"name": "Inter", "role": "body"}],
        "logo_rules": "Beyaz zemin üzerinde kullanılmaz.",
        "tone_of_voice": "Samimi ama profesyonel.",
    }
    saved = client.put(f"/api/v1/brands/{brand_id}/guideline", json=payload)
    assert saved.status_code == 200
    body = saved.json()
    assert body["colors"][0]["hex"] == "#1B2A4A"
    assert body["tone_of_voice"] == "Samimi ama profesyonel."

    fetched = client.get(f"/api/v1/brands/{brand_id}/guideline")
    assert fetched.status_code == 200
    assert fetched.json()["fonts"][0]["name"] == "Inter"


def test_guideline_rejects_bad_color(client: TestClient) -> None:
    brand_id = client.post("/api/v1/brands", json={"name": "Renk Test"}).json()["id"]
    response = client.put(
        f"/api/v1/brands/{brand_id}/guideline",
        json={"colors": [{"name": "Bozuk", "hex": "mavi"}]},
    )
    assert response.status_code == 422


def test_brand_asset_upload_and_primary(client: TestClient) -> None:
    brand_id = client.post("/api/v1/brands", json={"name": "Logo Test"}).json()["id"]

    # Birincil logo
    first = client.post(
        f"/api/v1/brands/{brand_id}/assets",
        files={"file": ("logo.png", make_png(), "image/png")},
        data={"kind": "logo", "is_primary": "true"},
    )
    assert first.status_code == 201
    first_asset = first.json()
    assert first_asset["kind"] == "logo"
    assert first_asset["is_primary"] is True
    assert first_asset["media_file"]["origin"] == "uploaded"

    # İkinci logo (birincil değil)
    second = client.post(
        f"/api/v1/brands/{brand_id}/assets",
        files={"file": ("logo2.png", make_png(), "image/png")},
        data={"kind": "logo", "is_primary": "false"},
    )
    second_asset = second.json()
    assert second_asset["is_primary"] is False

    # İkinciyi birincil yap → ilki düşmeli
    promoted = client.post(
        f"/api/v1/brands/{brand_id}/assets/{second_asset['id']}/primary"
    )
    assert promoted.status_code == 200
    assert promoted.json()["is_primary"] is True

    assets = client.get(f"/api/v1/brands/{brand_id}/assets", params={"kind": "logo"})
    primaries = [a for a in assets.json() if a["is_primary"]]
    assert len(primaries) == 1
    assert primaries[0]["id"] == second_asset["id"]

    # Silme
    deleted = client.delete(
        f"/api/v1/brands/{brand_id}/assets/{first_asset['id']}"
    )
    assert deleted.status_code == 204


def test_brand_asset_rejects_invalid_kind(client: TestClient) -> None:
    brand_id = client.post("/api/v1/brands", json={"name": "Tur Test"}).json()["id"]
    response = client.post(
        f"/api/v1/brands/{brand_id}/assets",
        files={"file": ("x.png", make_png(), "image/png")},
        data={"kind": "gecersiz"},
    )
    assert response.status_code == 422
