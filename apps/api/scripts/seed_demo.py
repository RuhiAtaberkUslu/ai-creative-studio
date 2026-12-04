"""Geliştirme için gerçek demo verisi oluşturur / temizler.

Bu betik SAHTE dashboard verisi üretmez; veritabanına gerçek kayıtlar ekler
(marka + rehber + logo/referans, proje + tur + kampanya + medya). İstediğiniz
zaman silinebilir.

Kullanım:
    docker compose exec api python scripts/seed_demo.py          # oluştur
    docker compose exec api python scripts/seed_demo.py --reset  # temizle
"""

from __future__ import annotations

import io
import sys
from decimal import Decimal

from PIL import Image
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.brand import Brand
from app.models.media import MediaFile
from app.models.project import Project
from app.schemas.brand import BrandCreate, BrandGuidelineUpdate, ColorEntry, FontEntry
from app.schemas.project import CampaignCreate, ProjectCreate, TourCreate
from app.services import brand as brand_service
from app.services import media as media_service
from app.services import project as project_service
from app.storage import get_storage


def make_png(color: tuple[int, int, int], size: tuple[int, int] = (800, 600)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def reset() -> None:
    db = SessionLocal()
    storage = get_storage()

    for media in db.execute(select(MediaFile)).scalars().all():
        storage.delete(media.storage_key)
        thumb = media.meta.get("thumbnail_key")
        if thumb:
            storage.delete(thumb)

    for project in db.execute(select(Project)).scalars().all():
        db.delete(project)
    for brand in db.execute(select(Brand)).scalars().all():
        db.delete(brand)
    for media in db.execute(select(MediaFile)).scalars().all():
        db.delete(media)
    db.commit()
    db.close()
    print("Demo verisi temizlendi.")


def seed() -> None:
    db = SessionLocal()
    storage = get_storage()

    if db.execute(select(Brand)).scalars().first() is not None:
        print("Zaten kayıt var; önce '--reset' ile temizleyin. Atlandı.")
        return

    brand = brand_service.create_brand(db, BrandCreate(name="Anadolu Turları"))
    brand_service.upsert_guideline(
        db,
        brand,
        BrandGuidelineUpdate(
            colors=[
                ColorEntry(name="Lacivert", hex="#1B2A4A", rgb=(27, 42, 74)),
                ColorEntry(name="Altın", hex="#C9A227", rgb=(201, 162, 39)),
                ColorEntry(name="Fildişi", hex="#F4F1E8", rgb=(244, 241, 232)),
            ],
            fonts=[
                FontEntry(name="Inter", role="gövde"),
                FontEntry(name="Playfair Display", role="başlık"),
            ],
            tone_of_voice="Samimi ama profesyonel; keşfetmeye davet eden.",
            logo_rules="Beyaz zemin üzerinde lacivert logo kullanılmaz.",
        ),
    )

    brand_service.add_brand_asset(
        db,
        storage,
        brand=brand,
        data=make_png((27, 42, 74), (400, 200)),
        filename="logo.png",
        content_type="image/png",
        kind="logo",
        is_primary=True,
    )
    brand_service.add_brand_asset(
        db,
        storage,
        brand=brand,
        data=make_png((201, 162, 39), (400, 300)),
        filename="reference-1.png",
        content_type="image/png",
        kind="reference",
    )

    project = project_service.create_project(
        db,
        ProjectCreate(
            name="Kapadokya Yaz Kampanyası",
            brand_id=brand.id,
            project_type="campaign",
            status="active",
            description="Haziran-Ağustos dönemi Kapadokya balon turu tanıtımı.",
        ),
    )

    tour = project_service.create_tour(
        db,
        project,
        TourCreate(
            name="Kapadokya Balon Turu",
            destination="Nevşehir / Göreme",
            duration_days=3,
            price=Decimal("14999.00"),
            currency="TRY",
            inclusions=["Uçuş", "Konaklama", "Kahvaltı", "Balon turu"],
            exclusions=["Öğle yemekleri", "Kişisel harcamalar"],
            accommodation={"hotel": "Göreme Cave Hotel", "nights": 2},
            itinerary=[
                {"day": 1, "title": "Göreme'ye varış"},
                {"day": 2, "title": "Balon turu ve vadiler"},
                {"day": 3, "title": "Yeraltı şehri ve dönüş"},
            ],
            target_audience={"age": "25-45", "interests": ["doğa", "fotoğrafçılık"]},
        ),
    )

    project_service.create_campaign(
        db,
        project,
        CampaignCreate(
            name="Yaz Satış Kampanyası",
            tour_id=tour.id,
            status="generating",
            objective="Rezervasyon dönüşümü",
        ),
    )

    for color in [(90, 120, 180), (170, 120, 90), (120, 170, 140)]:
        media_service.save_upload(
            db,
            storage,
            data=make_png(color),
            filename="kapadokya.png",
            content_type="image/png",
            project_id=project.id,
        )

    db.close()
    print("Demo verisi oluşturuldu: 1 marka, 1 proje, 1 tur, 1 kampanya, 4 görsel.")


if __name__ == "__main__":
    if "--reset" in sys.argv:
        reset()
    else:
        seed()
