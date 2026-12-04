"""Phase 1.2 — Veritabanı modeli testleri.

Gerçek PostgreSQL üzerinde çalışır (ayrı ``*_test`` veritabanı).
"""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.brand import Brand
from app.models.media import MediaFile
from app.models.project import Project, Tour


def test_brand_project_tour_flow(session: Session, brand: Brand, project: Project) -> None:
    """Marka → proje → tur akışı ve Türkçe karakter kalıcılığı."""

    tour = Tour(
        project_id=project.id,
        name="Kapadokya Balon Turu",
        destination="Nevşehir / Göreme",
        duration_days=2,
        price=Decimal("12500.00"),
        currency="TRY",
        inclusions=["Uçuş", "Konaklama", "Kahvaltı"],
        itinerary=[{"day": 1, "title": "Göreme"}],
    )
    session.add(tour)
    session.commit()

    fetched = session.get(Tour, tour.id)
    assert fetched is not None
    assert fetched.destination == "Nevşehir / Göreme"
    assert fetched.inclusions == ["Uçuş", "Konaklama", "Kahvaltı"]
    assert fetched.price == Decimal("12500.00")
    assert fetched.itinerary[0]["title"] == "Göreme"


def test_jsonb_defaults_are_empty(session: Session) -> None:
    """JSONB alanlar varsayılan olarak boş liste/sözlük olmalı."""

    brand = Brand(name="Palet", slug=f"palet-{uuid.uuid4().hex[:8]}")
    session.add(brand)
    session.commit()

    fetched = session.get(Brand, brand.id)
    assert fetched.meta == {}


def test_media_origin_preserved(session: Session) -> None:
    """``origin`` alanı orijinal/AI ayrımını korur."""

    original = MediaFile(
        storage_key="originals/cappadocia.jpg",
        origin="original",
        category="image",
    )
    generated = MediaFile(
        storage_key="generated/cappadocia_ai.png",
        origin="ai_generated",
        category="image",
        source_provider="comfyui",
    )
    session.add_all([original, generated])
    session.commit()

    assert session.get(MediaFile, original.id).origin == "original"
    assert session.get(MediaFile, generated.id).origin == "ai_generated"


def test_project_delete_cascades_tours(session: Session, project: Project) -> None:
    """Proje silinince bağlı turlar da silinmeli (CASCADE)."""

    tour = Tour(project_id=project.id, name="Silinecek Tur")
    session.add(tour)
    session.commit()
    tour_id = tour.id

    session.delete(project)
    session.commit()

    assert session.get(Tour, tour_id) is None


def test_brand_slug_is_unique(session: Session) -> None:
    """Aynı slug iki kez eklenemez."""

    slug = f"unique-{uuid.uuid4().hex[:8]}"
    session.add(Brand(name="A", slug=slug))
    session.commit()

    session.add(Brand(name="B", slug=slug))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
