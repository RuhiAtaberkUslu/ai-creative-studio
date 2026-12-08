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


def _resolve_tour(db: Session, project_id: uuid.UUID | None, args: dict):
    """Tur'u id VEYA isimle bulur (model çoğu zaman adı verir)."""
    from app.models.project import Tour

    raw = args.get("tour_id") or args.get("tour")
    if not raw:
        return None
    value = str(raw).strip()
    try:
        tour = db.get(Tour, uuid.UUID(value))
        if tour is not None:
            return tour
    except (ValueError, AttributeError, TypeError):
        pass
    if project_id:
        rows = db.execute(select(Tour).where(Tour.project_id == project_id)).scalars().all()
        low = value.lower()
        for tour in rows:
            name = (tour.name or "").lower()
            if name and (low in name or name in low):
                return tour
    return None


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
    tour = _resolve_tour(db, project_id, args)
    if tour is None:
        return {"summary": "Tur bulunamadı (ad veya id verin).", "card": None}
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
            "id": str(i.id),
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
    from app.models.project import Project
    from app.services import approval as approval_service
    from app.services.design import render_design
    from app.services.qc import evaluate_design
    from app.storage import get_storage

    project = db.get(Project, project_id) if project_id else None
    if project is None:
        return {"summary": "Proje yok.", "card": None}
    tour = _resolve_tour(db, project_id, args)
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


