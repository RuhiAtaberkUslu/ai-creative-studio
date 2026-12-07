"""Marka seed'i (yedek marka hafızası).

`apps/api/seed/erova_brand_memory.json` dosyasındaki (denetimden türeyen, uydurma
olmayan) marka sesi + hafıza notlarını markaya uygular. Idempotenttir.
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.brand import Brand
from app.services import brand_memory as memory

SEED_PATH = Path(__file__).resolve().parent.parent.parent / "seed" / "erova_brand_memory.json"


def load_seed() -> dict:
    if not SEED_PATH.exists():
        return {}
    return json.loads(SEED_PATH.read_text(encoding="utf-8"))


def ensure_brand_seed(db: Session, brand: Brand) -> dict:
    data = load_seed()
    if not data:
        return {"voice_applied": False, "memory_added": 0}

    profile = memory.get_or_create_voice_profile(db, brand.id, tenant_id=brand.tenant_id)
    voice = data.get("voice") or {}
    applied = not (profile.tone or profile.summary)
    if applied and voice:
        memory.update_voice_profile(
            db,
            brand.id,
            tone=voice.get("tone"),
            summary=voice.get("summary"),
            do_list=voice.get("do_list"),
            dont_list=voice.get("dont_list"),
            language=voice.get("language"),
            status=voice.get("status"),
        )

    existing = {i.text for i in memory.list_memory_items(db, brand.id, limit=500)}
    added = 0
    for item in data.get("memory", []):
        text = (item.get("text") or "").strip()
        if text and text not in existing:
            memory.add_memory_item(
                db,
                brand_id=brand.id,
                kind=item.get("kind", "insight"),
                text=text,
                source="seed",
                tenant_id=brand.tenant_id,
            )
            existing.add(text)
            added += 1
    return {"voice_applied": applied, "memory_added": added}


def ensure_erova_seed(db: Session) -> dict | None:
    data = load_seed()
    slug = data.get("brand_slug")
    if not slug:
        return None
    brand = db.execute(select(Brand).where(Brand.slug == slug)).scalars().first()
    if brand is None:
        return None
    return ensure_brand_seed(db, brand)
