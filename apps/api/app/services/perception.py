"""Faz A — algılama (PERCEIVE): ajanın karar öncesi baktığı GERÇEK sinyaller.

Salt-okuma. Turlar, takvim boşlukları, gerçek performans (snapshot), marka hafızası
ve strateji ağırlıklarını tek sözlükte toplar. Uydurma sinyal yok.
"""

from __future__ import annotations

import datetime as _dt
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.analytics import PerformanceSnapshot
from app.models.approval import Approval
from app.models.design import Design
from app.models.project import Project, Tour
from app.models.video import Video
from app.services import calendar as calendar_service
from app.services import strategy as strategy_service
from app.services.brand_memory import list_memory_items


def _tours(db: Session, project_id: uuid.UUID) -> list[dict]:
    rows = db.execute(
        select(Tour).where(Tour.project_id == project_id)
        .order_by(Tour.created_at.desc()).limit(10)
    ).scalars().all()
    return [
        {
            "id": str(t.id), "name": t.name, "destination": t.destination,
            "duration_days": t.duration_days,
            "start_date": t.start_date.isoformat() if t.start_date else None,
        }
        for t in rows
    ]


def _days(start: _dt.date, end: _dt.date) -> list[_dt.date]:
    out: list[_dt.date] = []
    cur = start
    while cur <= end:
        out.append(cur)
        cur += _dt.timedelta(days=1)
    return out


def _calendar_signals(db: Session, project_id: uuid.UUID) -> dict:
    today = _dt.date.today()
    end = today + _dt.timedelta(days=14)
    items = calendar_service.list_items(
        db, project_id=project_id, date_from=today, date_to=end
    )
    counts: dict[str, int] = {}
    covered: set[_dt.date] = set()
    for item in items:
        counts[item.kind] = counts.get(item.kind, 0) + 1
        if item.scheduled_for:
            covered.add(item.scheduled_for)
    gaps = [d.isoformat() for d in _days(today, end) if d not in covered]
    upcoming = [
        {
            "date": item.scheduled_for.isoformat() if item.scheduled_for else None,
            "kind": item.kind, "status": item.status,
        }
        for item in items[:20]
    ]
    return {
        "upcoming_count": len(items),
        "counts_by_kind": counts,
        "empty_days": gaps[:14],
        "upcoming": upcoming,
    }


def _engagement(metrics: dict | None) -> int | None:
    if not metrics:
        return None
    for key in ("total_interactions", "likes", "likes_insight"):
        value = metrics.get(key)
        if isinstance(value, (int, float)):
            return int(value)
    return None


def _performance_signals(db: Session, project_id: uuid.UUID, brand_id) -> dict:
    design_ids = list(db.execute(select(Design.id).where(Design.project_id == project_id)).scalars())
    video_ids = list(db.execute(select(Video.id).where(Video.project_id == project_id)).scalars())
    subject_ids = design_ids + video_ids
    if not subject_ids:
        return {"published": 0, "posts": [], "best": None, "worst": None, "total_interactions": 0}
    approvals = db.execute(
        select(Approval).where(
            Approval.subject_id.in_(subject_ids), Approval.state == "published"
        )
    ).scalars().all()
    approval_ids = [a.id for a in approvals]
    if not approval_ids:
        return {"published": 0, "posts": [], "best": None, "worst": None, "total_interactions": 0}
    snaps = db.execute(
        select(PerformanceSnapshot)
        .where(PerformanceSnapshot.approval_id.in_(approval_ids))
        .order_by(
            PerformanceSnapshot.collected_at.desc().nulls_last(),
            PerformanceSnapshot.created_at.desc(),
        )
    ).scalars().all()
    latest: dict[tuple, PerformanceSnapshot] = {}
    for snap in snaps:
        latest.setdefault((snap.approval_id, snap.platform), snap)
    posts: list[dict] = []
    for snap in latest.values():
        metrics = snap.metrics or {}
        posts.append({
            "platform": snap.platform,
            "url": snap.post_url,
            "interactions": _engagement(metrics) or 0,
            "likes": metrics.get("likes"),
            "reach": metrics.get("reach"),
            "views": metrics.get("views"),
        })
    posts.sort(key=lambda p: p["interactions"], reverse=True)
    total = sum(p["interactions"] for p in posts)
    return {
        "published": len(approvals),
        "posts": posts[:10],
        "best": posts[0] if posts else None,
        "worst": posts[-1] if posts else None,
        "total_interactions": total,
    }