def generate_image(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import imagegen

    prompt = str(args.get("prompt") or "").strip()
    if not prompt:
        return {"summary": "Görsel için bir tanım (prompt) gerekli.", "card": None}
    job = imagegen.create_image_job(
        db, project_id=project_id, prompt=prompt, count=int(args.get("count") or 1)
    )
    imagegen.run_image_job(db, job.id)
    media_ids = (job.result or {}).get("media_ids") or []
    if not media_ids:
        return {"summary": f"Görsel üretilemedi ({job.stage or job.status}).", "card": None}
    return {
        "summary": f"{len(media_ids)} görsel üretildi.",
        "data": {"media_ids": media_ids},
        "card": {"type": "media", "items": [{"media_id": m} for m in media_ids]},
    }


def generate_caption(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    import types

    from app.services.caption import build_caption

    tour = _resolve_tour(db, project_id, args)
    campaign = types.SimpleNamespace(name=(tour.name if tour else "Kampanya"))
    text = build_caption(tour, campaign)
    return {
        "summary": "Caption (metin) hazır.",
        "data": {"caption": text},
        "card": {"type": "text", "title": "Önerilen caption", "text": text},
    }


def make_reel(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.agent.orchestrator import _render_reel_video
    from app.models.project import Project
    from app.services import approval as approval_service

    project = db.get(Project, project_id) if project_id else None
    if project is None:
        return {"summary": "Proje yok.", "card": None}
    tour = _resolve_tour(db, project_id, args)
    video = _render_reel_video(
        db, project, tour, generate_scenes=bool(args.get("generate_scenes", True))
    )
    approval = approval_service.submit_for_approval(
        db, subject_type="video", subject_id=video.id
    )
    return {
        "summary": "Reels hazır ve onaya gönderildi (yayınlanmadı).",
        "data": {"video_id": str(video.id)},
        "card": {"type": "approvals", "items": [_approval_item(db, approval)]},
    }


def regenerate_design(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import approval as approval_service
    from app.services.design import get_design_or_404, regenerate_design as regen
    from app.storage import get_storage

    design = get_design_or_404(db, uuid.UUID(str(args["design_id"])))
    new_design, _media = regen(db, get_storage(), design)
    approval = approval_service.submit_for_approval(
        db, subject_type="design", subject_id=new_design.id
    )
    return {
        "summary": "Tasarım yeniden üretildi ve onaya gönderildi.",
        "data": {"design_id": str(new_design.id)},
        "card": {"type": "approvals", "items": [_approval_item(db, approval)]},
    }


def add_calendar_item(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    import datetime as _dt

    from app.services import calendar as calendar_service

    day = None
    if args.get("date"):
        try:
            day = _dt.date.fromisoformat(str(args["date"]))
        except ValueError:
            day = None
    item = calendar_service.create_item(
        db, project_id=project_id, kind=args.get("kind") or "story",
        scheduled_for=day, note=args.get("note"), format=args.get("format"),
    )
    return {
        "summary": f"{item.scheduled_for} için {item.kind} eklendi.",
        "data": {"item_id": str(item.id)},
        "card": {"type": "calendar", "items": [{
            "id": str(item.id),
            "date": item.scheduled_for.isoformat() if item.scheduled_for else None,
            "kind": item.kind, "status": item.status,
        }]},
    }


def reschedule_item(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    import datetime as _dt

    from app.services import calendar as calendar_service

    item = calendar_service.get_item(db, uuid.UUID(str(args.get("item_id"))))
    if item is None:
        return {"summary": "Takvim öğesi bulunamadı.", "card": None}
    day = None
    if args.get("date"):
        try:
            day = _dt.date.fromisoformat(str(args["date"]))
        except ValueError:
            day = None
    calendar_service.update_item(db, item, scheduled_for=day)
    return {"summary": f"Öğe {item.scheduled_for} tarihine alındı.", "card": None}


def delete_calendar_item(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import calendar as calendar_service

    item = calendar_service.get_item(db, uuid.UUID(str(args.get("item_id"))))
    if item is None:
        return {"summary": "Takvim öğesi bulunamadı.", "card": None}
    calendar_service.delete_item(db, item)
    return {"summary": "Takvim öğesi silindi.", "card": None}


def set_brand_voice(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.models.project import Project
    from app.services.brand_memory import update_voice_profile

    project = db.get(Project, project_id) if project_id else None
    if project is None or not project.brand_id:
        return {"summary": "Marka bağlı değil.", "card": None}
    update_voice_profile(
        db, project.brand_id, tone=args.get("tone"), summary=args.get("summary"),
        status=args.get("status"),
    )
    return {"summary": "Marka sesi güncellendi.", "card": None}


def set_strategy(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import strategy as strategy_service

    if not project_id:
        return {"summary": "Proje yok.", "card": None}
    strategy_service.update_strategy(
        db, project_id, autonomy=args.get("autonomy"), cadence=args.get("cadence"),
        goals=args.get("goals"), kpis=args.get("kpis"),
    )
    return {"summary": "Strateji güncellendi.", "card": None}


def run_director(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.agent import director

    if not project_id:
        return {"summary": "Proje yok.", "card": None}
    run = director.start(db, project_id=project_id, goal=args.get("goal"), trigger="manual")
    run = director.advance(db, run.id)
    if run is None:
        return {"summary": "Direktör çalıştı.", "card": None}
    tasks = (run.plan or {}).get("tasks") or []
    return {
        "summary": f"Direktör turu tamamlandı (durum: {run.status}, {len(tasks)} görev).",
        "data": {"run_id": str(run.id)},
        "card": _plan_card(run),
    }


def recent_activity(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.models.approval import AuditLog

    rows = db.execute(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(int(args.get("limit") or 10))
    ).scalars().all()
    items = [
        {
            "action": r.action, "entity_type": r.entity_type,
            "at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
    return {
        "summary": f"Son {len(items)} işlem kaydı." if items else "Kayıt yok.",
        "data": {"items": items},
        "card": {"type": "activity", "items": items} if items else None,
    }


def refresh_metrics(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import analytics

    ids = _subject_ids(db, project_id)
    if not ids:
        return {"summary": "Metrik için yayınlanmış içerik yok.", "card": None}
    approvals = db.execute(
        select(Approval).where(Approval.subject_id.in_(ids), Approval.state == "published")
    ).scalars().all()
    total = 0
    for approval in approvals:
        try:
            total += len(analytics.collect_approval(db, approval))
        except Exception:  # noqa: BLE001 - tek içerik hatası akışı durdurmaz
            continue
    return {"summary": f"{total} metrik kaydı güncellendi.", "card": None}


def analyze_performance(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    """Metrikleri tazeler ve öğrenir (tür/format/platform ağırlıkları)."""
    from app.services import analytics, learning

    if not project_id:
        return {"summary": "Proje yok.", "card": None}
    ids = _subject_ids(db, project_id)
    if ids:
        approvals = db.execute(
            select(Approval).where(
                Approval.subject_id.in_(ids), Approval.state == "published"
            )
        ).scalars().all()
        for approval in approvals:
            try:
                analytics.collect_approval(db, approval)
            except Exception:  # noqa: BLE001 - tek içerik hatası akışı durdurmaz
                continue
    result = learning.update_learning(db, project_id)
    if not result.get("weights"):
        return {"summary": result.get("summary", "Öğrenme için yeterli metrik yok."), "card": None}
    return {
        "summary": (
            f"Öğrenildi: en iyi tür={result['best'].get('kind')}, "
            f"format={result['best'].get('format')}, platform={result['best'].get('platform')} "
            f"({result['samples']} kayıt)."
        ),
        "data": result,
        "card": {
            "type": "learnings",
            "weights": result.get("weights", {}),
            "best": result.get("best", {}),
            "samples": result.get("samples", 0),
        },
    }


def list_approvals(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    ids = _subject_ids(db, project_id)
    if not ids:
        return {"summary": "Kayıt yok.", "card": None}
    stmt = (
        select(Approval).where(Approval.subject_id.in_(ids))
        .order_by(Approval.created_at.desc()).limit(int(args.get("limit") or 10))
    )
    if args.get("state"):
        stmt = stmt.where(Approval.state == str(args["state"]))
    items = [_approval_item(db, a) for a in db.execute(stmt).scalars().all()]
    return {
        "summary": f"{len(items)} onay kaydı." if items else "Kayıt yok.",
        "data": {"items": items},
        "card": {"type": "approvals", "items": items} if items else None,
    }


def list_jobs(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.models.job import AIJob

    stmt = select(AIJob).order_by(AIJob.created_at.desc()).limit(int(args.get("limit") or 8))
    if project_id:
        stmt = stmt.where(AIJob.project_id == project_id)
    rows = db.execute(stmt).scalars().all()
    items = [
        {"id": str(j.id), "type": j.job_type, "status": j.status,
         "progress": j.progress, "stage": j.stage}
        for j in rows
    ]
    return {
        "summary": f"{len(items)} iş kaydı." if items else "İş yok.",
        "data": {"items": items},
        "card": {"type": "jobs", "items": items} if items else None,
    }


def create_tour(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    import datetime as _dt
    from decimal import Decimal

    from app.models.project import Tour

    name = str(args.get("name") or "").strip()
    if not project_id or not name:
        return {"summary": "Proje ve tur adı gerekli.", "card": None}
    tour = Tour(
        project_id=project_id, name=name[:200],
        destination=args.get("destination"),
        duration_days=args.get("duration_days"),
        campaign_goal=args.get("campaign_goal"),
    )
    if args.get("price") is not None:
        try:
            tour.price = Decimal(str(args["price"]))
            tour.currency = args.get("currency") or "TRY"
        except Exception:  # noqa: BLE001
            pass
    if args.get("start_date"):
        try:
            tour.start_date = _dt.date.fromisoformat(str(args["start_date"]))
        except ValueError:
            pass
    db.add(tour)
    db.commit()
    db.refresh(tour)
    return {
        "summary": f"Tur eklendi: {tour.name}",
        "data": {"tour_id": str(tour.id)},
        "card": {"type": "tour", "tour": {
            "name": tour.name, "destination": tour.destination,
            "duration_days": tour.duration_days,
            "price": float(tour.price) if tour.price is not None else None,
            "currency": tour.currency, "inclusions": [], "exclusions": [],
            "itinerary_count": 0, "campaign_goal": tour.campaign_goal,
        }},
    }


def update_tour(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    import datetime as _dt
    from decimal import Decimal

    from app.models.project import Tour

    tour_id = args.get("tour_id")
    if not tour_id:
        return {"summary": "tour_id gerekli.", "card": None}
    tour = db.get(Tour, uuid.UUID(str(tour_id)))
    if tour is None:
        return {"summary": "Tur bulunamadı.", "card": None}
    if args.get("price") is not None:
        try:
            tour.price = Decimal(str(args["price"]))
        except Exception:  # noqa: BLE001
            pass
    if args.get("start_date"):
        try:
            tour.start_date = _dt.date.fromisoformat(str(args["start_date"]))
        except ValueError:
            pass
    if args.get("campaign_goal") is not None:
        tour.campaign_goal = args.get("campaign_goal")
    db.commit()
    db.refresh(tour)
    return {"summary": f"Tur güncellendi: {tour.name}", "card": None}


def publish_approval(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import approval as approval_service
    from app.services import publishing

    approval = approval_service.get_or_404(db, uuid.UUID(str(args.get("approval_id"))))
    result = publishing.publish_approval(db, approval)
    if result.state == "published":
        return {"summary": "İçerik yayınlandı.", "card": None}
    return {"summary": f"Yayınlanamadı: {result.error or result.state}", "card": None}


def publish_approval(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import approval as approval_service
    from app.services import publishing

    approval = approval_service.get_or_404(db, uuid.UUID(str(args.get("approval_id"))))
    result = publishing.publish_approval(db, approval)
    if result.state == "published":
        return {"summary": "İçerik yayınlandı.", "card": None}
    return {"summary": f"Yayınlanamadı: {result.error or result.state}", "card": None}


def meeting_agenda(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    """Haftalık toplantı gündemi: durum + özel günler + turlar + öneriler (gerçek veriden)."""
    if not project_id:
        return {"summary": "Proje seçili değil.", "card": None}
    days = int(args.get("days") or 30)
    signals = perception.perceive(db, project_id)
    perf = signals.get("performance") or {}
    cal = signals.get("calendar") or {}
    tours = signals.get("tours") or []
    pending = _pending_approvals(db, project_id)
    hol = holidays_service.upcoming(days=days)

    status = {
        "planned": cal.get("upcoming_count", 0),
        "empty_days": len(cal.get("empty_days", []) or []),
        "published": perf.get("published", 0),
        "interactions": perf.get("total_interactions", 0),
        "pending": len(pending),
    }
    suggestions: list[str] = []
    if status["empty_days"]:
        suggestions.append(f"{status['empty_days']} boş gün var; story/gönderi ile doldurulabilir.")
    if hol:
        first = hol[0]
        suggestions.append(f"Yaklaşan: {first['date']} {first['name']} — temalı içerik fırsatı.")
    upcoming_tours = [t for t in tours if t.get("start_date")]
    if upcoming_tours:
        t0 = upcoming_tours[0]
        suggestions.append(f"Yaklaşan tur: {t0['name']} — tanıtım içeriği hazırlanabilir.")
    if status["published"] == 0:
        suggestions.append("Henüz yayın verisi yok; bu hafta ölçüm için içerik yayınlanabilir.")
    if status["pending"]:
        suggestions.append(f"{status['pending']} içerik onay bekliyor; toplantıda karara bağlanabilir.")
    if not suggestions:
        suggestions.append("Durum dengeli; rutin haftalık plan yeterli.")

    card = {
        "type": "meeting",
        "status": status,
        "holidays": hol[:8],
        "tours": [
            {"name": t["name"], "destination": t.get("destination"), "start_date": t.get("start_date")}
            for t in tours[:5]
        ],
        "suggestions": suggestions,
    }
    summary = (
        f"Gündem hazır: {status['planned']} planlı, {status['empty_days']} boş gün, "
        f"{status['pending']} onay bekleyen, {len(hol)} özel gün."
    )
    return {"summary": summary, "data": card, "card": card}


def meeting_notes(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    """Toplantıda alınan kararları marka hafızasına ve strateji notlarına işler."""
    from app.models.project import Project
    from app.services import strategy as strategy_service
    from app.services.brand_memory import add_memory_item

    project = db.get(Project, project_id) if project_id else None
    if project is None:
        return {"summary": "Proje yok.", "card": None}
    decisions = args.get("decisions") or []
    if isinstance(decisions, str):
        decisions = [decisions]
    decisions = [str(d).strip() for d in decisions if str(d).strip()]
    summary = str(args.get("summary") or "").strip()
    if project.brand_id:
        for d in decisions:
            add_memory_item(
                db, brand_id=project.brand_id, kind="guideline", text=d,
                source="meeting", tenant_id=project.tenant_id,
            )
        if summary:
            add_memory_item(
                db, brand_id=project.brand_id, kind="insight", text=summary,
                source="meeting", tenant_id=project.tenant_id,
            )
    if project_id:
        existing = strategy_service.get_strategy(db, project_id)
        note = summary or ("; ".join(decisions))
        if note:
            strategy_service.update_strategy(
                db, project_id, notes=((existing.notes + "\n") if existing and existing.notes else "") + note
            )
    return {
        "summary": f"{len(decisions)} karar hafızaya işlendi.",
        "data": {"decisions": decisions},
        "card": {"type": "notes", "title": "Toplantı kararları", "items": decisions} if decisions else None,
    }


def briefing(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    """Müşteriye sunulacak kısa, teknik olmayan haftalık briefing metni (gerçek veriden)."""
    if not project_id:
        return {"summary": "Proje seçili değil.", "card": None}
    days = int(args.get("days") or 14)
    signals = perception.perceive(db, project_id)
    perf = signals.get("performance") or {}
    cal = signals.get("calendar") or {}
    tours = signals.get("tours") or []
    pending = _pending_approvals(db, project_id)
    hol = holidays_service.upcoming(days=days)

    lines = [
        "Erova — Haftalık Durum ve Plan",
        f"• Yayınlanan: {perf.get('published', 0)} içerik, toplam {perf.get('total_interactions', 0)} etkileşim.",
        f"• Takvim: önümüzdeki {days} günde {cal.get('upcoming_count', 0)} içerik planlı; "
        f"{len(cal.get('empty_days', []) or [])} gün boş.",
        f"• Onay bekleyen: {len(pending)} içerik.",
    ]
    if hol:
        lines.append("• Yaklaşan özel günler: " + ", ".join(f"{h['date']} {h['name']}" for h in hol[:4]))
    if tours:
        t0 = tours[0]
        lines.append(f"• Öne çıkan tur: {t0['name']}" + (f" ({t0['destination']})" if t0.get("destination") else ""))
    lines.append("• Öneri: boş günleri hikâyelerle doldurup yaklaşan özel güne temalı bir içerik hazırlayalım.")
    text = "\n".join(lines)
    return {
        "summary": "Briefing hazır.",
        "data": {"text": text},
        "card": {"type": "text", "title": "Haftalık Briefing", "text": text},
    }


def _community_item(item) -> dict:  # noqa: ANN001
    return {
        "id": str(item.id), "kind": item.kind, "author": item.author,
        "text": item.text, "status": item.status, "draft_reply": item.draft_reply,
    }


def sync_community(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.core.config import get_settings
    from app.services import community

    if not project_id:
        return {"summary": "Proje yok.", "card": None}
    try:
        result = community.sync(db, project_id)
    except Exception as exc:  # noqa: BLE001
        return {"summary": f"Topluluk çekilemedi: {exc}", "card": None}
    summary = f"{result['comments']} yeni yorum, {result['dms']} yeni DM."
    if get_settings().community_auto_reply_enabled:
        try:
            auto = community.auto_reply_new(db, project_id)
            summary += f" {auto.get('replied', 0)} otomatik cevap, {auto.get('escalated', 0)} insana devir."
        except Exception as exc:  # noqa: BLE001
            summary += f" (otomatik cevap hatası: {str(exc)[:80]})"
    if result.get("errors"):
        summary += f" (bazıları alınamadı: {result['errors'][0]})"
    items = community.list_items(db, project_id=project_id, limit=10)
    return {
        "summary": summary,
        "data": result,
        "card": {"type": "community", "items": [_community_item(i) for i in items]} if items else None,
    }


def list_community(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import community

    items = community.list_items(
        db, project_id=project_id, status=args.get("status"), limit=int(args.get("limit") or 20)
    )
    return {
        "summary": f"{len(items)} topluluk kaydı." if items else "Topluluk kaydı yok.",
        "data": {"items": [_community_item(i) for i in items]},
        "card": {"type": "community", "items": [_community_item(i) for i in items]} if items else None,
    }


def draft_community_reply(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import community

    item = community.get_or_404(db, uuid.UUID(str(args.get("item_id"))))
    community.draft_reply(db, item)
    return {
        "summary": "Cevap taslağı hazır (gönderilmedi).",
        "data": {"item_id": str(item.id)},
        "card": {"type": "community", "items": [_community_item(item)]},
    }


def approve_community_reply(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import community

    item = community.get_or_404(db, uuid.UUID(str(args.get("item_id"))))
    community.set_status(db, item, "approved")
    return {"summary": "Taslak onaylandı (henüz gönderilmedi).", "card": None}


def ignore_community_item(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import community

    item = community.get_or_404(db, uuid.UUID(str(args.get("item_id"))))
    community.set_status(db, item, "ignored")
    return {"summary": "Kayıt yok sayıldı.", "card": None}


def handover_community_item(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    """Bir mesajı insana devreder (otomatik cevaplamaz)."""
    from app.services import community

    item = community.get_or_404(db, uuid.UUID(str(args.get("item_id"))))
    item.meta = {**(item.meta or {}), "handover_reason": args.get("reason") or "manuel devir"}
    community.set_status(db, item, "needs_human")
    return {"summary": "İnsana devredildi.", "card": None}


def resolve_community_item(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    """İnsana devredilen bir mesajı çözüldü olarak işaretler."""
    from app.services import community

    item = community.get_or_404(db, uuid.UUID(str(args.get("item_id"))))
    community.set_status(db, item, "resolved")
    return {"summary": "Çözüldü olarak işaretlendi.", "card": None}


def send_community_reply(db: Session, project_id: uuid.UUID | None, args: dict) -> dict:
    from app.services import community

    item = community.get_or_404(db, uuid.UUID(str(args.get("item_id"))))
    try:
        community.send_reply(db, item)
    except Exception as exc:  # noqa: BLE001
        return {"summary": f"Gönderilemedi: {exc}", "card": None}
    return {"summary": "Cevap gönderildi.", "card": None}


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
        "desc": (
            "Yaklaşan RESMÎ/DİNÎ/TEMALI ÖZEL GÜNLERİ (tatiller, 'Dünya X Günü') listeler. "
            "İÇERİK takvimi DEĞİLDİR; planlanmış içerikler için get_calendar kullan."
        ),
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
            "properties": {
                "tour_id": {"type": "string"},
                "tour": {"type": "string", "description": "Tur adı (id bilinmiyorsa)"},
            },
            "required": [],
        },
        "handler": get_tour,
    },
    "get_calendar": {
        "desc": (
            "PROJENİN İÇERİK TAKVİMİNİ listeler (planlanmış gönderi/story/reel içerikleri, "
            "tarih ve durumlarıyla). 'Bu hafta ne planladık / takvimde ne var?' için bunu kullan. "
            "(Tatil/özel günler için upcoming_holidays.)"
        ),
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
                "tour": {"type": "string", "description": "Tur adı (id bilinmiyorsa)"},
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
    "generate_image": {
        "desc": "Bir tanıma göre (prompt) yeni görsel(ler) üretir (yerel ComfyUI).",
        "params": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "İngilizce görsel tanımı"},
                "count": {"type": "integer", "description": "Kaç görsel (varsayılan 1)"},
            },
            "required": ["prompt"],
        },
        "handler": generate_image,
    },
    "generate_caption": {
        "desc": "Bir tur için gönderi metni (caption) üretir.",
        "params": {
            "type": "object",
            "properties": {
                "tour_id": {"type": "string"},
                "tour": {"type": "string", "description": "Tur adı"},
            },
            "required": [],
        },
        "handler": generate_caption,
    },
    "make_reel": {
        "desc": "Bir tur için Reels videosu üretir ve onaya gönderir (yayınlanmaz).",
        "params": {
            "type": "object",
            "properties": {
                "tour_id": {"type": "string"},
                "tour": {"type": "string", "description": "Tur adı"},
                "generate_scenes": {"type": "boolean", "description": "Sahne başına AI görsel (yavaş)"},
            },
            "required": [],
        },
        "handler": make_reel,
    },
    "regenerate_design": {
        "desc": "Mevcut bir tasarımı aynı şablonla yeniden üretir ve onaya gönderir.",
        "params": {
            "type": "object",
            "properties": {"design_id": {"type": "string"}},
            "required": ["design_id"],
        },
        "handler": regenerate_design,
    },
    "add_calendar_item": {
        "desc": (
            "İçerik takvimine elle bir içerik ekler. Kullanıcı TARİH ve TÜR verdiyse hemen ekle; "
            "gereksiz ek soru sorma (not opsiyoneldir)."
        ),
        "params": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "YYYY-AA-GG"},
                "kind": {"type": "string", "enum": ["poster", "story", "reel", "caption", "ad"]},
                "note": {"type": "string"},
                "format": {"type": "string"},
            },
            "required": ["date", "kind"],
        },
        "handler": add_calendar_item,
    },
    "reschedule_item": {
        "desc": "Takvimdeki bir içeriğin tarihini değiştirir.",
        "params": {
            "type": "object",
            "properties": {
                "item_id": {"type": "string"},
                "date": {"type": "string", "description": "YYYY-AA-GG"},
            },
            "required": ["item_id", "date"],
        },
        "handler": reschedule_item,
    },
    "delete_calendar_item": {
        "desc": "Takvimden bir içeriği siler.",
        "params": {
            "type": "object",
            "properties": {"item_id": {"type": "string"}},
            "required": ["item_id"],
        },
        "handler": delete_calendar_item,
    },
    "set_brand_voice": {
        "desc": "Markanın ses/ton profilini günceller (ton, özet).",
        "params": {
            "type": "object",
            "properties": {
                "tone": {"type": "string"},
                "summary": {"type": "string"},
                "status": {"type": "string", "enum": ["draft", "approved"]},
            },
            "required": [],
        },
        "handler": set_brand_voice,
    },
    "set_strategy": {
        "desc": "Hesap stratejisini günceller (otonomi, haftalık kadans, hedefler).",
        "params": {
            "type": "object",
            "properties": {
                "autonomy": {"type": "string", "enum": ["L0", "L1", "L2"]},
                "cadence": {"type": "object"},
                "goals": {"type": "array"},
                "kpis": {"type": "object"},
            },
            "required": [],
        },
        "handler": set_strategy,
    },
    "run_director": {
        "desc": "İçerik Direktörü turunu çalıştırır (plan + otonomiye göre üretim).",
        "params": {
            "type": "object",
            "properties": {"goal": {"type": "string"}},
            "required": [],
        },
        "handler": run_director,
    },
    "recent_activity": {
        "desc": "Sistemdeki son işlemleri (audit) listeler.",
        "params": {
            "type": "object",
            "properties": {"limit": {"type": "integer"}},
            "required": [],
        },
        "handler": recent_activity,
    },
    "refresh_metrics": {
        "desc": "Yayınlanan içeriklerin metriklerini kaynağından yeniden çeker (salt-okuma).",
        "params": {"type": "object", "properties": {}, "required": []},
        "handler": refresh_metrics,
    },
    "analyze_performance": {
        "desc": (
            "Yayın performansından ÖĞRENİR (en iyi tür/format/platform ağırlıklarını çıkarır) "
            "ve bunları sonraki planı besleyecek şekilde kaydeder."
        ),
        "params": {"type": "object", "properties": {}, "required": []},
        "handler": analyze_performance,
    },
    "list_approvals": {
        "desc": "Onay kayıtlarını (tüm durumlar) listeler; duruma göre filtreleyebilir.",
        "params": {
            "type": "object",
            "properties": {
                "state": {"type": "string", "enum": ["in_review", "changes_requested", "approved", "scheduled", "published", "failed"]},
                "limit": {"type": "integer"},
            },
            "required": [],
        },
        "handler": list_approvals,
    },
    "list_jobs": {
        "desc": "Arka plan işlerini (üretim/analiz) durumlarıyla listeler.",
        "params": {
            "type": "object",
            "properties": {"limit": {"type": "integer"}},
            "required": [],
        },
        "handler": list_jobs,
    },
    "create_tour": {
        "desc": "Yeni bir tur ekler (ad, destinasyon, fiyat, süre, tarih).",
        "params": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "destination": {"type": "string"},
                "duration_days": {"type": "integer"},
                "price": {"type": "number"},
                "currency": {"type": "string"},
                "start_date": {"type": "string", "description": "YYYY-AA-GG"},
                "campaign_goal": {"type": "string"},
            },
            "required": ["name"],
        },
        "handler": create_tour,
    },
    "update_tour": {
        "desc": "Bir turun fiyatını/tarihini/hedefini günceller.",
        "params": {
            "type": "object",
            "properties": {
                "tour_id": {"type": "string"},
                "price": {"type": "number"},
                "start_date": {"type": "string"},
                "campaign_goal": {"type": "string"},
            },
            "required": ["tour_id"],
        },
        "handler": update_tour,
    },
    "publish_approval": {
        "desc": "Onaylanmış bir içeriği gerçekten yayınlar (yalnız test profili; ana anahtar kapalıysa engellenir).",
        "params": {
            "type": "object",
            "properties": {"approval_id": {"type": "string"}},
            "required": ["approval_id"],
        },
        "handler": publish_approval,
    },
    "meeting_agenda": {
        "desc": (
            "Haftalık toplantı gündemini hazırlar: durum özeti + yaklaşan özel günler + "
            "turlar + öneri maddeleri. 'Toplantı yapalım / gündem hazırla' için bu."
        ),
        "params": {
            "type": "object",
            "properties": {"days": {"type": "integer", "description": "Özel gün ufku (varsayılan 30)"}},
            "required": [],
        },
        "handler": meeting_agenda,
    },
    "meeting_notes": {
        "desc": "Toplantıda alınan kararları/özeti marka hafızasına ve stratejiye kaydeder.",
        "params": {
            "type": "object",
            "properties": {
                "decisions": {"type": "array", "items": {"type": "string"}},
                "summary": {"type": "string"},
            },
            "required": ["decisions"],
        },
        "handler": meeting_notes,
    },
    "briefing": {
        "desc": "Müşteriye sunulacak kısa, teknik olmayan haftalık briefing metni üretir.",
        "params": {
            "type": "object",
            "properties": {"days": {"type": "integer", "description": "Ufuk (varsayılan 14)"}},
            "required": [],
        },
        "handler": briefing,
    },
    "sync_community": {
        "desc": (
            "Instagram'dan yorum ve DM'leri ÇEKER (getirir) ve listeler. "
            "'yorumları/DM'leri getir', 'yeni yorum var mı' için BU araç."
        ),
        "params": {"type": "object", "properties": {}, "required": []},
        "handler": sync_community,
    },
    "list_community": {
        "desc": (
            "Daha önce çekilmiş topluluk kayıtlarını listeler (YENİDEN ÇEKMEZ). "
            "Yeni getirmek için sync_community kullan."
        ),
        "params": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["new", "drafted", "approved", "sent", "ignored", "needs_human", "resolved"]},
                "limit": {"type": "integer"},
            },
            "required": [],
        },
        "handler": list_community,
    },
    "draft_community_reply": {
        "desc": "Bir yorum/DM için marka sesiyle cevap TASLAĞI yazar (göndermez).",
        "params": {
            "type": "object",
            "properties": {"item_id": {"type": "string"}},
            "required": ["item_id"],
        },
        "handler": draft_community_reply,
    },
    "approve_community_reply": {
        "desc": "Bir cevap taslağını onaylar (gönderme ayrı ve kapılıdır).",
        "params": {
            "type": "object",
            "properties": {"item_id": {"type": "string"}},
            "required": ["item_id"],
        },
        "handler": approve_community_reply,
    },
    "ignore_community_item": {
        "desc": "Bir yorum/DM'i yok sayar.",
        "params": {
            "type": "object",
            "properties": {"item_id": {"type": "string"}},
            "required": ["item_id"],
        },
        "handler": ignore_community_item,
    },
    "send_community_reply": {
        "desc": "Onaylı bir cevabı gönderir (yalnız COMMUNITY_SEND_ENABLED + test profili).",
        "params": {
            "type": "object",
            "properties": {"item_id": {"type": "string"}},
            "required": ["item_id"],
        },
        "handler": send_community_reply,
    },
    "handover_community_item": {
        "desc": "Bir yorum/DM'i insana devreder (otomatik cevaplamaz). Şikayet/rezervasyon/ödeme gibi konular için.",
        "params": {
            "type": "object",
            "properties": {"item_id": {"type": "string"}, "reason": {"type": "string"}},
            "required": ["item_id"],
        },
        "handler": handover_community_item,
    },
    "resolve_community_item": {
        "desc": "İnsana devredilmiş bir mesajı çözüldü olarak işaretler.",
        "params": {
            "type": "object",
            "properties": {"item_id": {"type": "string"}},
            "required": ["item_id"],
        },
        "handler": resolve_community_item,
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


# --- araç yönlendirici (niyete göre ilgili araçları seç) ---

_CORE_TOOLS = [
    "get_status_brief", "list_pending_approvals", "get_calendar",
    "create_plan", "upcoming_holidays", "list_tours", "list_recent_decisions",
]

_TOOL_GROUPS: dict[str, list[str]] = {
    "calendar": ["add_calendar_item", "reschedule_item", "delete_calendar_item"],
    "approvals": [
        "list_approvals", "approve_contents", "reject_content",
        "request_revision", "schedule_approval", "publish_approval",
    ],
    "generate": [
        "generate_design", "generate_image", "generate_caption",
        "make_reel", "regenerate_design",
    ],
    "metrics": ["get_metrics", "refresh_metrics", "analyze_performance"],
    "brand": ["get_brand_profile", "set_brand_voice", "set_strategy", "remember"],
    "meeting": ["meeting_agenda", "meeting_notes", "briefing"],
    "requests": ["open_request", "list_requests"],
    "plan": ["plan_card", "remove_plan_task", "run_director"],
    "admin": ["recent_activity", "list_jobs"],
    "assets": ["list_designs", "list_videos"],
    "tours": ["get_tour", "create_tour", "update_tour"],
    "community": [
        "sync_community", "list_community", "draft_community_reply",
        "approve_community_reply", "ignore_community_item", "send_community_reply",
        "handover_community_item", "resolve_community_item",
    ],
}

_KEYWORDS: dict[str, list[str]] = {
    "calendar": ["takvim", "planla", "tarih", "story", "hikaye", "ekle", "sil", "ertele", "boş gün", "gün"],
    "approvals": ["onay", "onayla", "reddet", "revizyon", "değiştir", "yayın", "zamanla", "bekleyen", "itiraz"],
    "generate": ["üret", "tasarım", "görsel", "reel", "video", "caption", "metin", "afiş", "poster", "oluştur", "hazırla"],
    "metrics": ["metrik", "performans", "istatistik", "etkileşim", "erişim", "beğeni", "görüntüleme", "rapor", "analiz", "öğren", "ağırlık", "ne iyi"],
    "brand": ["marka", "ton", "ses", "strateji", "otonomi", "kadans", "not", "hafıza", "unutma", "hatırla", "kural"],
    "meeting": ["toplantı", "gündem", "briefing", "brief", "özet", "karar", "değerlendirme"],
    "requests": ["istek", "talep"],
    "plan": ["plan", "içerik planı", "direktör"],
    "admin": ["işlem", "aktivite", "log", "geçmiş", "job", "kuyruk"],
    "assets": ["tasarımlar", "videolar", "kütüphane", "liste"],
    "tours": ["tur", "turlar", "fiyat", "destinasyon"],
    "community": ["yorum", "dm", "mesaj", "topluluk", "cevap", "mention", "etiket", "devir", "insan", "şikayet", "sikayet"],
}


def route(text: str) -> list[str]:
    """Kullanıcı mesajına göre ilgili araçları seçer (çekirdek + eşleşen gruplar)."""
    lowered = (text or "").lower()
    selected = list(_CORE_TOOLS)
    matched = False
    for group, keywords in _KEYWORDS.items():
        if any(k in lowered for k in keywords):
            matched = True
            selected.extend(_TOOL_GROUPS[group])
    if not matched:
        for group in ("approvals", "generate", "metrics", "requests"):
            selected.extend(_TOOL_GROUPS[group])
    out: list[str] = []
    for name in selected:
        if name in TOOLS and name not in out:
            out.append(name)
    return out


def schemas_for(names: list[str]) -> list[dict]:
    wanted = set(names)
    return [s for s in schemas() if s["function"]["name"] in wanted]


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
