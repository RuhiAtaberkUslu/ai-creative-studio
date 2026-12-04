"""Pytest ortak fixture'ları.

Testler çalışan PostgreSQL üzerinde AYRI bir ``*_test`` veritabanı kullanır;
böylece geliştirme verisi kirlenmez.
"""

import uuid
from collections.abc import Generator

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401 - tüm modelleri kaydeder
from app.core.config import get_settings
from app.db.base import Base
from app.models.brand import Brand
from app.models.media import MediaFile
from app.models.project import Project


def _test_database_url() -> tuple[str, str]:
    """(admin_url, test_url) döndürür."""
    url = get_settings().database_url
    base, _, dbname = url.rpartition("/")
    return f"{base}/postgres", f"{base}/{dbname}_test"


@pytest.fixture(scope="session")
def engine() -> Generator[Engine, None, None]:
    admin_url, test_url = _test_database_url()

    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": test_url.rsplit("/", 1)[-1]},
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{test_url.rsplit("/", 1)[-1]}"'))
    admin.dispose()

    eng = create_engine(test_url, pool_pre_ping=True)
    Base.metadata.create_all(eng)
    try:
        yield eng
    finally:
        Base.metadata.drop_all(eng)
        eng.dispose()


@pytest.fixture()
def session(engine: Engine) -> Generator[Session, None, None]:
    maker = sessionmaker(bind=engine, expire_on_commit=False)
    db = maker()
    try:
        yield db
    finally:
        db.rollback()
        db.close()
        # Her testten sonra tabloları temizle (test izolasyonu).
        with engine.begin() as conn:
            table_names = ", ".join(
                f'"{name}"' for name in Base.metadata.tables
            )
            conn.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))


# --- Yardımcı fabrikalar ---


@pytest.fixture()
def brand(session: Session) -> Brand:
    obj = Brand(name="Test Marka", slug=f"test-{uuid.uuid4().hex[:8]}")
    session.add(obj)
    session.commit()
    return obj


@pytest.fixture()
def project(session: Session, brand: Brand) -> Project:
    obj = Project(name="Test Proje", brand_id=brand.id, project_type="campaign")
    session.add(obj)
    session.commit()
    return obj


@pytest.fixture()
def media_file(session: Session) -> MediaFile:
    obj = MediaFile(
        storage_key="originals/test.jpg",
        origin="original",
        category="image",
        checksum=uuid.uuid4().hex,
    )
    session.add(obj)
    session.commit()
    return obj
