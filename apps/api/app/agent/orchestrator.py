"""Orkestratör (dry-run): hedefi plana çevirir. İçerik ÜRETMEZ, yayın YAPMAZ.

PERCEIVE (tur + marka) → PLAN (LLM + doğrulama) → kaydet. Yürütme (ACT) ve
değerlendirme (EVALUATE) sonraki parçalarda eklenir.
"""

from __future__ import annotations

import datetime as _dt
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import planner
from app.agent import decisions as decisions_mod
from app.agent import tools as agent_tools
from app.core.config import get_settings
from app.core.errors import ValidationError
from app.models.agent import AgentRun
from app.models.project import Project, Tour
from app.models.video import Video
from app.providers import text_provider_for_brain
from app.schemas.agent import AgentPlan
from app.services import calendar as calendar_service
from app.services import motion as motion_service
from app.services import perception
from app.services import storyboard as storyboard_service
from app.services.approval import submit_for_approval
from app.services.brand_memory import brand_context as build_brand_context
from app.services.design import render_design
from app.services.qc import evaluate_design
from app.services.tenant import default_tenant_id, provider_settings_for_project, tenant_id_for_project
from app.storage import get_storage

DEFAULT_GOAL = "Bu hafta için içerik planı"


def create_run(
    db: Session, *, project_id: uuid.UUID, goal: str | None = None, trigger: str = "manual"
) -> AgentRun:
    run = AgentRun(
        tenant_id=tenant_id_for_project(db, project_id) or default_tenant_id(db),
        project_id=project_id,
        goal=goal or DEFAULT_GOAL,
        trigger=trigger,
        status="planning",
        plan={},
        steps=[],
        budget={},
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def _tours(db: Session, project_id: uuid.UUID | None) -> list[dict]:
    if not project_id:
        return []
    rows = db.execute(
        select(Tour).where(Tour.project_id == project_id)
        .order_by(Tour.created_at.desc()).limit(10)
    ).scalars().all()
    return [
        {
            "id": str(t.id),
            "name": t.name,
            "destination": t.destination,
            "duration_days": t.duration_days,
        }
        for t in rows
    ]


def plan_run(
    db: Session, run: AgentRun, *, provider=None, max_items: int | None = None,
    horizon_days: int | None = None,
) -> AgentRun:
    settings = get_settings()
    max_items = max_items or settings.agent_max_items
    horizon_days = horizon_days or settings.agent_horizon_days
    project = db.get(Project, run.project_id) if run.project_id else None
    provider = provider or text_provider_for_brain(
        provider_settings_for_project(db, run.project_id)
    )
    run.provider = provider.name
    run.budget = {"max_items": max_items, "horizon_days": horizon_days}
    try:
        signals = perception.perceive(db, run.project_id) if run.project_id else {}
        tours = signals.get("tours") or _tours(db, run.project_id)
        context = build_brand_context(db, project.brand_id if project else None)
        plan_obj = planner.plan(
            provider, goal=run.goal or "", brand_context=context, tours=tours,
            max_items=max_items, horizon_days=horizon_days,
            signals_text=perception.signals_to_text(signals),
        )
        reflected = False
        changed = False
        if settings.agent_reflection_enabled:
            before = plan_obj.model_dump(mode="json")
            plan_obj = planner.reflect(
                provider, plan_obj=plan_obj,
                signals_text=perception.signals_to_text(signals),
                valid_tour_ids={uuid.UUID(str(t["id"])) for t in tours},
                max_items=max_items, today=_dt.date.today(), horizon_days=horizon_days,
            )
            reflected = True
            changed = plan_obj.model_dump(mode="json") != before
        run.plan = plan_obj.model_dump(mode="json")
        run.status = "planned"
        run.error = None
        run.steps = (run.steps or []) + [
            {
                "step": "plan", "status": "ok", "tasks": len(plan_obj.tasks),
                "provider": provider.name, "reflection": reflected,
                "reflection_changed": changed,
                "diagnosis": (plan_obj.diagnosis or "")[:280],
            }
        ]
        # Gerekçeli kararları kaydet (Kontrol Odası kaynağı).
        decisions_mod.record_from_plan(db, run, plan_obj, signals)
        # Takvimi kendini doldur: plan görevleri takvim öğelerine dönüşür.
        calendar_service.materialize_from_run(db, run)
    except Exception as exc:  # noqa: BLE001 - çalışma kaydına yaz
        run.status = "failed"
        run.error = str(exc)[:500]
        run.steps = (run.steps or []) + [
            {"step": "plan", "status": "error", "error": str(exc)[:300]}
        ]
    db.commit()
    db.refresh(run)
    return run


def _render_reel_video(
    db: Session, project: Project, tour: Tour | None, *,
    provider=None, generate_scenes: bool = True,
) -> Video:
    """Reel için storyboard + motion ile gerçek MP4 üretir (zengin mod)."""
    sb_job = storyboard_service.create_storyboard_job(
        db, project=project, campaign=None, tour=tour
    )
    storyboard_service.run_storyboard_job(db, sb_job.id, provider=provider)
    db.refresh(sb_job)
    video_id = (sb_job.result or {}).get("video_id")
    if not video_id:
        raise RuntimeError("Storyboard video üretmedi.")
    video = db.get(Video, uuid.UUID(str(video_id)))
    if video is None:
        raise RuntimeError("Video kaydı bulunamadı.")
    m_job = motion_service.create_motion_job(db, video, generate_scenes=generate_scenes)
    motion_service.run_motion_job(db, m_job.id)
    db.refresh(video)
    return video


def execute_run(
    db: Session, run: AgentRun, *, storage=None, provider=None, generate_scenes=None,
) -> AgentRun:
    """Planı icra eder (ACT): tasarım/video/caption üretir, onaya gönderir. Yayın yapmaz."""
    settings = get_settings()
    generate_scenes = (
        settings.agent_reel_generate_scenes if generate_scenes is None else generate_scenes
    )
    storage = storage or get_storage()
    project = db.get(Project, run.project_id) if run.project_id else None
    if project is None:
        run.status = "failed"
        run.error = "Proje bulunamadı."
        db.commit()
        db.refresh(run)
        return run

    template = agent_tools.select_template(db, project)
    hero = agent_tools.project_hero(db, storage, project.id)
    logo = agent_tools.brand_logo(db, storage, project)

    results: list[dict] = []
    for idx, task in enumerate((run.plan or {}).get("tasks", []), start=1):
        kind = task.get("kind")
        tour = db.get(Tour, uuid.UUID(str(task["tour_id"]))) if task.get("tour_id") else None
        entry: dict = {"index": idx, "kind": kind}
        try:
            if kind in agent_tools.REEL_KINDS:
                video = _render_reel_video(
                    db, project, tour,
                    provider=provider or text_provider_for_brain(
                        provider_settings_for_project(db, run.project_id)
                    ),
                    generate_scenes=generate_scenes,
                )
                approval = submit_for_approval(db, subject_type="video", subject_id=video.id)
                entry.update({
                    "kind": "reel", "video_id": str(video.id),
                    "output_media_id": str(video.output_file_id), "approval_id": str(approval.id),
                })
                calendar_service.link_artifact(
                    db, agent_run_id=run.id, task_index=idx, approval_id=approval.id,
                    status="in_review", meta_extra={"video_id": str(video.id)},
                )
            elif kind in agent_tools.DESIGN_KINDS:
                fmt_id = agent_tools.format_id_for(task.get("format"), kind)
                design, media = render_design(
                    db, storage, template=template, project=project, tour=tour,
                    hero_bytes=hero, logo_bytes=logo, format_id=fmt_id,
                )
                report = evaluate_design(db, design)
                retries = 0
                while report.status == "error" and retries < 1:
                    design, media = render_design(
                        db, storage, template=template, project=project, tour=tour,
                        hero_bytes=hero, logo_bytes=logo, format_id=fmt_id,
                    )
                    report = evaluate_design(db, design)
                    retries += 1
                approval = submit_for_approval(db, subject_type="design", subject_id=design.id)
                entry.update({
                    "design_id": str(design.id), "media_id": str(media.id),
                    "approval_id": str(approval.id), "qc": report.status, "retries": retries,
                })
                calendar_service.link_design(
                    db, agent_run_id=run.id, task_index=idx,
                    design_id=design.id, approval_id=approval.id, status="in_review",
                )
            elif kind in agent_tools.CAPTION_KINDS:
                entry["caption"] = agent_tools.caption_for_tour(tour)
            else:
                entry.update({"skipped": True, "reason": "bu içerik tipi henüz icra edilmiyor"})
        except Exception as exc:  # noqa: BLE001 - görev bazında hata
            entry["error"] = str(exc)[:200]
        results.append(entry)

    produced = [r for r in results if r.get("approval_id")]
    run.status = "waiting_approval" if produced else "done"
    run.error = None
    run.steps = (run.steps or []) + [{"step": "execute", "results": results}]
    db.commit()
    db.refresh(run)
    return run


def get_run(db: Session, run_id: uuid.UUID) -> AgentRun | None:
    return db.get(AgentRun, run_id)


def remove_task(
    db: Session, run: AgentRun, index: int, *, signals: dict | None = None
) -> AgentRun:
    """Plan içinden bir görevi çıkarır; takvimi ve kararları yeniden üretir."""
    plan = dict(run.plan or {})
    tasks = list(plan.get("tasks") or [])
    idx = index - 1
    if idx < 0 or idx >= len(tasks):
        raise ValidationError(f"Görev bulunamadı: {index}")
    tasks.pop(idx)
    plan["tasks"] = tasks
    run.plan = plan
    db.commit()
    calendar_service.reset_for_run(db, run)
    try:
        plan_obj = AgentPlan.model_validate(plan)
        decisions_mod.record_from_plan(db, run, plan_obj, signals or {})
    except Exception:  # noqa: BLE001 - kararlar kritik değil
        pass
    db.refresh(run)
    return run


def list_runs(db: Session, *, project_id: uuid.UUID | None = None, limit: int = 50) -> list[AgentRun]:
    stmt = select(AgentRun).order_by(AgentRun.created_at.desc()).limit(limit)
    if project_id:
        stmt = stmt.where(AgentRun.project_id == project_id)
    return list(db.execute(stmt).scalars().all())
