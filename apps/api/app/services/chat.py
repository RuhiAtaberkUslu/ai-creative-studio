"""Basit sohbet servisi (araç çağırmasız).

Sistemle hiçbir işlem yapmayan, yalnızca sohbet eden asistan. İşlemler
sayfalardaki formlar/düğmelerle insan tarafından yapılır.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationError
from app.models.chat import ChatMessage, ChatSession
from app.models.project import Project
from app.providers import text_provider_for_brain
from app.services.tenant import provider_settings_for_project, tenant_id_for_project

_SYSTEM = (
    "Sen Erova (turizm) için yardımsever bir sosyal medya asistanısın. Türkçe, samimi "
    "ama profesyonel konuşursun. Sistemle hiçbir işlem YAPMAZSIN; sadece tavsiye verir, "
    "fikir üretir, soruları yanıtlarsun. Bilgi uydurma; emin olmadığında söyle. "
    "Yanıtların kısa ve net olsun."
)


def create_session(
    db: Session, *, project_id: uuid.UUID | None = None, title: str | None = None
) -> ChatSession:
    session = ChatSession(
        tenant_id=tenant_id_for_project(db, project_id) if project_id else None,
        project_id=project_id,
        title=title,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def list_sessions(
    db: Session, *, project_id: uuid.UUID | None = None, limit: int = 50
) -> list[ChatSession]:
    stmt = select(ChatSession).order_by(ChatSession.updated_at.desc()).limit(limit)
    if project_id:
        stmt = stmt.where(ChatSession.project_id == project_id)
    return list(db.execute(stmt).scalars().all())


def get_or_404(db: Session, session_id: uuid.UUID) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None:
        raise NotFoundError("Sohbet bulunamadı.")
    return session


def list_messages(db: Session, session_id: uuid.UUID, *, limit: int = 300) -> list[ChatMessage]:
    rows = db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        .limit(limit)
    ).scalars().all()
    return list(rows)


def _system_prompt(db: Session, session: ChatSession) -> str:
    prompt = _SYSTEM
    if session.project_id:
        project = db.get(Project, session.project_id)
        if project is not None:
            prompt += f"\n\nAktif proje: {project.name}."
    return prompt


def _store_message(db: Session, session: ChatSession, **fields) -> ChatMessage:
    message = ChatMessage(session_id=session.id, **fields)
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def respond(
    db: Session,
    session: ChatSession,
    text: str,
    *,
    provider=None,
) -> ChatMessage:
    """Kullanıcı mesajına doğal dille cevap verir; hiçbir araç/sistem işlemi yapmaz."""
    text = (text or "").strip()
    if not text:
        raise ValidationError("Mesaj boş olamaz.")
    _store_message(db, session, role="user", content=text)

    provider = provider or text_provider_for_brain(
        provider_settings_for_project(db, session.project_id)
    )

    # Sohbet geçmişini prompt'a ekle (basit transkript biçiminde).
    history = list_messages(db, session.id)
    lines: list[str] = []
    for message in history[:-1]:  # son kullanıcı mesajı ayrıca ekleniyor
        if message.role in ("user", "assistant") and message.content:
            who = "Kullanıcı" if message.role == "user" else "Asistan"
            lines.append(f"{who}: {message.content}")
    transcript = "\n".join(f"- {l}" for l in lines[-12:])
    prompt = text if not transcript else f"ÖNCEKİ KONUŞMA:\n{transcript}\n\nYENİ MESAJ: {text}"

    try:
        result = provider.generate(prompt, system=_system_prompt(db, session), temperature=0.6)
        answer = result.text.strip()
    except Exception as exc:  # noqa: BLE001 - sağlayıcı hatası düz dille
        answer = f"Şu an yanıt üretemiyorum ({exc})."

    return _store_message(db, session, role="assistant", content=answer)
