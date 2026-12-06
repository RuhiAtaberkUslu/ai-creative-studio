"""Kiracı (tenant) modeli — çok kiracılı yapının temeli.

Her marka ve proje bir kiracıya aittir. Sağlayıcı seçimi (metin/görsel) kiracı
düzeyinde ve YALNIZCA yönetici tarafından görülür; uç kullanıcıya açılmaz.
Anahtarlar burada TUTULMAZ; yalnızca seçim/meta bilgisi (ör. provider adı,
model adı) saklanır.
"""

from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class Tenant(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    # plan: local | starter | pro  (faturalama Faz 3)
    plan: Mapped[str] = mapped_column(String(32), default="local", nullable=False)
    # status: active | suspended
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)

    # Yönetici ayarı: provider seçimi (metin/görsel/video) ve model adları.
    # Anahtar TUTULMAZ; boş bırakılırsa global .env ayarları geçerli olur.
    provider_settings: Mapped[dict] = mapped_column(JSONB, default=dict)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