def _memory_signals(db: Session, brand_id) -> dict:
    if not brand_id:
        return {"likes": [], "rejects": [], "insights": []}
    return {
        "likes": [i.text for i in list_memory_items(db, brand_id, kind="like", limit=5)],
        "rejects": [i.text for i in list_memory_items(db, brand_id, kind="reject", limit=5)],
        "insights": [i.text for i in list_memory_items(db, brand_id, kind="insight", limit=5)],
    }


def perceive(db: Session, project_id: uuid.UUID) -> dict:
    """Ajanın karar öncesi algıladığı GERÇEK sinyaller (salt-okuma)."""
    project = db.get(Project, project_id)
    if project is None:
        return {}
    strategy = strategy_service.get_strategy(db, project_id)
    return {
        "project_id": str(project_id),
        "brand_id": str(project.brand_id) if project.brand_id else None,
        "tours": _tours(db, project_id),
        "calendar": _calendar_signals(db, project_id),
        "performance": _performance_signals(db, project_id, project.brand_id),
        "memory": _memory_signals(db, project.brand_id),
        "strategy": {
            "pillars": (strategy.pillars if strategy else []) or [],
            "cadence": (strategy.cadence if strategy else {}) or {},
            "weights": (strategy.weights if strategy else {}) or {},
            "goals": (strategy.goals if strategy else []) or [],
        },
    }


def signals_to_text(signals: dict) -> str:
    """Sinyalleri LLM prompt'una girecek kısa Türkçe metne çevirir."""
    if not signals:
        return ""
    lines: list[str] = []
    perf = signals.get("performance") or {}
    if perf.get("published"):
        best = perf.get("best") or {}
        worst = perf.get("worst") or {}
        lines.append(
            f"- Performans: {perf['published']} yayın; toplam etkileşim {perf.get('total_interactions', 0)}."
        )
        if best:
            lines.append(f"  En iyi: {best.get('interactions')} etkileşim ({best.get('platform')}).")
        if worst and worst is not best:
            lines.append(f"  En zayıf: {worst.get('interactions')} etkileşim ({worst.get('platform')}).")
        posts = perf.get("posts") or []
        if posts:
            top = "; ".join(
                f"{p.get('platform')}: {p.get('interactions')} etkileşim" for p in posts[:3]
            )
            lines.append(f"  Ne iyi gitti (öğrenilen): {top}.")
    else:
        lines.append("- Performans: henüz yayınlanmış içerik verisi yok.")
    cal = signals.get("calendar") or {}
    lines.append(
        f"- Takvim (14 gün): planlı {cal.get('upcoming_count', 0)} içerik; "
        f"türler {cal.get('counts_by_kind', {})}; boş gün sayısı {len(cal.get('empty_days', []))}."
    )
    mem = signals.get("memory") or {}
    if mem.get("likes"):
        lines.append("- Beğenilen: " + "; ".join(mem["likes"][:3]))
    if mem.get("rejects"):
        lines.append("- Kaçınılacak: " + "; ".join(mem["rejects"][:3]))
    if mem.get("insights"):
        lines.append("- İçgörüler: " + "; ".join(mem["insights"][:3]))
    strat = signals.get("strategy") or {}
    if strat.get("cadence"):
        lines.append(f"- Haftalık kadans hedefi: {strat['cadence']}.")
    if strat.get("weights"):
        lines.append(f"- Öğrenilen ağırlıklar: {strat['weights']}.")
    return "\n".join(lines)
