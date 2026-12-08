"""Faz B — topluluk (yorum/DM) servisi.

Yorumlar/DM'ler **salt-okuma** çekilir; asistan cevap **taslağı** üretir. Gönderme
ayrı ve kapılıdır (`COMMUNITY_SEND_ENABLED` + test profili). Otomatik gönderim yok.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.models.approval import Approval
from app.models.community import CommunityItem
from app.models.design import Design
from app.models.project import Project
from app.models.video import Video
from app.services import analytics
from app.services.tenant import tenant_id_for_project
from app.services.upload_post import get_upload_post_publisher


def _published_post_ids(db: Session, project_id: uuid.UUID) -> list[tuple[str, str]]:
    design_ids = list(db.execute(select(Design.id).where(Design.project_id == project_id)).scalars())
    video_ids = list(db.execute(select(Video.id).where(Video.project_id == project_id)).scalars())
    subject_ids = design_ids + video_ids
    if not subject_ids:
        return []
    approvals = db.execute(
        select(Approval).where(
            Approval.subject_id.in_(subject_ids), Approval.state == "published"
        )
    ).scalars().all()
    out: list[tuple[str, str]] = []
    for approval in approvals:
        for platform, snap in analytics.approval_metrics(db, approval.id).items():
            if snap.platform_post_id:
                out.append((platform, snap.platform_post_id))
    return out


def _extract_comments(data: dict) -> list[dict]:
    raw = data.get("comments") if isinstance(data, dict) else None
    if raw is None and isinstance(data, dict):
        raw = data.get("data") or data.get("results")
    items: list[dict] = []
    for c in raw or []:
        if not isinstance(c, dict):
            continue
        cid = c.get("id") or c.get("comment_id")
        if not cid:
            continue
        items.append({
            "id": str(cid),
            "text": c.get("text") or c.get("message") or "",
            "author": c.get("username") or c.get("from") or c.get("author"),
        })
    return items


def _extract_conversations(data: dict) -> list[dict]:
    raw = data.get("conversations") if isinstance(data, dict) else None
    if raw is None and isinstance(data, dict):
        raw = data.get("data") or data.get("results")
    items: list[dict] = []
    for conv in raw or []:
        if not isinstance(conv, dict):
            continue
        cid = conv.get("id") or conv.get("conversation_id")
        if not cid:
            continue
        messages = conv.get("messages")
        flat: list[dict] = []
        if isinstance(messages, dict):
            for value in messages.values():
                if isinstance(value, list):
                    flat.extend(m for m in value if isinstance(m, dict))
                elif isinstance(value, dict):
                    flat.append(value)
        elif isinstance(messages, list):
            flat = [m for m in messages if isinstance(m, dict)]
        flat.sort(key=lambda m: m.get("created_time") or "")
        participants = (conv.get("participants") or {}).get("data") or []
        me = {p.get("username") for p in participants if isinstance(p, dict) and p.get("is_me")}
        others = [p for p in participants if isinstance(p, dict) and not p.get("is_me")]
        recipient_id = others[0].get("id") if others else None
        inbound = [m for m in flat if (m.get("from") or {}).get("username") not in me] if me else flat
        last = (inbound or flat)[-1] if (inbound or flat) else {}
        sender = last.get("from")
        author = sender.get("username") if isinstance(sender, dict) else sender
        items.append({
            "id": str(cid),
            "text": last.get("message") or last.get("text") or "",
            "author": author,
            "recipient_id": str(recipient_id) if recipient_id else None,
        })
    return items


def _upsert(
    db: Session, project_id: uuid.UUID | None, *, platform: str, kind: str,
    external_id: str, parent_id: str | None, author: str | None, text: str,
    meta: dict | None = None,
) -> bool:
    existing = db.execute(
        select(CommunityItem).where(
            CommunityItem.kind == kind, CommunityItem.external_id == external_id
        )
    ).scalars().first()
    if existing is not None:
        changed = False
        if text and not (existing.text or "").strip():
            existing.text = text[:2000]
            changed = True
        if author and not existing.author:
            existing.author = author
            changed = True
        if parent_id and not existing.parent_id:
            existing.parent_id = parent_id
            changed = True
        if meta and meta.get("recipient_id") and not (existing.meta or {}).get("recipient_id"):
            existing.meta = {**(existing.meta or {}), "recipient_id": meta["recipient_id"]}
            changed = True
        if changed:
            db.commit()
        return False
    db.add(CommunityItem(
        tenant_id=tenant_id_for_project(db, project_id) if project_id else None,
        project_id=project_id, platform=platform, kind=kind,
        external_id=external_id, parent_id=parent_id, author=author,
        text=(text or "")[:2000], status="new", meta=meta or {},
    ))
    db.commit()
    return True


def sync(db: Session, project_id: uuid.UUID, *, client=None) -> dict:
    """Yorumları ve DM'leri çeker (salt-okuma), yeni olanları kaydeder."""
    client = client or get_upload_post_publisher()
    if not client.is_configured():
        raise AppError("Upload-Post yapılandırılmadı.", status_code=503, code="upload_post_not_configured")
    new_comments = 0
    new_dms = 0
    errors: list[str] = []
    for platform, post_id in _published_post_ids(db, project_id):
        try:
            data = client.list_comments(post_id, platform=platform)
        except AppError as exc:
            errors.append(str(exc)[:120])
            continue
        for c in _extract_comments(data):
            if _upsert(db, project_id, platform=platform, kind="comment", external_id=c["id"],
                       parent_id=post_id, author=c.get("author"), text=c["text"]):
                new_comments += 1
    try:
        dms = client.list_dm_conversations()
    except AppError as exc:
        errors.append(str(exc)[:120])
        dms = None
    if dms:
        for conv in _extract_conversations(dms):
            if _upsert(db, project_id, platform="instagram", kind="dm", external_id=conv["id"],
                       parent_id=conv["id"], author=conv.get("author"), text=conv["text"],
                       meta={"recipient_id": conv.get("recipient_id")}):
                new_dms += 1
    return {"comments": new_comments, "dms": new_dms, "errors": errors[:3]}


