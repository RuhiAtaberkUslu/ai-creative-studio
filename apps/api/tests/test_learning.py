"""Faz 2c — öğrenme (metrik → ağırlık) testleri."""

from __future__ import annotations

import datetime as _dt

from sqlalchemy.orm import Session

from app.agent import tools_registry
from app.models.analytics import PerformanceSnapshot
from app.models.approval import Approval
from app.models.brand_memory import BrandMemoryItem
from app.models.design import Design
from app.services import learning
from app.services import strategy as strategy_service


def _published(
    session: Session, project, media_file, *, width: int, height: int, interactions: int
) -> Design:
    design = Design(
        project_id=project.id, media_file_id=media_file.id, kind="post",
        status="approved", format={"width": width, "height": height},
    )
    session.add(design)
    session.commit()
    approval = Approval(
        subject_type="design", subject_id=design.id, status="approved", state="published"
    )
    session.add(approval)
    session.commit()
    session.add(
        PerformanceSnapshot(
            approval_id=approval.id, subject_type="design", subject_id=design.id,
            platform="instagram", metrics={"total_interactions": interactions},
            collected_at=_dt.datetime.now(_dt.timezone.utc),
        )
    )
    session.commit()
    return design


def test_compute_weights(session: Session, project, media_file) -> None:
    _published(session, project, media_file, width=1080, height=1350, interactions=10)  # 4:5
    _published(session, project, media_file, width=1080, height=1920, interactions=30)  # 9:16
    weights = learning.compute_weights(session, project.id)
    assert weights["samples"] == 2
    assert weights["format"]["9:16"] == 1.0
    assert weights["format"]["4:5"] < 1.0
    assert weights["kind"]["post"] == 1.0


def test_update_learning_writes_weights_and_memory(session: Session, project, media_file) -> None:
    _published(session, project, media_file, width=1080, height=1920, interactions=5)
    result = learning.update_learning(session, project.id)
    assert result["samples"] == 1

    strategy = strategy_service.get_strategy(session, project.id)
    assert strategy.weights.get("format", {}).get("9:16") == 1.0

    items = (
        session.query(BrandMemoryItem)
        .filter(BrandMemoryItem.brand_id == project.brand_id, BrandMemoryItem.source == "metrics")
        .all()
    )
    assert any("Öğrenilen performans" in i.text for i in items)


def test_analyze_performance_tool(session: Session, project, media_file) -> None:
    _published(session, project, media_file, width=1080, height=1350, interactions=7)
    r = tools_registry.execute(session, project.id, "analyze_performance", {})
    assert r["card"]["type"] == "learnings"
    assert r["card"]["samples"] == 1


def test_learning_no_data(session: Session, project) -> None:
    result = learning.update_learning(session, project.id)
    assert result["samples"] == 0
