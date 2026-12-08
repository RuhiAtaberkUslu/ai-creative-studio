"""Faz B — sohbet API'si (chatbot çekirdeği)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.chat import MessageCreate, MessageRead, SessionCreate, SessionRead
from app.services import chat as chat_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/sessions", response_model=list[SessionRead])
def list_sessions(
    project_id: uuid.UUID | None = Query(None), db: Session = Depends(get_db)
) -> list[SessionRead]:
    return [
        SessionRead.model_validate(s)
        for s in chat_service.list_sessions(db, project_id=project_id)
    ]


@router.post("/sessions", response_model=SessionRead, status_code=201)
def create_session(data: SessionCreate, db: Session = Depends(get_db)) -> SessionRead:
    session = chat_service.create_session(
        db, project_id=data.project_id, title=data.title
    )
    return SessionRead.model_validate(session)


@router.get("/sessions/{session_id}/messages", response_model=list[MessageRead])
def list_messages(session_id: uuid.UUID, db: Session = Depends(get_db)) -> list[MessageRead]:
    chat_service.get_or_404(db, session_id)
    return [
        MessageRead.model_validate(m)
        for m in chat_service.list_messages(db, session_id)
    ]


@router.post("/sessions/{session_id}/messages", response_model=MessageRead)
def send_message(
    session_id: uuid.UUID, data: MessageCreate, db: Session = Depends(get_db)
) -> MessageRead:
    """Kullanıcı mesajı gönderir; asistan araçları kullanıp cevap üretir."""
    session = chat_service.get_or_404(db, session_id)
    assistant = chat_service.respond(db, session, data.text)
    return MessageRead.model_validate(assistant)
