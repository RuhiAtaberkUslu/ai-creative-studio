"""Faz B — sohbet çekirdeği servisi.

Kullanıcı mesajı → LLM (tool-calling) → araçlar (mevcut modüller) → gerçek sonuç
→ doğal dille cevap + sohbet içi kartlar. Oturumlar birbirinden bağımsız değildir:
dünya durumu ilgili servislerden (kanonik DB) okunur.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import tools_registry
from app.core.errors import NotFoundError, ValidationError
from app.models.chat import ChatMessage, ChatSession
from app.models.project import Project
from app.providers import text_provider_from_settings
from app.services.tenant import provider_settings_for_project, tenant_id_for_project

MAX_STEPS = 6

_SYSTEM = (
    "Sen Erova (turizm) için bir sosyal medya asistanısın. Türkçe, samimi ama profesyonel "
    "konuşursun. Elinde ARAÇLAR var; bilgi uydurmak yerine aracı çağırırsın.\n\n"
    "NE ZAMAN HANGİ ARAÇ:\n"
    "- Durum/sayı soruları → get_status_brief\n"
    "- Onay bekleyenler → list_pending_approvals\n"
    "- Özel günler → upcoming_holidays\n"
    "- Turlar → list_tours / get_tour\n"
    "- Takvim → get_calendar\n"
    "- Tasarımlar / videolar → list_designs / list_videos\n"
    "- Performans / metrik → get_metrics\n"
    "- Marka kimliği → get_brand_profile\n"
    "- Haftalık plan önerisi → create_plan\n"
    "- Plan düzenleme (madde çıkar) → remove_plan_task\n"
    "- İçerik üretme → generate_design (onaya gider)\n"
    "- Onay/değişiklik/yayınlanmasın → approve_contents / request_revision / reject_content\n"
    "- Plan dışı istek açma → open_request / list_requests\n"
    "- Zamanlama → schedule_approval\n"
    "- Kalıcı not → remember\n\n"
    "KURALLAR:\n"
    "- Araç/teknik adları, fonksiyon isimleri veya ID'leri ASLA söyleme; müşteri sade dil görür.\n"
    "- Emin değilsen önce ilgili aracı çağır; sonra düz dille, KISA (2-4 cümle) cevap ver.\n"
    "- Bir sonuç/kart ürettiğinde onu kısaca tanıt (ör. 'Onay bekleyenler şunlar:').\n"
    "- Ağır işlerden (üretim, toplu onay, zamanlama) önce onay/detay al. Yayın yapma; her şey onaya gider."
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


def get_session(db: Session, session_id: uuid.UUID) -> ChatSession | None:
    return db.get(ChatSession, session_id)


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


def _to_llm(message: ChatMessage) -> dict:
    if message.role == "event":
        # Kullanıcının sistemde yaptığı işlem → ajanın bağlamına girer.
        return {"role": "user", "content": f"[otomatik bildirim] {message.content}"}
    if message.role == "assistant" and message.tool_calls:
        return {
            "role": "assistant",
            "content": message.content or "",
            "tool_calls": [
                {
                    "id": call.get("id"),
                    "type": "function",
                    "function": {
                        "name": call.get("name"),
                        "arguments": call.get("arguments") or {},
                    },
                }
                for call in message.tool_calls
            ],
        }
    if message.role == "tool":
        return {"role": "tool", "content": message.content}
    return {"role": message.role, "content": message.content}


def _store_message(db: Session, session: ChatSession, **fields) -> ChatMessage:
    message = ChatMessage(session_id=session.id, **fields)
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def add_event(db: Session, session: ChatSession, text: str) -> ChatMessage:
    """Kullanıcının sistemde yaptığı bir işlemi (onay/revizyon/istek…) kaydeder.

    Böylece bir sonraki asistan turunda ajan bu işlemden haberdar olur.
    """
    clean = (text or "").strip()
    if not clean:
        raise ValidationError("Olay metni boş olamaz.")
    return _store_message(db, session, role="event", content=clean[:500])


def respond(
    db: Session,
    session: ChatSession,
    text: str,
    *,
    provider=None,
) -> ChatMessage:
    text = (text or "").strip()
    if not text:
        raise ValidationError("Mesaj boş olamaz.")
    _store_message(db, session, role="user", content=text)

    provider = provider or text_provider_from_settings(
        provider_settings_for_project(db, session.project_id)
    )
    tools = tools_registry.schemas()

    llm: list[dict] = [{"role": "system", "content": _system_prompt(db, session)}]
    for message in list_messages(db, session.id):
        llm.append(_to_llm(message))

    cards: list[dict] = []
    for _ in range(MAX_STEPS):
        try:
            response = provider.chat(llm, tools=tools, temperature=0.3)
        except Exception as exc:  # noqa: BLE001 - sağlayıcı hatası kullanıcıya düz dille
            return _store_message(
                db, session, role="assistant",
                content=f"Şu an yanıt üretemiyorum ({exc}).",
                cards=cards,
            )

        if not response.tool_calls:
            return _store_message(
                db, session, role="assistant",
                content=response.text or "Tamam.",
                cards=cards,
            )

        _store_message(
            db, session, role="assistant", content=response.text or "",
            tool_calls=[
                {"id": c.id, "name": c.name, "arguments": c.arguments}
                for c in response.tool_calls
            ],
        )
        llm.append({
            "role": "assistant",
            "content": response.text or "",
            "tool_calls": [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {"name": c.name, "arguments": c.arguments or {}},
                }
                for c in response.tool_calls
            ],
        })
        for call in response.tool_calls:
            result = tools_registry.execute(db, session.project_id, call.name, call.arguments)
            if result.get("card"):
                cards.append(result["card"])
            _store_message(
                db, session, role="tool", content=result.get("summary", ""),
                tool_name=call.name, meta={"tool_call_id": call.id},
            )
            llm.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": result.get("summary", ""),
            })

    return _store_message(
        db, session, role="assistant",
        content="İşlemi tamamlamak için daha fazla adım gerekiyor; birlikte daraltalım.",
        cards=cards,
    )
