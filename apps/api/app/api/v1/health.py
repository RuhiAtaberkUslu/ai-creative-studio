"""Sağlık kontrolü endpoint'i.

Bağımlılıkların (PostgreSQL, Redis) gerçekten erişilebilir olup olmadığını
bildirir. Yapılandırma veya bağlantı hatasında durum ``degraded`` olur.
"""

import logging

import redis
from fastapi import APIRouter
from sqlalchemy import create_engine, text

from app.core.config import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])

API_VERSION = "0.1.0"


def _check_database() -> dict[str, str]:
    settings = get_settings()
    try:
        engine = create_engine(settings.database_url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        return {"status": "ok"}
    except Exception as exc:  # noqa: BLE001 - durum raporu için geniş yakalama
        logger.warning("Veritabanı sağlık kontrolü başarısız: %s", type(exc).__name__)
        return {"status": "error", "detail": type(exc).__name__}


def _check_redis() -> dict[str, str]:
    settings = get_settings()
    try:
        client = redis.from_url(settings.redis_url, socket_connect_timeout=2)
        client.ping()
        client.close()
        return {"status": "ok"}
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis sağlık kontrolü başarısız: %s", type(exc).__name__)
        return {"status": "error", "detail": type(exc).__name__}


@router.get("/health")
def health() -> dict:
    components = {
        "database": _check_database(),
        "redis": _check_redis(),
    }
    overall = (
        "ok"
        if all(c["status"] == "ok" for c in components.values())
        else "degraded"
    )
    return {"status": overall, "version": API_VERSION, "components": components}
