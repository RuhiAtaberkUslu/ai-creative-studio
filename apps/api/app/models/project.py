"""Proje, tur ve kampanya modelleri."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.media import MediaFile


class Project(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "projects"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    brand_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("brands.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # ProjectType: campaign | catalog | video | single
    project_type: Mapped[str] = mapped_column(
        String(32), default="single", nullable=False
    )
    # ProjectStatus: draft | active | archived
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    tours: Mapped[list[Tour]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    campaigns: Mapped[list[Campaign]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class Tour(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "tours"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    destination: Mapped[str | None] = mapped_column(String(200))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    duration_days: Mapped[int | None] = mapped_column()
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str | None] = mapped_column(String(8))

    inclusions: Mapped[list] = mapped_column(JSONB, default=list)
    exclusions: Mapped[list] = mapped_column(JSONB, default=list)
    accommodation: Mapped[dict] = mapped_column(JSONB, default=dict)
    transport: Mapped[dict] = mapped_column(JSONB, default=dict)
    itinerary: Mapped[list] = mapped_column(JSONB, default=list)
    target_audience: Mapped[dict] = mapped_column(JSONB, default=dict)
    booking_info: Mapped[dict] = mapped_column(JSONB, default=dict)
    campaign_goal: Mapped[str | None] = mapped_column(Text)

    project: Mapped[Project] = relationship(back_populates="tours")
    campaigns: Mapped[list[Campaign]] = relationship(back_populates="tour")


class Campaign(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "campaigns"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tour_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tours.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # CampaignStatus: draft | generating | review | approved
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    objective: Mapped[str | None] = mapped_column(Text)
    brief: Mapped[dict] = mapped_column(JSONB, default=dict)
    audience: Mapped[dict] = mapped_column(JSONB, default=dict)

    project: Mapped[Project] = relationship(back_populates="campaigns")
    tour: Mapped[Tour | None] = relationship(back_populates="campaigns")
