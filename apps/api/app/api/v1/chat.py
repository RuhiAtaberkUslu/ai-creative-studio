"""Faz B — sohbet API'si (chatbot çekirdeği)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agent import tools_registry
from app.db.session import get_db
from app.schemas.chat import (
    CardRequest,
    CardResponse,
    EventCreate,
    MessageCreate,
    MessageRead,
    SessionCreate,
    SessionRead,
)
from app.services import chat as chat_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/cards", response_model=CardResponse)
def live_card(data: CardRequest, db: Session = Depends(get_db)) -> CardResponse:
    """Bir kartın GÜNCEL (canlı) halini kanonik durumdan döndürür."""
    tool = tools_registry.LIVE_CARD_TOOLS.get(data.type)
    if tool is None:
        return CardResponse(card=None)
    args: dict = dict(data.params or {})
    if data.run_id:
        args["run_id"] = str(data.run_id)
    result = tools_registry.execute(db, data.project_id, tool, args)
    return CardResponse(card=result.get("card"))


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


@router.post("/sessions/{session_id}/events", response_model=MessageRead)
def add_event(
    session_id: uuid.UUID, data: EventCreate, db: Session = Depends(get_db)
) -> MessageRead:
    """Kullanıcının sistemde yaptığı bir işlemi kaydeder (ajan haberdar olur)."""
    session = chat_service.get_or_404(db, session_id)
    message = chat_service.add_event(db, session, data.text)
    return MessageRead.model_validate(message)
