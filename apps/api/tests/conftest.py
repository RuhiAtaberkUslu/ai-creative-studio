"""Pytest ortak fixture'ları.

Testler çalışan PostgreSQL üzerinde AYRI bir ``*_test`` veritabanı kullanır;
böylece geliştirme verisi kirlenmez. API (TestClient) testleri de aynı test
veritabanına ve geçici bir depolama dizinine bağlanır.
"""

import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401 - tüm modelleri kaydeder
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.brand import Brand
from app.models.media import MediaFile
from app.models.project import Project
from app.storage import get_storage
from app.storage.local import LocalStorage


def _test_database_url() -> tuple[str, str]:
    """(admin_url, test_url) döndürür."""
    url = get_settings().database_url
    base, _, dbname = url.rpartition("/")
    return f"{base}/postgres", f"{base}/{dbname}_test"


def _truncate_all(engine: Engine) -> None:
    with engine.begin() as conn:
        table_names = ", ".join(f'"{name}"' for name in Base.metadata.tables)
        conn.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))


@pytest.fixture(scope="session")
def engine() -> Generator[Engine, None, None]:
    admin_url, test_url = _test_database_url()
    test_db_name = test_url.rsplit("/", 1)[-1]

    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": test_db_name},
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{test_db_name}"'))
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
        _truncate_all(engine)


@pytest.fixture()
def client(engine: Engine, tmp_path: Path) -> Generator[TestClient, None, None]:
    """API test istemcisi — test DB'si + geçici depolama ile."""

    maker = sessionmaker(bind=engine, expire_on_commit=False)

    def override_get_db() -> Generator[Session, None, None]:
        db = maker()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_storage] = lambda: LocalStorage(tmp_path)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        _truncate_all(engine)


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
