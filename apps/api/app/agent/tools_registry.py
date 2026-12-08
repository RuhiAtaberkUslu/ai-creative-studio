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
        "created_at": approval.created_at.isoformat() if approval.created_at else None,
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
    tasks = plan.get("tasks") or []
    items = [
        {
            "index": i,
            "title": " · ".join(str(x) for x in (t.get("kind"), t.get("format")) if x),
            "rationale": t.get("rationale"),
        }
        for i, t in enumerate(tasks, start=1)
    ]
    summary = (
        f"Plan hazır: {len(tasks)} görev. "
        f"Teşhis: {plan.get('diagnosis') or '-'}"
    )
    return {"summary": summary, "data": {"run_id": str(run.id), "tasks": tasks}, "card": _plan_card(run)}


def approve_contents(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import approval as approval_service

    ids = args.get("approval_ids") or []
    if isinstance(ids, str):
        ids = [ids]
    done = 0
    for raw in ids:
        try:
            approval = approval_service.get_or_404(db, uuid.UUID(str(raw)))
            if approval.state in ("in_review", "changes_requested"):
                approval_service.decide(db, approval, approve=True, reviewer="chat")
                done += 1
        except Exception:  # noqa: BLE001 - tek kalem hatası akışı durdurmaz
            continue
    return {
        "summary": f"{done} içerik onaylandı." if done else "Onaylanacak uygun içerik bulunamadı.",
        "data": {"approved": done},
        "card": None,
    }


def reject_content(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import approval as approval_service

    approval = approval_service.get_or_404(db, uuid.UUID(str(args.get("approval_id"))))
    approval_service.decide(
        db, approval, approve=False, reviewer="chat", comment=args.get("reason")
    )
    return {"summary": "İçerik 'yayınlanmayacak' olarak işaretlendi.", "card": None}


def request_revision(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import approval as approval_service

    approval = approval_service.get_or_404(db, uuid.UUID(str(args.get("approval_id"))))
    note = str(args.get("note") or "").strip()
    approval_service.request_changes(db, approval, note=note, reviewer="chat")
    return {
        "summary": "Revizyon istendi; notu hafızaya işledim.",
        "data": {"approval_id": str(approval.id)},
        "card": None,
    }


def _request_item(request) -> dict:  # noqa: ANN001
    return {
        "id": str(request.id),
        "kind": request.kind,
        "title": request.title,
        "status": request.status,
        "created_at": request.created_at.isoformat() if request.created_at else None,
    }


def open_request(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import request as request_service

    description = str(args.get("description") or "").strip()
    title = str(args.get("title") or description[:80] or "İstek")
    request = request_service.create_request(
        db, project_id=project_id, kind=args.get("kind") or "content",
        title=title, description=description or None,
    )
    return {
        "summary": f"İstek açıldı: {request.title}",
        "data": {"request_id": str(request.id)},
        "card": {"type": "requests", "items": [_request_item(request)]},
    }


def list_requests(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import request as request_service

    rows = request_service.list_requests(
        db, project_id=project_id, status=args.get("status")
    )
    items = [_request_item(r) for r in rows]
    return {
        "summary": f"{len(items)} istek kayıtlı." if items else "Kayıtlı istek yok.",
        "data": {"items": items},
        "card": {"type": "requests", "items": items} if items else None,
    }


def remove_plan_task(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    run_id = args.get("run_id")
    index = int(args.get("index") or 0)
    if not run_id:
        return {"summary": "Çalışma id'si gerekli.", "card": None}
    run = orchestrator.get_run(db, uuid.UUID(str(run_id)))
    if run is None:
        return {"summary": "Çalışma bulunamadı.", "card": None}
    run = orchestrator.remove_task(db, run, index)
    return {"summary": f"{index}. görev çıkarıldı.", "card": _plan_card(run)}


def _plan_card(run) -> dict:  # noqa: ANN001
    tasks = (run.plan or {}).get("tasks") or []
    items = [
        {
            "index": i,
            "title": " · ".join(str(x) for x in (t.get("kind"), t.get("format")) if x),
            "rationale": t.get("rationale"),
        }
        for i, t in enumerate(tasks, start=1)
    ]
    return {
        "type": "plan",
        "run_id": str(run.id),
        "diagnosis": (run.plan or {}).get("diagnosis"),
        "items": items,
    }


def plan_card(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    """Güncel planı (canlı görünüm) döndürür."""
    run_id = args.get("run_id")
    if not run_id:
        return {"summary": "Çalışma yok.", "card": None}
    run = orchestrator.get_run(db, uuid.UUID(str(run_id)))
    if run is None:
        return {"summary": "Çalışma bulunamadı.", "card": None}
    tasks = (run.plan or {}).get("tasks") or []
    return {"summary": f"{len(tasks)} görev", "card": _plan_card(run)}


def list_tours(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.models.project import Tour

    if not project_id:
        return {"summary": "Proje seçili değil.", "card": None}
    rows = db.execute(
        select(Tour).where(Tour.project_id == project_id)
        .order_by(Tour.created_at.desc()).limit(20)
    ).scalars().all()
    items = [
        {
            "id": str(t.id), "name": t.name, "destination": t.destination,
            "price": float(t.price) if t.price is not None else None,
            "currency": t.currency,
            "start_date": t.start_date.isoformat() if t.start_date else None,
            "duration_days": t.duration_days,
        }
        for t in rows
    ]
    return {
        "summary": f"{len(items)} tur kayıtlı." if items else "Kayıtlı tur yok.",
        "data": {"items": items},
        "card": {"type": "tours", "items": items} if items else None,
    }


def get_tour(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.models.project import Tour

    not_found = {"summary": "Tur bulunamadı.", "card": None}
    tour_id = args.get("tour_id")
    if not tour_id:
        return not_found
    tour = db.get(Tour, uuid.UUID(str(tour_id)))
    if tour is None:
        return not_found
    detail = {
        "id": str(tour.id), "name": tour.name, "destination": tour.destination,
        "start_date": tour.start_date.isoformat() if tour.start_date else None,
        "end_date": tour.end_date.isoformat() if tour.end_date else None,
        "duration_days": tour.duration_days,
        "price": float(tour.price) if tour.price is not None else None,
        "currency": tour.currency,
        "inclusions": tour.inclusions or [],
        "exclusions": tour.exclusions or [],
        "itinerary_count": len(tour.itinerary or []),
        "campaign_goal": tour.campaign_goal,
    }
    return {
        "summary": f"{tour.name} · {tour.destination or '-'} · "
        f"{tour.duration_days or '?'} gün",
        "data": detail,
        "card": {"type": "tour", "tour": detail},
    }


def get_calendar(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    import datetime as _dt

    from app.services import calendar as calendar_service

    days = int(args.get("days") or 14)
    today = _dt.date.today()
    end = today + _dt.timedelta(days=days)
    items = calendar_service.list_items(
        db, project_id=project_id, date_from=today, date_to=end
    )
    out = [
        {
            "date": i.scheduled_for.isoformat() if i.scheduled_for else None,
            "kind": i.kind, "format": i.format, "status": i.status,
            "design_id": str(i.design_id) if i.design_id else None,
        }
        for i in items
    ]
    return {
        "summary": f"{len(out)} içerik (önümüzdeki {days} gün).",
        "data": {"items": out},
        "card": {"type": "calendar", "items": out} if out else None,
    }


def list_designs(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    rows = db.execute(
        select(Design).where(Design.project_id == project_id)
        .order_by(Design.created_at.desc()).limit(int(args.get("limit") or 8))
    ).scalars().all()
    items = [
        {
            "id": str(d.id), "kind": d.kind, "status": d.status,
            "media_id": str(d.media_file_id),
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in rows
    ]
    return {
        "summary": f"{len(items)} tasarım." if items else "Tasarım yok.",
        "data": {"items": items},
        "card": {"type": "designs", "items": items} if items else None,
    }


def list_videos(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    rows = db.execute(
        select(Video).where(Video.project_id == project_id)
        .order_by(Video.created_at.desc()).limit(int(args.get("limit") or 8))
    ).scalars().all()
    items = [
        {
            "id": str(v.id), "title": v.title, "status": v.status,
            "output_media_id": str(v.output_file_id) if v.output_file_id else None,
        }
        for v in rows
    ]
    return {
        "summary": f"{len(items)} video." if items else "Video yok.",
        "data": {"items": items},
        "card": {"type": "videos", "items": items} if items else None,
    }


def get_metrics(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import analytics

    ids = _subject_ids(db, project_id)
    if not ids:
        return {"summary": "Yayınlanmış içerik yok.", "card": None}
    approvals = db.execute(
        select(Approval).where(
            Approval.subject_id.in_(ids), Approval.state == "published"
        )
    ).scalars().all()
    items: list[dict] = []
    total = 0
    for approval in approvals:
        for platform, snap in analytics.approval_metrics(db, approval.id).items():
            metrics = snap.metrics or {}
            interactions = metrics.get("total_interactions") or metrics.get("likes") or 0
            total += int(interactions)
            items.append({
                "approval_id": str(approval.id), "platform": platform, "url": snap.post_url,
                "interactions": int(interactions), "likes": metrics.get("likes"),
                "reach": metrics.get("reach"), "views": metrics.get("views"),
                "saves": metrics.get("saves"), "comments": metrics.get("comments"),
            })
    items.sort(key=lambda x: x["interactions"], reverse=True)
    return {
        "summary": f"{len(items)} yayın metrik kaydı; toplam {total} etkileşim."
        if items else "Henüz metrik yok.",
        "data": {"items": items, "total": total},
        "card": {"type": "metrics", "items": items, "total": total} if items else None,
    }


def get_brand_profile(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.models.project import Project
    from app.services import strategy as strategy_service
    from app.services.brand_memory import get_voice_profile, list_memory_items

    project = db.get(Project, project_id) if project_id else None
    if project is None or not project.brand_id:
        return {"summary": "Marka bağlı değil.", "card": None}
    profile = get_voice_profile(db, project.brand_id)
    strategy = strategy_service.get_strategy(db, project_id)
    data = {
        "brand": project.name,
        "tone": profile.tone if profile else None,
        "summary": profile.summary if profile else None,
        "voice_status": profile.status if profile else None,
        "likes": [i.text for i in list_memory_items(db, project.brand_id, kind="like", limit=5)],
        "rejects": [i.text for i in list_memory_items(db, project.brand_id, kind="reject", limit=5)],
        "insights": [i.text for i in list_memory_items(db, project.brand_id, kind="insight", limit=5)],
        "cadence": (strategy.cadence if strategy else {}) or {},
        "autonomy": strategy.autonomy if strategy else None,
    }
    return {"summary": "Marka profili getirildi.", "data": data, "card": {"type": "brand", "data": data}}


def generate_design(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.agent import tools as agent_tools
    from app.models.project import Project, Tour
    from app.services import approval as approval_service
    from app.services.design import render_design
    from app.services.qc import evaluate_design
    from app.storage import get_storage

    project = db.get(Project, project_id) if project_id else None
    if project is None:
        return {"summary": "Proje yok.", "card": None}
    tour = db.get(Tour, uuid.UUID(str(args["tour_id"]))) if args.get("tour_id") else None
    storage = get_storage()
    template = agent_tools.select_template(db, project)
    hero = agent_tools.project_hero(db, storage, project.id)
    logo = agent_tools.brand_logo(db, storage, project)
    fmt = agent_tools.format_id_for(args.get("format"), args.get("kind"))
    design, media = render_design(
        db, storage, template=template, project=project, tour=tour,
        hero_bytes=hero, logo_bytes=logo, format_id=fmt,
    )
    report = evaluate_design(db, design)
    approval = approval_service.submit_for_approval(
        db, subject_type="design", subject_id=design.id
    )
    return {
        "summary": f"Tasarım üretildi ve onaya gönderildi (QC: {report.status}).",
        "data": {"design_id": str(design.id), "approval_id": str(approval.id)},
        "card": {"type": "approvals", "items": [_approval_item(db, approval)]},
    }


def schedule_approval(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    import datetime as _dt

    from app.services import approval as approval_service

    approval_id = args.get("approval_id")
    if not approval_id:
        return {"summary": "approval_id gerekli.", "card": None}
    approval = approval_service.get_or_404(db, uuid.UUID(str(approval_id)))
    when = None
    if args.get("date"):
        try:
            day = _dt.date.fromisoformat(str(args["date"]))
            when = _dt.datetime.combine(day, _dt.time(9, 0), tzinfo=_dt.timezone.utc)
        except ValueError:
            when = None
    approval_service.schedule(db, approval, scheduled_at=when)
    return {
        "summary": f"İçerik zamanlandı ({when.date().isoformat() if when else 'hemen'}).",
        "card": None,
    }


def remember(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.models.project import Project
    from app.services.brand_memory import add_memory_item

    project = db.get(Project, project_id) if project_id else None
    text = str(args.get("text") or "").strip()
    if project is None or not project.brand_id or not text:
        return {"summary": "Kaydedilecek not/marka yok.", "card": None}
    add_memory_item(
        db, brand_id=project.brand_id, kind=args.get("kind") or "guideline",
        text=text, source="chat", tenant_id=project.tenant_id,
    )
    return {"summary": "Not marka hafızasına eklendi.", "card": None}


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
    "approve_contents": {
        "desc": "Seçili içerikleri toplu onaylar (approval id listesi).",
        "params": {
            "type": "object",
            "properties": {
                "approval_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Onaylanacak approval id'leri",
                }
            },
            "required": ["approval_ids"],
        },
        "handler": approve_contents,
    },
    "reject_content": {
        "desc": "Bir içeriği 'yayınlanmayacak' olarak işaretler (opsiyonel gerekçe).",
        "params": {
            "type": "object",
            "properties": {
                "approval_id": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["approval_id"],
        },
        "handler": reject_content,
    },
    "request_revision": {
        "desc": "Bir içerik için değişiklik/revizyon ister (serbest metin not).",
        "params": {
            "type": "object",
            "properties": {
                "approval_id": {"type": "string"},
                "note": {"type": "string", "description": "Müşteri ne istiyor (Türkçe)"},
            },
            "required": ["approval_id", "note"],
        },
        "handler": request_revision,
    },
    "open_request": {
        "desc": "Plan dışı içerik isteği açar (tek görsel, 'şunu değiştir', ek içerik).",
        "params": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": ["image", "change", "content"]},
                "title": {"type": "string"},
                "description": {"type": "string"},
            },
            "required": ["description"],
        },
        "handler": open_request,
    },
    "list_requests": {
        "desc": "Kayıtlı içerik isteklerini listeler.",
        "params": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["open", "in_progress", "done", "cancelled"]}
            },
            "required": [],
        },
        "handler": list_requests,
    },
    "remove_plan_task": {
        "desc": "Üretilen bir plandan bir görevi (maddeyi) çıkarır; takvim güncellenir.",
        "params": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "index": {"type": "integer", "description": "Çıkarılacak görevin sırası (1'den)"},
            },
            "required": ["run_id", "index"],
        },
        "handler": remove_plan_task,
    },
    "plan_card": {
        "desc": "Bir çalışmanın güncel planını (canlı görünüm) döndürür.",
        "params": {
            "type": "object",
            "properties": {"run_id": {"type": "string"}},
            "required": ["run_id"],
        },
        "handler": plan_card,
    },
    "list_tours": {
        "desc": "Projedeki turları listeler (ad, destinasyon, fiyat, tarih, süre).",
        "params": {"type": "object", "properties": {}, "required": []},
        "handler": list_tours,
    },
    "get_tour": {
        "desc": "Bir turun tüm detayını verir (dahil/hariç, program, fiyat).",
        "params": {
            "type": "object",
            "properties": {"tour_id": {"type": "string"}},
            "required": ["tour_id"],
        },
        "handler": get_tour,
    },
    "get_calendar": {
        "desc": "Yaklaşan içerik takvimini listeler (tarih, tür, durum).",
        "params": {
            "type": "object",
            "properties": {"days": {"type": "integer", "description": "Kaç gün ileri"}},
            "required": [],
        },
        "handler": get_calendar,
    },
    "list_designs": {
        "desc": "Son üretilen tasarımları listeler.",
        "params": {
            "type": "object",
            "properties": {"limit": {"type": "integer"}},
            "required": [],
        },
        "handler": list_designs,
    },
    "list_videos": {
        "desc": "Son üretilen videoları/Reels'leri listeler.",
        "params": {
            "type": "object",
            "properties": {"limit": {"type": "integer"}},
            "required": [],
        },
        "handler": list_videos,
    },
    "get_metrics": {
        "desc": "Yayınlanan içeriklerin performans metriklerini verir (etkileşim, erişim, görüntüleme).",
        "params": {"type": "object", "properties": {}, "required": []},
        "handler": get_metrics,
    },
    "get_brand_profile": {
        "desc": "Marka kimliğini verir (ton, özet, beğenilenler, kaçınılacaklar, içgörüler, kadans, otonomi).",
        "params": {"type": "object", "properties": {}, "required": []},
        "handler": get_brand_profile,
    },
    "generate_design": {
        "desc": "Bir tur için tasarım üretir ve onaya gönderir (yayınlanmaz).",
        "params": {
            "type": "object",
            "properties": {
                "tour_id": {"type": "string"},
                "format": {"type": "string", "enum": ["4:5", "1:1", "9:16", "16:9"]},
                "kind": {"type": "string", "enum": ["poster", "story", "ad"]},
            },
            "required": [],
        },
        "handler": generate_design,
    },
    "schedule_approval": {
        "desc": "Onaylanmış bir içeriği bir tarihe zamanlar (yayın anahtarı yine kapılı).",
        "params": {
            "type": "object",
            "properties": {
                "approval_id": {"type": "string"},
                "date": {"type": "string", "description": "YYYY-AA-GG"},
            },
            "required": ["approval_id"],
        },
        "handler": schedule_approval,
    },
    "remember": {
        "desc": "Müşterinin söylediği kalıcı bir notu marka hafızasına yazar.",
        "params": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "kind": {"type": "string", "enum": ["guideline", "like", "reject", "insight"]},
            },
            "required": ["text"],
        },
        "handler": remember,
    },
}

# Sohbet arayüzünün CANLI yeniden çekebileceği kart türleri (salt-okuma araçlar).
LIVE_CARD_TOOLS: dict[str, str] = {
    "brief": "get_status_brief",
    "approvals": "list_pending_approvals",
    "requests": "list_requests",
    "decisions": "list_recent_decisions",
    "holidays": "upcoming_holidays",
    "plan": "plan_card",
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
