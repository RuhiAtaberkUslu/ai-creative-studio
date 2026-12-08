"""Faz A — ajan kararlarını gerekçesiyle kaydeden yardımcılar.

Planı "görünmez görevler" olmaktan çıkarıp, her adımı NEDEN ile birlikte
izlenebilir kılar (Kontrol Odası'nın veri kaynağı).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.agent import AgentRun
from app.models.decision import AgentDecision


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def signals_brief(signals: dict) -> dict:
    """Karara iliştirilecek kompakt sinyal özeti (tüm ham veri değil)."""
    if not signals:
        return {}
    perf = signals.get("performance") or {}
    cal = signals.get("calendar") or {}
    mem = signals.get("memory") or {}
    strat = signals.get("strategy") or {}
    return {
        "published": perf.get("published", 0),
        "total_interactions": perf.get("total_interactions", 0),
        "best": perf.get("best"),
        "calendar_upcoming": cal.get("upcoming_count", 0),
        "calendar_empty_days": len(cal.get("empty_days", []) or []),
        "likes": (mem.get("likes") or [])[:3],
        "rejects": (mem.get("rejects") or [])[:3],
        "insights": (mem.get("insights") or [])[:3],
        "cadence": strat.get("cadence") or {},
        "weights": strat.get("weights") or {},
        "tours": len(signals.get("tours") or []),
    }


def record_from_plan(
    db: Session, run: AgentRun, plan_obj, signals: dict
) -> list[AgentDecision]:
    """Bir plandan gerekçeli kararlar üretir (önceki 'proposed' kararları tazeler)."""
    db.execute(
        delete(AgentDecision).where(
            AgentDecision.run_id == run.id, AgentDecision.status == "proposed"
        )
    )
    brief = signals_brief(signals)
    created: list[AgentDecision] = []

    plan_dec = AgentDecision(
        tenant_id=run.tenant_id,
        project_id=run.project_id,
        run_id=run.id,
        kind="plan",
        title=(plan_obj.summary or run.goal or "İçerik planı"),
        rationale=plan_obj.diagnosis or None,
        signals=brief,
        priority=0,
        status="proposed",
        action={"tasks": len(plan_obj.tasks), "goal": run.goal},
        decided_at=_utcnow(),
    )
    db.add(plan_dec)
    created.append(plan_dec)

    tours = {t["id"]: t.get("name") for t in (signals.get("tours") or [])}
    for idx, task in enumerate(plan_obj.tasks, start=1):
        tour_name = tours.get(str(task.tour_id)) if task.tour_id else None
        parts = [task.kind]
        if task.format:
            parts.append(task.format)
        if tour_name:
            parts.append(tour_name)
        task_dec = AgentDecision(
            tenant_id=run.tenant_id,
            project_id=run.project_id,
            run_id=run.id,
            kind="create",
            title=" · ".join(parts),
            rationale=task.rationale or task.note or None,
            signals=brief,
            priority=idx,
            status="proposed",
            action={"task": task.model_dump(mode="json")},
            decided_at=_utcnow(),
        )
        db.add(task_dec)
        created.append(task_dec)
    db.commit()
    ids = [d.id for d in created]
    return list(
        db.execute(
            select(AgentDecision)
            .where(AgentDecision.id.in_(ids))
            .order_by(AgentDecision.priority.asc())
        ).scalars().all()
    )


def list_decisions(
    db: Session,
    *,
    project_id: uuid.UUID | None = None,
    run_id: uuid.UUID | None = None,
    kind: str | None = None,
    limit: int = 100,
) -> list[AgentDecision]:
    stmt = select(AgentDecision).order_by(
        AgentDecision.created_at.desc(), AgentDecision.priority.asc()
    ).limit(limit)
    if project_id:
        stmt = stmt.where(AgentDecision.project_id == project_id)
    if run_id:
        stmt = stmt.where(AgentDecision.run_id == run_id)
    if kind:
        stmt = stmt.where(AgentDecision.kind == kind)
    return list(db.execute(stmt).scalars().all())


def mark_run_decisions(
    db: Session, run: AgentRun, results: list[dict], *, autonomy: str
) -> None:
    """İcra sonrası kararları 'executed' + sonuçla işaretler (gözetim için)."""
    produced = len([r for r in results if r.get("approval_id")])
    plan_dec = db.execute(
        select(AgentDecision).where(
            AgentDecision.run_id == run.id, AgentDecision.kind == "plan"
        )
    ).scalars().first()
    if plan_dec is not None:
        plan_dec.status = "executed"
        plan_dec.outcome = {"produced": produced, "autonomy": autonomy}

    by_index = {r.get("index"): r for r in results if r.get("index") is not None}
    creates = db.execute(
        select(AgentDecision).where(
            AgentDecision.run_id == run.id, AgentDecision.kind == "create"
        )
    ).scalars().all()
    for dec in creates:
        result = by_index.get(dec.priority)
        if result is None:
            continue
        dec.status = "executed"
        dec.outcome = {
            k: result.get(k)
            for k in ("approval_id", "design_id", "video_id", "qc", "error", "skipped")
            if result.get(k) is not None
        }
    db.commit()
