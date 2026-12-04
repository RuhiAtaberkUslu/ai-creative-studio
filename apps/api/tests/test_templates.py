"""Şablon (tema) ve tasarım render testleri."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.schemas.project import ProjectCreate, TourCreate
from app.services import design as design_service
from app.services import project as project_service
from app.services import templates as template_service
from app.services.template_render import (
    _MEASURE,
    _fit_text,
    build_ora,
    placeholder_hero,
    render_layers,
    render_layered_svg,
    render_post,
)
from app.storage.local import LocalStorage


def test_ensure_default_templates_idempotent(session: Session) -> None:
    created = template_service.ensure_default_templates(session)
    assert created >= 6

    again = template_service.ensure_default_templates(session)
    assert again == 0

    items = template_service.list_templates(session)
    assert len(items) >= 6
    assert all(item.layout.get("palette") for item in items)


def test_render_post_produces_png() -> None:
    layout = template_service.build_layout(
        template_service.DEFAULT_THEMES[0]["palette"]
    )
    png = render_post(
        layout, template_service.sample_data(), hero_bytes=placeholder_hero(1080, 1350)
    )
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_render_layers_and_ora() -> None:
    import io
    import zipfile

    layout = template_service.build_layout(
        template_service.DEFAULT_THEMES[0]["palette"]
    )
    layers, width, height = render_layers(
        layout, template_service.sample_data(), hero_bytes=placeholder_hero(1080, 1350)
    )
    names = [name for name, _ in layers]
    assert names[0].startswith("Zemin")
    assert any("Metin" in name for name in names)
    assert any("Tarih" in name for name in names)

    ora = build_ora(layers, width, height)
    archive = zipfile.ZipFile(io.BytesIO(ora))
    assert archive.namelist()[0] == "mimetype"
    assert archive.read("mimetype").decode() == "image/openraster"
    assert "stack.xml" in archive.namelist()
    assert "Thumbnails/thumbnail.png" in archive.namelist()
    assert "layer" in archive.read("stack.xml").decode("utf-8")


def test_render_layered_svg_has_named_layers() -> None:
    layout = template_service.build_layout(
        template_service.DEFAULT_THEMES[0]["palette"]
    )
    svg = render_layered_svg(
        layout, template_service.sample_data(), hero_bytes=placeholder_hero(1080, 1350)
    )
    text = svg.decode("utf-8")
    assert text.startswith("<?xml")
    assert "layer-background" in text
    assert "layer-hero" in text
    assert "data-name=" in text
    assert "DOĞU EKSPRESİ" in text
    assert "Oswald" in text
    assert "@font-face" in text


def test_render_design_creates_composed_media(session: Session, tmp_path) -> None:
    template_service.ensure_default_templates(session)
    template = template_service.list_templates(session)[0]

    project = project_service.create_project(
        session, ProjectCreate(name="Design Projesi", project_type="single")
    )
    tour = project_service.create_tour(
        session,
        project,
        TourCreate(
            name="Kars-Erzurum Turu",
            destination="Kars / Erzurum",
            duration_days=2,
            price="7750.00",
            currency="TRY",
            booking_info={
                "phone": "0850 303 01 60",
                "whatsapp": "0532 490 16 16",
                "departure_dates": ["2027-01-09", "2027-01-23"],
            },
        ),
    )

    storage = LocalStorage(tmp_path)
    design, media = design_service.render_design(
        session, storage, template=template, project=project, tour=tour
    )

    assert media.origin == "composed"
    assert storage.exists(media.storage_key)
    assert design.layers["data"]["price_label"] == "7.750₺"
    assert design.layers["data"]["dates"] == ["09 OCAK", "23 OCAK"]
    assert design.format == {"width": 1080, "height": 1350}
    # Katmanlı SVG de üretilmeli (editörlerde düzenlenebilir belge).
    assert design.layers["svg_media_id"]
    # Katmanlı raster (ORA) da üretilmeli (PhotoCraft'ta katmanlı düzenleme).
    assert design.layers["ora_media_id"]


# --- API ---


def test_templates_seed_and_list(client: TestClient) -> None:
    client.post("/api/v1/templates/seed")
    response = client.get("/api/v1/templates")
    assert response.status_code == 200
    items = response.json()
    assert len(items) >= 6
    assert items[0]["palette"]["primary"].startswith("#")


def test_template_preview_png(client: TestClient) -> None:
    client.post("/api/v1/templates/seed")
    template_id = client.get("/api/v1/templates").json()[0]["id"]
    response = client.get(f"/api/v1/templates/{template_id}/preview.png")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_render_preview_endpoint(client: TestClient) -> None:
    client.post("/api/v1/templates/seed")
    template_id = client.get("/api/v1/templates").json()[0]["id"]
    response = client.post(
        f"/api/v1/templates/{template_id}/preview",
        json={"overrides": {"title": "Test Başlık"}},
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_render_design_endpoint(client: TestClient) -> None:
    client.post("/api/v1/templates/seed")
    template_id = client.get("/api/v1/templates").json()[0]["id"]
    project_id = client.post(
        "/api/v1/projects", json={"name": "P", "project_type": "single"}
    ).json()["id"]

    response = client.post(
        f"/api/v1/projects/{project_id}/designs/render",
        json={"template_id": template_id},
    )
    assert response.status_code == 201
    media_id = response.json()["media_file_id"]

    media = client.get(f"/api/v1/media/{media_id}").json()
    assert media["origin"] == "composed"
    assert media["category"] == "image"


def test_list_and_delete_designs(client: TestClient) -> None:
    client.post("/api/v1/templates/seed")
    template_id = client.get("/api/v1/templates").json()[0]["id"]
    project_id = client.post(
        "/api/v1/projects", json={"name": "P", "project_type": "single"}
    ).json()["id"]

    design = client.post(
        f"/api/v1/projects/{project_id}/designs/render",
        json={"template_id": template_id},
    ).json()

    listing = client.get(f"/api/v1/designs?project_id={project_id}").json()
    assert len(listing) == 1
    assert listing[0]["id"] == design["id"]

    assert client.delete(f"/api/v1/designs/{design['id']}").status_code == 204
    assert client.get(f"/api/v1/designs?project_id={project_id}").json() == []


def test_fit_text_wraps_and_shrinks() -> None:
    lines, size = _fit_text(
        _MEASURE, "KARS-ERZURUM DOĞU EKSPRESI TURU", 92, True, 972, max_lines=2
    )
    assert len(lines) <= 2
    assert size <= 92
    assert " ".join(lines).split() == "KARS-ERZURUM DOĞU EKSPRESI TURU".split()


def test_adapt_layout_formats() -> None:
    layout = template_service.build_layout(
        template_service.DEFAULT_THEMES[0]["palette"]
    )

    story = template_service.adapt_layout(layout, 1080, 1920)
    assert (story["width"], story["height"]) == (1080, 1920)
    assert len(story["elements"]) == len(layout["elements"])

    landscape = template_service.adapt_layout(layout, 1920, 1080)
    assert (landscape["width"], landscape["height"]) == (1920, 1080)
    assert landscape["hero_area"] == [0.5, 0.0, 1.0, 1.0]
    assert any(el.get("type") == "block" for el in landscape["elements"])
    # İçerik sol yarıya alınmalı.
    assert all(
        el.get("x") == 0.25
        for el in landscape["elements"]
        if el.get("type") in {"text", "band", "chips", "price"}
    )
