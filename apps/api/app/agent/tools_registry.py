"""Faz B — chatbot araç kayıt defteri.

Mevcut modülleri (durum, onaylar, kararlar, özel günler, plan üretimi) LLM'in
çağırabileceği araçlara sarar. Her araç GERÇEK servisi çağırır; uydurma yok.
Tool sonuçları hem metin (`summary`) hem de sohbet içi **kart** (`card`) döndürür.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import decisions as decisions_mod
from app.agent import orchestrator
from app.models.approval import Approval
from app.models.design import Design
from app.models.video import Video
from app.services import holidays as holidays_service
from app.services import perception


# --- yardımcılar ---


def _subject_ids(db: Session, project_id: uuid.UUID | None) -> list[uuid.UUID]:
    if not project_id:
        return []
    designs = list(db.execute(select(Design.id).where(Design.project_id == project_id)).scalars())
    videos = list(db.execute(select(Video.id).where(Video.project_id == project_id)).scalars())
    return designs + videos


def _pending_approvals(db: Session, project_id: uuid.UUID | None) -> list[Approval]:
    ids = _subject_ids(db, project_id)
    if not ids:
        return []
    rows = db.execute(
        select(Approval).where(
            Approval.subject_id.in_(ids),
            Approval.state.in_(("in_review", "changes_requested")),
        ).order_by(Approval.created_at.desc())
    ).scalars().all()
    return list(rows)


def _approval_item(db: Session, approval: Approval) -> dict:
    from app.services import approval as approval_service

    return {
        "id": str(approval.id),
        "subject_type": approval.subject_type,
        "subject_id": str(approval.subject_id),
        "state": approval.state,
        "label": approval_service.subject_label(db, approval.subject_type, approval.subject_id),
        "media_id": (
            str(media) if (media := approval_service.subject_media_id(
                db, approval.subject_type, approval.subject_id
            )) else None
        ),
    }


# --- araç işleyicileri ---


def get_status_brief(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    if not project_id:
        return {"summary": "Proje seçili değil.", "card": None}
    signals = perception.perceive(db, project_id)
    pending = [_approval_item(db, a) for a in _pending_approvals(db, project_id)]
    perf = signals.get("performance") or {}
    cal = signals.get("calendar") or {}
    lines = [
        f"Durum: {cal.get('upcoming_count', 0)} içerik planlı (14 gün), "
        f"{len(cal.get('empty_days', []) )} boş gün; "
        f"{perf.get('published', 0)} yayın, toplam {perf.get('total_interactions', 0)} etkileşim; "
        f"{len(pending)} içerik onay bekliyor."
    ]
    card = {
        "type": "brief",
        "data": {
            "calendar": cal,
            "performance": perf,
            "pending_count": len(pending),
        },
    }
    return {"summary": lines[0], "data": {"pending": pending}, "card": card}


def list_pending_approvals(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    items = [_approval_item(db, a) for a in _pending_approvals(db, project_id)]
    summary = f"{len(items)} içerik onay bekliyor." if items else "Onay bekleyen içerik yok."
    card = {"type": "approvals", "items": items} if items else None
    return {"summary": summary, "data": {"items": items}, "card": card}


def upcoming_holidays(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    days = int(args.get("days") or 45)
    items = holidays_service.upcoming(days=days)
    summary = (
        f"Önümüzdeki {days} günde {len(items)} özel gün var: "
        + ", ".join(f"{i['date']} {i['name']}" for i in items[:5])
        if items
        else f"Önümüzdeki {days} günde özel gün bulunamadı."
    )
    card = {"type": "holidays", "items": items} if items else None
    return {"summary": summary, "data": {"items": items}, "card": card}


def list_recent_decisions(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    rows = decisions_mod.list_decisions(db, project_id=project_id, limit=8)
    items = [
        {
            "id": str(d.id),
            "kind": d.kind,
            "title": d.title,
            "rationale": d.rationale,
            "status": d.status,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in rows
    ]
    summary = f"{len(items)} karar kayıtlı." if items else "Henüz kayıtlı karar yok."
    card = {"type": "decisions", "items": items} if items else None
    return {"summary": summary, "data": {"items": items}, "card": card}


def create_plan(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    if not project_id:
        return {"summary": "Plan için proje gerekli.", "card": None}
    goal = str(args.get("goal") or "Bu hafta için içerik planı")
    run = orchestrator.create_run(db, project_id=project_id, goal=goal, trigger="manual")
    run = orchestrator.plan_run(db, run)
    if run.status != "planned":
        return {"summary": f"Plan oluşturulamadı: {run.error or 'bilinmeyen hata'}", "card": None}
    plan = run.plan or {}
    decs = decisions_mod.list_decisions(db, run_id=run.id)
    items = [
        {"kind": d.kind, "title": d.title, "rationale": d.rationale, "status": d.status}
        for d in decs
    ]
    summary = (
        f"Plan hazır: {len(plan.get('tasks', []))} görev. "
        f"Teşhis: {plan.get('diagnosis') or '-'}"
    )
    card = {
        "type": "plan",
        "run_id": str(run.id),
        "diagnosis": plan.get("diagnosis"),
        "summary": plan.get("summary"),
        "items": items,
    }
    return {"summary": summary, "data": {"run_id": str(run.id), "tasks": plan.get("tasks", [])}, "card": card}


# --- kayıt defteri ---


TOOLS: dict[str, dict] = {
    "get_status_brief": {
        "desc": "Hesabın güncel durum özetini verir (takvim, performans, onay bekleyenler).",
        "params": {"type": "object", "properties": {}, "required": []},
        "handler": get_status_brief,
    },
    "list_pending_approvals": {
        "desc": "Onay bekleyen içerikleri listeler (onayla/değişiklik için).",
        "params": {"type": "object", "properties": {}, "required": []},
        "handler": list_pending_approvals,
    },
    "upcoming_holidays": {
        "desc": "Yaklaşan özel günleri (resmî/dinî/temalı) listeler.",
        "params": {
            "type": "object",
            "properties": {"days": {"type": "integer", "description": "Kaç gün ileriye bakılsın"}},
            "required": [],
        },
        "handler": upcoming_holidays,
    },
    "list_recent_decisions": {
        "desc": "Ajanın son kararlarını (gerekçeleriyle) listeler.",
        "params": {"type": "object", "properties": {}, "required": []},
        "handler": list_recent_decisions,
    },
    "create_plan": {
        "desc": "Bu hafta için içerik planı üretir (öneri; üretim/onay ayrı).",
        "params": {
            "type": "object",
            "properties": {"goal": {"type": "string", "description": "Plan hedefi (Türkçe)"}},
            "required": [],
        },
        "handler": create_plan,
    },
}


def schemas() -> list[dict]:
    """LLM'e verilecek OpenAI-uyumlu tool şemaları."""
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": spec["desc"],
                "parameters": spec["params"],
            },
        }
        for name, spec in TOOLS.items()
    ]


def execute(db: Session, project_id: uuid.UUID | None, name: str, args: dict) -> dict:
    spec = TOOLS.get(name)
    if spec is None:
        return {"summary": f"Bilinmeyen araç: {name}", "card": None, "error": True}
    try:
        return spec["handler"](db, project_id, args or {})
    except Exception as exc:  # noqa: BLE001 - araca özel hata
        return {"summary": f"Araç hatası ({name}): {exc}", "card": None, "error": True}
