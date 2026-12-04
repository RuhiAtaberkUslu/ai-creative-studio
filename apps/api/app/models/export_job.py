"""Dışa aktarım işi modeli."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.media import MediaFile


class ExportJob(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "export_jobs"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # ExportKind: pdf | video | zip | image
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    # ExportStatus: queued | running | done | failed
    status: Mapped[str] = mapped_column(String(16), default="queued", nullable=False)
    params: Mapped[dict] = mapped_column(JSONB, default=dict)
    output_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("media_files.id", ondelete="SET NULL")
    )

    output_file: Mapped[MediaFile | None] = relationship()
