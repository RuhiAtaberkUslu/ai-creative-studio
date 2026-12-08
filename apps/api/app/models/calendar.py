"""İçerik takvimi öğesi.

Bir içeriğin hangi gün planlandığını tutar; elle (sürükle-bırak/kitaplıktan
bırakma) doldurulur. Yayın öğe değil, onay akışına bağlanır.
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class CalendarItem(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "calendar_items"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    tour_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tours.id", ondelete="SET NULL")
    )
    design_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("designs.id", ondelete="SET NULL")
    )
    approval_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("approvals.id", ondelete="SET NULL")
    )
    # kind: poster | story | reel | caption | ad
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    format: Mapped[str | None] = mapped_column(String(16))
    scheduled_for: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    # status: planned | draft | in_review | scheduled | published | failed
    status: Mapped[str] = mapped_column(String(16), default="planned", index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(16), default="manual", nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
