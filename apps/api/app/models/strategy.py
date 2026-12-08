"""Faz A (agentic) — kalıcı hesap stratejisi (beynin durumu).

Ajanın kararlarını besleyen kalıcı durum: hedefler, içerik pillar'ları, kadans,
KPI'lar ve ÖĞRENİLMİŞ ağırlıklar (format/pillar/saat). Uydurma metrik yok; yalnızca
yapılandırma + gerçek sonuçlardan öğrenilen ağırlıklar.
"""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class AccountStrategy(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "account_strategies"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    brand_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("brands.id", ondelete="SET NULL"), index=True
    )
    # goals: [{"metric": "reach", "target": int, "by": "YYYY-MM-DD"}]
    goals: Mapped[list] = mapped_column(JSONB, default=list)
    # pillars: [{"name": "...", "weight": 0.0-1.0}]
    pillars: Mapped[list] = mapped_column(JSONB, default=list)
    # cadence: {"per_week": {"post": 3, "reel": 2, ...}}
    cadence: Mapped[dict] = mapped_column(JSONB, default=dict)
    # kpis: {"primary": "reach", "baseline": {...}}
    kpis: Mapped[dict] = mapped_column(JSONB, default=dict)
    # weights: öğrenilen ağırlıklar {"format": {...}, "pillar": {...}, "hour": {...}}
    weights: Mapped[dict] = mapped_column(JSONB, default=dict)
    # autonomy: L0 (öner) | L1 (otomatik üret→onay) | L2 (otomatik zamanla; yayın kapılı)
    autonomy: Mapped[str] = mapped_column(String(4), default="L0", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
