"""Faz 2c — Öğrenme servisi.

Yayınlanan içeriklerin GERÇEK metriklerinden öğrenilen **ağırlıklar** çıkarır
(tür/format/platform) ve bunları stratejiye + marka hafızasına yazar. Böylece
bir sonraki plan üretimi "ne iyi gitti" bilgisini kullanır.

Uydurma metrik yok: yalnızca kayıtlı snapshot'lardan hesaplanır.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.approval import Approval
from app.models.design import Design
from app.models.project import Project
from app.services import analytics, strategy as strategy_service
from app.services.brand_memory import add_memory_item

_ASPECT_BY_DIM = {
    (1080, 1350): "4:5",
    (1080, 1080): "1:1",
    (1080, 1920): "9:16",
    (1920, 1080): "16:9",
}


def _interactions(metrics: dict | None) -> int:
    if not metrics:
        return 0
    for key in ("total_interactions", "likes", "likes_insight"):
        value = metrics.get(key)
        if isinstance(value, (int, float)):
            return int(value)
    return 0


def _attributes(db: Session, approval: Approval) -> dict:
    """Bir onayın öğrenme özellikleri: tür + format."""
    if approval.subject_type == "video":
        return {"kind": "video", "format": "9:16"}
    design = db.get(Design, approval.subject_id)
    if design is None:
        return {"kind": approval.subject_type, "format": None}
    fmt = design.format or {}
    aspect = _ASPECT_BY_DIM.get((fmt.get("width"), fmt.get("height")))
    return {"kind": design.kind or "design", "format": aspect}


def _normalize(avg: dict[str, float]) -> dict[str, float]:
    values = [v for v in avg.values() if v > 0]
    if not values:
        return {}
    top = max(values)
    return {k: round(v / top, 3) for k, v in avg.items() if v > 0}


def compute_weights(db: Session, project_id: uuid.UUID) -> dict:
    """Kayıtlı metriklerden tür/format/platform ağırlıklarını hesaplar."""
    design_ids = list(db.execute(select(Design.id).where(Design.project_id == project_id)).scalars())
    from app.models.video import Video

    video_ids = list(db.execute(select(Video.id).where(Video.project_id == project_id)).scalars())
    subject_ids = design_ids + video_ids
    if not subject_ids:
        return {"samples": 0}
    approvals = db.execute(
        select(Approval).where(
            Approval.subject_id.in_(subject_ids), Approval.state == "published"
        )
    ).scalars().all()

    sums: dict[str, dict[str, float]] = {"kind": {}, "format": {}, "platform": {}}
    counts: dict[str, dict[str, int]] = {"kind": {}, "format": {}, "platform": {}}
    samples = 0
    for approval in approvals:
        latest = analytics.approval_metrics(db, approval.id)
        if not latest:
            continue
        attrs = _attributes(db, approval)
        for snapshot in latest.values():
            value = _interactions(snapshot.metrics)
            keys = {
                "kind": attrs.get("kind"),
                "format": attrs.get("format"),
                "platform": snapshot.platform,
            }
            for dim, key in keys.items():
                if not key:
                    continue
                sums[dim][key] = sums[dim].get(key, 0.0) + value
                counts[dim][key] = counts[dim].get(key, 0) + 1
            samples += 1

    weights: dict[str, dict[str, float]] = {}
    for dim in ("kind", "format", "platform"):
        avg = {k: sums[dim][k] / counts[dim][k] for k in sums[dim] if counts[dim][k]}
        weights[dim] = _normalize(avg)
    weights["samples"] = samples
    return weights


def _best(weights: dict, dim: str) -> str | None:
    items = weights.get(dim) or {}
    if not items:
        return None
    return max(items, key=items.get)  # type: ignore[arg-type]


def update_learning(db: Session, project_id: uuid.UUID) -> dict:
    """Ağırlıkları hesaplar, stratejiye + hafızaya yazar; özet döndürür."""
    weights = compute_weights(db, project_id)
    has_signal = any((weights.get(d) or {}) for d in ("kind", "format", "platform"))
    if not weights.get("samples") or not has_signal:
        return {
            "samples": weights.get("samples", 0),
            "weights": None,
            "summary": "Öğrenme için henüz anlamlı metrik yok.",
        }

    strategy_service.update_strategy(db, project_id, weights=weights)
    project = db.get(Project, project_id)
    if project and project.brand_id:
        best_kind = _best(weights, "kind")
        best_format = _best(weights, "format")
        best_platform = _best(weights, "platform")
        text = (
            f"Öğrenilen performans: en iyi tür={best_kind}, format={best_format}, "
            f"platform={best_platform} ({weights.get('samples')} kayıt)."
        )
        add_memory_item(
            db, brand_id=project.brand_id, kind="insight", text=text,
            source="metrics", tenant_id=project.tenant_id,
        )
    return {
        "samples": weights.get("samples", 0),
        "weights": weights,
        "best": {
            "kind": _best(weights, "kind"),
            "format": _best(weights, "format"),
            "platform": _best(weights, "platform"),
        },
        "summary": "Öğrenme güncellendi (tür/format/platform ağırlıkları).",
    }