def list_items(
    db: Session, *, project_id: uuid.UUID | None = None, status: str | None = None, limit: int = 50
) -> list[CommunityItem]:
    stmt = select(CommunityItem).order_by(CommunityItem.created_at.desc()).limit(limit)
    if project_id:
        stmt = stmt.where(CommunityItem.project_id == project_id)
    if status:
        stmt = stmt.where(CommunityItem.status == status)
    return list(db.execute(stmt).scalars().all())


def get_or_404(db: Session, item_id: uuid.UUID) -> CommunityItem:
    item = db.get(CommunityItem, item_id)
    if item is None:
        raise NotFoundError("Topluluk kaydı bulunamadı.")
    return item


def draft_reply(db: Session, item: CommunityItem, *, provider=None) -> CommunityItem:
    """Marka sesiyle kısa bir cevap taslağı üretir (göndermez)."""
    from app.providers import text_provider_for_brain
    from app.services.brand_memory import brand_context

    provider = provider or text_provider_for_brain()
    project = db.get(Project, item.project_id) if item.project_id else None
    context = brand_context(db, project.brand_id) if project else ""
    system = (
        "Sen Erova (turizm) sosyal medya yöneticisisin. Kısa, samimi ve profesyonel "
        "Türkçe bir cevap TASLAĞI yaz. Uydurma bilgi (fiyat/tarih) yazma. Yalnızca cevabı ver."
    )
    kind_label = "Yorum" if item.kind == "comment" else "DM"
    user = (
        f"{context}\n\n{kind_label} ({item.author or 'kullanıcı'}): {item.text}\n\n"
        "Bu mesaja kısa bir cevap taslağı yaz."
    )
    result = provider.generate(user, system=system, temperature=0.5)
    item.draft_reply = result.text.strip()[:1000]
    item.status = "drafted"
    db.commit()
    db.refresh(item)
    return item


def set_status(db: Session, item: CommunityItem, status: str) -> CommunityItem:
    if status in {"new", "drafted", "approved", "sent", "ignored", "needs_human", "resolved"}:
        item.status = status
        db.commit()
        db.refresh(item)
    return item


