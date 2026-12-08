"""Faz 2 — İstatistik (insights) toplayıcı ve özet servisi.

Yayınlanan içeriğin platform metriklerini SALT-OKUMA olarak (Upload-Post) toplar,
``performance_snapshots`` tablosuna yazar ve gerçek veriye dayalı içgörüyü marka
hafızasına ekler. Sahte/uydurma metrik üretmez.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.analytics import PerformanceSnapshot
from app.models.approval import Approval
from app.models.brand_memory import BrandMemoryItem
from app.models.design import Design
from app.models.project import Project
from app.models.video import Video
from app.services.brand_memory import add_memory_item
from app.services.upload_post import get_upload_post_publisher

# Metrik sözlüğünde etkileşim sayılabilecek alanlar (sırayla).
_ENGAGEMENT_KEYS = ("total_interactions", "likes", "likes_insight")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def approval_request_id(approval: Approval) -> str | None:
    """Onay kaydının meta'sından Upload-Post request_id'sini çıkarır."""
    meta = approval.meta or {}
    result = meta.get("result") or {}
    rid = result.get("request_id")
    return rid or None


def _subject_brand_id(
    db: Session, subject_type: str, subject_id: uuid.UUID
) -> uuid.UUID | None:
    if subject_type == "design":
        design = db.get(Design, subject_id)
        if design is None:
            return None
        project = db.get(Project, design.project_id)
        return project.brand_id if project else None
    if subject_type == "video":
        video = db.get(Video, subject_id)
        if video is None:
            return None
        project = db.get(Project, video.project_id)
        return project.brand_id if project else None
    return None


def collect_approval(
    db: Session, approval: Approval, *, client=None
) -> list[PerformanceSnapshot]:
    """Tek bir onaylı/yayınlanmış içerik için metrikleri toplar ve saklar."""
    request_id = approval_request_id(approval)
    if not request_id:
        return []
    client = client or get_upload_post_publisher()
    data = client.get_post_analytics(request_id)
    if not isinstance(data, dict):
        return []
    post = data.get("post") or {}
    platforms = data.get("platforms") or {}
    brand_id = _subject_brand_id(db, approval.subject_type, approval.subject_id)
    created: list[PerformanceSnapshot] = []
    for platform, payload in platforms.items():
        if not isinstance(payload, dict):
            continue
        snap = PerformanceSnapshot(
            tenant_id=approval.tenant_id,
            approval_id=approval.id,
            subject_type=approval.subject_type,
            subject_id=approval.subject_id,
            brand_id=brand_id,
            provider="upload-post",
            profile_username=post.get("profile_username") or getattr(client, "user", None),
            platform=platform,
            request_id=request_id,
            platform_post_id=payload.get("platform_post_id"),
            post_url=payload.get("post_url"),
            metrics=payload.get("post_metrics") or {},
            source=payload.get("post_metrics_source"),
            collected_at=_utcnow(),
        )
        db.add(snap)
        created.append(snap)
    if created:
        db.commit()
        for snap in created:
            db.refresh(snap)
        update_brand_memory(db, approval, created)
    return created


def collect_due(db: Session, *, limit: int = 20) -> int:
    """Yayınlanmış içeriklerin metriklerini toplar. Yapılandırma yoksa 0 döner."""
    if not get_settings().analytics_enabled:
        return 0
    client = get_upload_post_publisher()
    if not client.is_configured():
        return 0
    rows = db.execute(
        select(Approval)
        .where(Approval.state == "published")
        .order_by(Approval.published_at.desc().nulls_last(), Approval.created_at.desc())
        .limit(limit)
    ).scalars().all()
    total = 0
    projects: set[uuid.UUID] = set()
    for approval in rows:
        if (approval.meta or {}).get("publisher") != "upload-post":
            continue
        if not approval_request_id(approval):
            continue
        try:
            created = collect_approval(db, approval, client=client)
        except AppError:
            continue
        if created:
            total += len(created)
            pid = _approval_project(db, approval)
            if pid:
                projects.add(pid)
    # Öğrenme: yeni metriklerden ağırlık çıkar (planı besler).
    if projects:
        from app.services import learning

        for pid in projects:
            try:
                learning.update_learning(db, pid)
            except Exception:  # noqa: BLE001 - öğrenme hatası toplamayı bozmasın
                continue
    return total


def _approval_project(db: Session, approval: Approval) -> uuid.UUID | None:
    if approval.subject_type == "design":
        design = db.get(Design, approval.subject_id)
        return design.project_id if design else None
    if approval.subject_type == "video":
        video = db.get(Video, approval.subject_id)
        return video.project_id if video else None
    return None


def approval_metrics(
    db: Session, approval_id: uuid.UUID
) -> dict[str, PerformanceSnapshot]:
    """Onay başına EN GÜNCEL snapshot (platform bazında)."""
    rows = db.execute(
        select(PerformanceSnapshot)
        .where(PerformanceSnapshot.approval_id == approval_id)
        .order_by(
            PerformanceSnapshot.collected_at.desc().nulls_last(),
            PerformanceSnapshot.created_at.desc(),
        )
    ).scalars().all()
    latest: dict[str, PerformanceSnapshot] = {}
    for row in rows:
        latest.setdefault(row.platform, row)
    return latest


def latest_by_subject(
    db: Session, subject_type: str, subject_id: uuid.UUID
) -> dict[str, PerformanceSnapshot]:
    """İçerik (design/video) bazında en güncel snapshot (platform bazında)."""
    rows = db.execute(
        select(PerformanceSnapshot)
        .where(
            PerformanceSnapshot.subject_type == subject_type,
            PerformanceSnapshot.subject_id == subject_id,
        )
        .order_by(
            PerformanceSnapshot.collected_at.desc().nulls_last(),
            PerformanceSnapshot.created_at.desc(),
        )
    ).scalars().all()
    latest: dict[str, PerformanceSnapshot] = {}
    for row in rows:
        latest.setdefault(row.platform, row)
    return latest


def client_summary(client=None) -> dict:
    """Hesap düzeyi toplam görüntüleme özeti (salt-okuma)."""
    client = client or get_upload_post_publisher()
    if not client.is_configured():
        raise AppError(
            "Upload-Post yapılandırılmadı (UPLOAD_POST_API_KEY / UPLOAD_POST_USER).",
            status_code=503,
            code="upload_post_not_configured",
        )
    return client.get_total_impressions()


def _engagement(metrics: dict | None) -> int | None:
    if not metrics:
        return None
    for key in _ENGAGEMENT_KEYS:
        value = metrics.get(key)
        if isinstance(value, (int, float)):
            return int(value)
    return None


def update_brand_memory(
    db: Session, approval: Approval, snapshots: list[PerformanceSnapshot]
) -> BrandMemoryItem | None:
    """Gerçek metrikten içgörü üretir (yalnızca etkileşim > 0 ise). Uydurma yok."""
    brand_id = next((s.brand_id for s in snapshots if s.brand_id), None)
    if not brand_id:
        return None
    best: tuple[PerformanceSnapshot, int] | None = None
    for snap in snapshots:
        engagement = _engagement(snap.metrics)
        if engagement and engagement > 0 and (best is None or engagement > best[1]):
            best = (snap, engagement)
    if best is None:
        return None
    snap, engagement = best
    # Aynı onay için zaten içgörü eklenmişse tekrar ekleme.
    exists = db.execute(
        select(BrandMemoryItem).where(
            BrandMemoryItem.brand_id == brand_id,
            BrandMemoryItem.source == "metrics",
            BrandMemoryItem.meta.op("->>")("approval_id") == str(approval.id),
        )
    ).scalars().first()
    if exists is not None:
        return exists
    url = f" ({snap.post_url})" if snap.post_url else ""
    text = f"İyi performans: {engagement} etkileşim · {snap.platform}{url}"
    return add_memory_item(
        db,
        brand_id=brand_id,
        kind="insight",
        text=text,
        weight=2,
        source="metrics",
        tenant_id=approval.tenant_id,
        meta={"approval_id": str(approval.id), "snapshot_id": str(snap.id)},
    )
