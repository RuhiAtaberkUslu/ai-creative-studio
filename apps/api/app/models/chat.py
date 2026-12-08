"""Faz B — sohbet çekirdeği modelleri.

- ``ChatSession``: bir konuşma thread'i (kullanıcı ↔ asistan).
- ``ChatMessage``: thread içindeki mesajlar (user/assistant/tool) + inline kartlar.

Sessionlar **birbirinden bağımsız DEĞİL**: dünya durumu (plan/onay/takvim/marka
hafızası) ortaktır ve kanonik kaynaktan (DB) okunur; burada yalnızca konuşma
geçmişi tutulur.
"""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class ChatSession(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "chat_sessions"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str | None] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)


class ChatMessage(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "chat_messages"

    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # role: user | assistant | tool | system
    role: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tool_name: Mapped[str | None] = mapped_column(String(64))
    # tool_calls: [{"id","name","arguments"}]
    tool_calls: Mapped[list] = mapped_column(JSONB, default=list)
    # cards: sohbet içinde gösterilecek etkileşimli kartlar
    cards: Mapped[list] = mapped_column(JSONB, default=list)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
