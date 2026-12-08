"""Faz 2 — İstatistik (insights) API endpoint'leri.

Salt-okuma: metrikleri toplar/görüntüler. Yayın (yazma) yapmaz; ``PUBLISHING_ENABLED``
kilidinden bağımsızdır.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.analytics import ApprovalAnalyticsRead, SnapshotRead, SummaryRead
from app.services import analytics as analytics_service
from app.services import approval as approval_service

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _to_read(db: Session, approval) -> ApprovalAnalyticsRead:
    latest = analytics_service.approval_metrics(db, approval.id)
    return ApprovalAnalyticsRead(
        approval_id=approval.id,
        subject_type=approval.subject_type,
        request_id=analytics_service.approval_request_id(approval),
        snapshots=[SnapshotRead.model_validate(s) for s in latest.values()],
    )


@router.get("/summary", response_model=SummaryRead)
def summary() -> SummaryRead:
    """Hesap düzeyi toplam görüntüleme/erişim özeti (Upload-Post, salt-okuma)."""
    return SummaryRead(raw=analytics_service.client_summary())


@router.get("/approvals/{approval_id}", response_model=ApprovalAnalyticsRead)
def approval_analytics(
    approval_id: uuid.UUID, db: Session = Depends(get_db)
) -> ApprovalAnalyticsRead:
    """Bir yayının en güncel platform metrikleri (kayıtlı snapshot'lardan)."""
    approval = approval_service.get_or_404(db, approval_id)
    return _to_read(db, approval)


@router.post("/approvals/{approval_id}/collect", response_model=ApprovalAnalyticsRead)
def collect_approval_metrics(
    approval_id: uuid.UUID, db: Session = Depends(get_db)
) -> ApprovalAnalyticsRead:
    """Metrikleri gerçek kaynaktan çek (salt-okuma) ve kaydet."""
    approval = approval_service.get_or_404(db, approval_id)
    analytics_service.collect_approval(db, approval)
    return _to_read(db, approval)


@router.post("/collect-due")
def collect_due(
    limit: int = Query(20, ge=1, le=200), db: Session = Depends(get_db)
) -> dict:
    """Yayınlanmış içeriklerin metriklerini topluca topla (salt-okuma)."""
    return {"collected": analytics_service.collect_due(db, limit=limit)}
