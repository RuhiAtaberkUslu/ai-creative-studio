"""Faz 1 / P7b testleri: referans tasarımlardan marka kimliği çıkarımı."""

from __future__ import annotations

import io
import json
from pathlib import Path

from PIL import Image
from sqlalchemy.orm import Session

from app.providers.base import ProviderHealth, TextProvider, TextResult, VisionProvider
from app.schemas.brand import BrandCreate
from app.services import brand as brand_service
from app.services import brand_extract
from app.services import brand_memory as memory
from app.services.media import save_upload
from app.storage.local import LocalStorage


class _StubVision(VisionProvider):
    name = "stub-vision"

    def describe(self, image_bytes: bytes, *, prompt: str | None = None) -> str:
        return "cinematic winter landscape, bold red accents, centered text band"

    def health(self) -> ProviderHealth:
        return ProviderHealth(self.name, True, True, "ok")


class _StubText(TextProvider):
    name = "stub"

    def generate(self, prompt, **kwargs) -> TextResult:  # noqa: ANN003
        payload = {
            "tone": "Sade ve sinematik",
            "summary": "Kış manzaraları, kırmızı vurgular, ortalanmış metin.",
            "do_list": ["Net başlık", "Kırmızı vurgu"],
            "dont_list": ["Aşırı renk kalabalığı"],
            "palette": ["#D32F2F", "#0F1218", "#FFFFFF"],
        }
        return TextResult(text=json.dumps(payload), model="stub")

    def health(self) -> ProviderHealth:
        return ProviderHealth(self.name, True, True, "ok")


def _png(color: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(buf, format="PNG")
    return buf.getvalue()


def test_vivid_first_orders_accent() -> None:
    ordered = brand_extract._vivid_first(["#101010", "#D32F2F", "#FFFFFF", "#3F2D2F"])
    assert ordered[0] == "#D32F2F"


def test_analyze_references(session: Session, tmp_path: Path) -> None:
    brand = brand_service.create_brand(session, BrandCreate(name="Ref Brand"))
    storage = LocalStorage(tmp_path)
    media_ids = []
    for color in [(200, 20, 20), (15, 18, 24)]:
        record, _ = save_upload(
            session, storage, data=_png(color), filename="ref.png",
            content_type="image/png", origin="uploaded", project_id=None,
        )
        media_ids.append(record.id)

    result = brand_extract.analyze_references(
        session, brand_id=brand.id, media_ids=media_ids,
        text_provider=_StubText(), vision_provider=_StubVision(), storage=storage,
    )
    assert result["tone"] == "Sade ve sinematik"
    assert result["vision_used"] is True
    assert result["palette"]

    profile = memory.get_voice_profile(session, brand.id)
    assert profile.status == "draft"
    assert profile.summary


def test_brand_extract_job(session: Session, tmp_path: Path) -> None:
    brand = brand_service.create_brand(session, BrandCreate(name="Ref Brand 2"))
    storage = LocalStorage(tmp_path)
    record, _ = save_upload(
        session, storage, data=_png((30, 30, 30)), filename="ref.png",
        content_type="image/png", origin="uploaded", project_id=None,
    )
    job = brand_extract.create_brand_extract_job(
        session, brand_id=brand.id, media_ids=[record.id]
    )
    brand_extract.run_brand_extract_job(
        session, job.id, text_provider=_StubText(), vision_provider=_StubVision(), storage=storage
    )
    session.refresh(job)
    assert job.status == "succeeded"
    assert job.result["tone"] == "Sade ve sinematik"