def send_reply(db: Session, item: CommunityItem, *, client=None) -> CommunityItem:
    """Onaylı taslağı gönderir. KAPI: COMMUNITY_SEND_ENABLED + test profili."""
    settings = get_settings()
    if not settings.community_send_enabled:
        raise AppError(
            "Topluluk gönderimi kapalı (COMMUNITY_SEND_ENABLED=false).",
            status_code=403, code="community_send_disabled",
        )
    if settings.publishing_test_user and settings.upload_post_user != settings.publishing_test_user:
        raise AppError(
            "Topluluk gönderimi yalnız test profiline izinli.",
            status_code=403, code="publishing_live_blocked",
        )
    if item.status != "approved" or not item.draft_reply:
        raise AppError("Önce taslağı onaylayın.", status_code=400, code="not_approved")
    client = client or get_upload_post_publisher()
    if item.kind == "comment":
        client.reply_comment(
            post_id=item.parent_id or "", comment_id=item.external_id,
            text=item.draft_reply, platform=item.platform,
        )
    else:
        recipient_id = (item.meta or {}).get("recipient_id")
        if not recipient_id:
            raise AppError(
                "DM için alıcı kimliği yok (yeniden çekin).",
                status_code=400, code="no_recipient_id",
            )
        client.send_dm(
            recipient_id=str(recipient_id), text=item.draft_reply, platform=item.platform
        )
    item.status = "sent"
    db.commit()
    db.refresh(item)
    return item


_HANDOVER_KEYWORDS = [
    "iade", "geri ödeme", "geri odeme", "şikayet", "sikayet", "rezervasyon", "ödeme",
    "odeme", "fatura", "iptal", "acil", "avukat", "dava", "hukuk", "pazarlık", "pazarlik",
    "indirim", "kaza", "sağlık", "saglik", "alerji", "kişisel veri", "kvkk", "para",
]


def classify(db: Session, item: CommunityItem, *, provider=None) -> dict:
    """Mesajı triyaj eder: otomatik mi, insana devir mi?"""
    text = (item.text or "").lower()
    for keyword in _HANDOVER_KEYWORDS:
        if keyword in text:
            return {"auto": False, "reason": f"hassas konu: {keyword}"}
    from app.providers import text_provider_for_brain
    from app.services.brief import extract_json

    provider = provider or text_provider_for_brain()
    system = "Sen bir triyaj asistanısın. Yalnızca JSON döndür."
    user = (
        f"Mesaj ({item.kind}): {item.text}\n\n"
        "Bu mesaj OTOMATİK cevaplanabilir mi?\n"
        "- Basit teşekkür/övgü/genel bilgi sorusu → auto: true\n"
        "- Rezervasyon, ödeme, iade, şikayet, hukuki/acil, özel veya kişisel talep → auto: false\n"
        'Yanıt SADECE JSON: {"auto": true|false, "reason": "kısa açıklama"}'
    )
    try:
        result = provider.generate(user, system=system, temperature=0.1, json_format=True)
        data = extract_json(result.text)
        return {"auto": bool(data.get("auto", False)), "reason": str(data.get("reason") or "")[:140]}
    except Exception:  # noqa: BLE001 - belirsizse insana devret
        return {"auto": False, "reason": "sınıflandırma belirsiz → insana devret"}


def auto_reply_new(
    db: Session, project_id: uuid.UUID, *, client=None, provider=None
) -> dict:
    """Yeni yorum/DM'lere asistanın yazdığı cevabı OTOMATİK gönderir.

    Triyaj: basit mesajlar otomatik cevaplanır; **devir gerektirenler** (şikayet,
    rezervasyon, ödeme, hukuki…) otomatik CEVAPLANMAZ, ``needs_human`` olarak
    işaretlenir (gerçek insan devri).
    """
    settings = get_settings()
    if not settings.community_auto_reply_enabled:
        return {"replied": 0, "escalated": 0, "skipped": "auto_reply_disabled"}
    client = client or get_upload_post_publisher()
    new_items = list_items(db, project_id=project_id, status="new", limit=20)
    replied = 0
    escalated = 0
    errors: list[str] = []
    for item in new_items:
        verdict = classify(db, item, provider=provider)
        if not verdict["auto"]:
            item.status = "needs_human"
            item.meta = {**(item.meta or {}), "handover_reason": verdict["reason"]}
            db.commit()
            escalated += 1
            continue
        try:
            draft_reply(db, item, provider=provider)
            set_status(db, item, "approved")
            send_reply(db, item, client=client)
            replied += 1
        except AppError as exc:
            errors.append(str(exc)[:120])
            continue
    return {"replied": replied, "escalated": escalated, "errors": errors[:3]}
