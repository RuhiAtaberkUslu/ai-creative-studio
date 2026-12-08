"""Meta'ya yayın orkestrasyonu — onaydan gerçek Instagram gönderisine.

Onaylı/zamanlanmış bir içeriği (tasarım → JPEG görsel, video → Reel MP4) Meta
Graph API ile yayınlar. Public medya adresi yoksa veya Meta yapılandırılmadıysa
dürüstçe hata verir (sahte yayın yok).
"""

from __future__ import annotations

import io
import types
import uuid
from datetime import datetime, timezone

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.approval import Approval
from app.models.design import Design
from app.models.media import MediaFile
from app.models.project import Campaign, Tour
from app.models.video import Video
from app.services import caption as caption_service
from app.services.audit import record_audit
from app.services.meta_publish import get_meta_publisher
from app.services.upload_post import get_upload_post_publisher
from app.storage import get_storage


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _resolve(db: Session, subject_type: str, subject_id: uuid.UUID) -> dict | None:
    if subject_type == "design":
        design = db.get(Design, subject_id)
        if design is not None:
            return {
                "kind": "image",
                "media_id": design.media_file_id,
                "campaign_id": design.campaign_id,
                "project_id": design.project_id,
            }
    elif subject_type == "video":
        video = db.get(Video, subject_id)
        if video is not None and video.output_file_id:
            return {
                "kind": "video",
                "media_id": video.output_file_id,
                "campaign_id": None,
                "project_id": video.project_id,
            }
    return None


def _caption(db: Session, campaign_id: uuid.UUID | None, project_id: uuid.UUID | None) -> str:
    campaign = db.get(Campaign, campaign_id) if campaign_id else None
    tour: Tour | None = None
    if campaign and campaign.tour_id:
        tour = db.get(Tour, campaign.tour_id)
    if campaign is None and project_id:
        tour = db.execute(
            select(Tour).where(Tour.project_id == project_id)
            .order_by(Tour.created_at.desc()).limit(1)
        ).scalars().first()
        campaign = types.SimpleNamespace(name=(tour.name if tour else "Erova"))
    if campaign is None:
        campaign = types.SimpleNamespace(name="Erova")
    return caption_service.build_caption(tour, campaign)


def public_media_url(base: str, info: dict) -> str:
    base = base.rstrip("/")
    if info["kind"] == "image":
        return f"{base}/api/v1/media/{info['media_id']}/ig.jpg"
    return f"{base}/api/v1/media/{info['media_id']}/content"


def _to_jpeg(data: bytes) -> bytes:
    try:
        image = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:  # noqa: BLE001
        return data
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=92)
    return buffer.getvalue()


def publish_approval(
    db: Session,
    approval: Approval,
    *,
    caption: str | None = None,
    is_ai_generated: bool = True,
    publisher=None,
    upload_post=None,
    storage=None,
) -> Approval:
    settings = get_settings()
    if not settings.publishing_enabled:
        raise AppError(
            "Yayın devre dışı (PUBLISHING_ENABLED=false). Onaysız hiçbir paylaşım/taslak yapılmaz.",
            status_code=403,
            code="publishing_disabled",
        )
    # Canlı hesap koruması: yalnızca izinli test profiline yayın yapılır.
    if settings.publishing_test_user and settings.upload_post_user != settings.publishing_test_user:
        raise AppError(
            f"Yayın yalnızca test profiline izinli ('{settings.publishing_test_user}'); "
            f"canlı hesap korumalı.",
            status_code=403,
            code="publishing_live_blocked",
        )
    storage = storage or get_storage()
    info = _resolve(db, approval.subject_type, approval.subject_id)
    if info is None:
        raise AppError(
            "Yayınlanacak medya bulunamadı (tasarım/video).",
            status_code=404,
            code="no_media",
        )
    cap = caption or _caption(db, info["campaign_id"], info["project_id"])

    up = upload_post or get_upload_post_publisher()
    meta = publisher or get_meta_publisher()

    try:
        if up.is_configured():
            media = db.get(MediaFile, info["media_id"])
            if media is None:
                raise AppError("Medya bulunamadı.", status_code=404, code="no_media")
            data = storage.read(media.storage_key)
            if info["kind"] == "image":
                result = up.publish_image(_to_jpeg(data), cap)
            else:
                result = up.publish_video(data, cap)
            approval.meta = {
                **(approval.meta or {}), "publisher": "upload-post", "result": result.raw,
            }
        elif meta.is_configured():
            base = (settings.public_media_base_url or "").strip()
            if not base:
                raise AppError(
                    "Public medya adresi yok (PUBLIC_MEDIA_BASE_URL).",
                    status_code=503,
                    code="public_url_missing",
                )
            meta_result = meta.publish_media(
                media_url=public_media_url(base, info),
                caption=cap,
                kind=info["kind"],
                media_type="REELS" if info["kind"] == "video" else None,
                is_ai_generated=is_ai_generated,
            )
            approval.meta = {
                **(approval.meta or {}), "publisher": "meta",
                "ig_media_id": meta_result.media_id, "container_id": meta_result.container_id,
                "caption": cap,
            }
        else:
            raise AppError(
                "Yayın sağlayıcısı yapılandırılmadı (Upload-Post ya da Meta).",
                status_code=503,
                code="publisher_not_configured",
            )
    except AppError as exc:
        approval.state = "failed"
        approval.error = exc.message
        db.commit()
        db.refresh(approval)
        return approval

    approval.state = "published"
    approval.published_at = _utcnow()
    approval.error = None
    record_audit(
        db, action="approval.published", entity_type=approval.subject_type,
        entity_id=approval.subject_id, detail={"publisher": approval.meta.get("publisher")},
    )
    db.commit()
    db.refresh(approval)
    return approval


def publish_due(db: Session, *, limit: int = 20) -> int:
    """Zamanı gelmiş (scheduled_at <= now) onaylı içerikleri yayınlar."""
    if not get_settings().publishing_enabled:
        return 0
    now = _utcnow()
    rows = db.execute(
        select(Approval).where(
            Approval.state == "scheduled",
            Approval.scheduled_at.is_not(None),
            Approval.scheduled_at <= now,
        ).limit(limit)
    ).scalars().all()
    published = 0
    for approval in rows:
        result = publish_approval(db, approval)
        if result.state == "published":
            published += 1
    return published
