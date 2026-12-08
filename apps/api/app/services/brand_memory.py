"""Marka hafızası ve ses profili servisi.

Beğenilen/reddedilen içerik notlarını ve markanın ses özetini tutar; bunları
prompt'a KONTROLLÜ (sınırlı uzunlukta) bir bağlam bloğu olarak verir. Uç kullanıcı
bu teknik kısmı görmez.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.brand_memory import BrandMemoryItem, BrandVoiceProfile

_MEMORY_KINDS = {"like", "reject", "insight", "guideline"}


def add_memory_item(
    db: Session,
    *,
    brand_id: uuid.UUID,
    kind: str,
    text: str,
    weight: int = 1,
    source: str = "manual",
    tenant_id: uuid.UUID | None = None,
    meta: dict | None = None,
) -> BrandMemoryItem:
    kind = kind if kind in _MEMORY_KINDS else "insight"
    clean = str(text).strip()
    # Aynı marka + tür + metin zaten varsa tekrar ekleme (hafıza şişmesin).
    duplicate = db.execute(
        select(BrandMemoryItem).where(
            BrandMemoryItem.brand_id == brand_id,
            BrandMemoryItem.kind == kind,
            BrandMemoryItem.text == clean,
        )
    ).scalars().first()
    if duplicate is not None:
        return duplicate
    item = BrandMemoryItem(
        tenant_id=tenant_id,
        brand_id=brand_id,
        kind=kind,
        text=clean,
        weight=weight,
        source=source,
        meta=meta or {},
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def list_memory_items(
    db: Session, brand_id: uuid.UUID, *, kind: str | None = None, limit: int = 100
) -> list[BrandMemoryItem]:
    stmt = select(BrandMemoryItem).where(BrandMemoryItem.brand_id == brand_id)
    if kind:
        stmt = stmt.where(BrandMemoryItem.kind == kind)
    stmt = stmt.order_by(BrandMemoryItem.weight.desc(), BrandMemoryItem.created_at.desc())
    return list(db.execute(stmt.limit(limit)).scalars().all())


def get_voice_profile(db: Session, brand_id: uuid.UUID) -> BrandVoiceProfile | None:
    return db.execute(
        select(BrandVoiceProfile).where(BrandVoiceProfile.brand_id == brand_id)
    ).scalars().first()


def get_or_create_voice_profile(
    db: Session, brand_id: uuid.UUID, *, tenant_id: uuid.UUID | None = None
) -> BrandVoiceProfile:
    profile = get_voice_profile(db, brand_id)
    if profile is None:
        profile = BrandVoiceProfile(
            tenant_id=tenant_id, brand_id=brand_id, language="tr", status="draft"
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def update_voice_profile(
    db: Session,
    brand_id: uuid.UUID,
    *,
    tone: str | None = None,
    summary: str | None = None,
    do_list: list | None = None,
    dont_list: list | None = None,
    language: str | None = None,
    status: str | None = None,
) -> BrandVoiceProfile:
    profile = get_or_create_voice_profile(db, brand_id)
    if tone is not None:
        profile.tone = tone
    if summary is not None:
        profile.summary = summary
    if do_list is not None:
        profile.do_list = list(do_list)
    if dont_list is not None:
        profile.dont_list = list(dont_list)
    if language is not None:
        profile.language = language
    if status is not None:
        profile.status = status
    db.commit()
    db.refresh(profile)
    return profile


def _short(text: str, limit: int = 120) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def brand_context(
    db: Session, brand_id: uuid.UUID | None, *, max_items: int = 4, max_chars: int = 1200
) -> str:
    """Prompt'a eklenecek marka bağlamı (boşsa '')."""
    if not brand_id:
        return ""
    lines: list[str] = []
    profile = get_voice_profile(db, brand_id)
    if profile and profile.status == "approved":
        if profile.tone:
            lines.append(f"- Ton: {_short(profile.tone, 200)}")
        if profile.summary:
            lines.append(f"- Özet: {_short(profile.summary, 200)}")
        if profile.do_list:
            lines.append("- Yap: " + "; ".join(_short(x, 80) for x in profile.do_list[:5]))
        if profile.dont_list:
            lines.append("- Yapma: " + "; ".join(_short(x, 80) for x in profile.dont_list[:5]))

    likes = list_memory_items(db, brand_id, kind="like", limit=max_items)
    if likes:
        lines.append("- Beğenilen örnekler: " + "; ".join(f'"{_short(i.text)}"' for i in likes))
    rejects = list_memory_items(db, brand_id, kind="reject", limit=max_items)
    if rejects:
        lines.append("- Kaçınılacaklar: " + "; ".join(f'"{_short(i.text)}"' for i in rejects))
    insights = list_memory_items(db, brand_id, kind="insight", limit=max_items)
    if insights:
        lines.append("- İçgörüler: " + "; ".join(f'"{_short(i.text)}"' for i in insights))

    if not lines:
        return ""
    block = "MARKA SESİ (uy):\n" + "\n".join(lines)
    return block[:max_chars]


def ensure_seed_profile(db: Session, brand_id: uuid.UUID, tenant_id: uuid.UUID | None = None) -> BrandVoiceProfile:
    """Marka için boş (draft) ses profili yoksa oluşturur — uydurma içerik yazmaz."""
    return get_or_create_voice_profile(db, brand_id, tenant_id=tenant_id)
