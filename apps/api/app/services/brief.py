"""Kampanya brief'i üretimi.

Kritik kural: AI yalnızca verilen tur bilgilerini kullanır; tarih, fiyat,
destinasyon gibi gerçekleri tahmin etmez/değiştirmez. Çıktı katı bir JSON
şemasına doğrulanır.
"""

from __future__ import annotations

import json
import re
import uuid

from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.models.job import AIJob
from app.models.project import Campaign, Project, Tour
from app.providers import TextProvider, text_provider_from_settings
from app.schemas.brief import CampaignBrief
from app.services.audit import record_audit
from app.services.brand_memory import brand_context as build_brand_context
from app.services.facts import serialize_facts
from app.services.jobs import mark_failed, mark_running, mark_succeeded
from app.services.tenant import default_tenant_id, provider_settings_for_project
from app.services.version import record_version


def _facts_block(tour: Tour | None, campaign: Campaign) -> str:
    return serialize_facts(tour, campaign)


def build_prompt(
    tour: Tour | None, campaign: Campaign, brand_context: str = ""
) -> tuple[str, str]:
    facts = _facts_block(tour, campaign)
    schema = json.dumps(CampaignBrief.model_json_schema(), ensure_ascii=False)
    brand_block = f"{brand_context}\n\n" if brand_context else ""

    system = (
        "Sen bir turizm reklamcılığı kreatif direktörüsün. "
        "YALNIZCA verilen tur bilgilerini kullan. Tarih, fiyat, destinasyon, "
        "dahil/hariç gibi gerçekleri ASLA değiştirme, tahmin etme veya uydurma. "
        "Verilmeyen bir bilgi için uydurmak yerine genel ve doğrulanabilir dil kullan. "
        "Hitap: hedef kitleye göre 'sen' veya 'siz' seç (genç/eğlence/öğrenci → 'sen'; "
        "premium, aile, 50+ → 'siz'). "
        "Tüm metinler Türkçe olmalıdır. Yanıtı SADECE geçerli JSON olarak ver; "
        "JSON dışında hiçbir açıklama, giriş veya kapanış yazma."
    )

    user = (
        "Aşağıdaki tur bilgilerinden yapılandırılmış bir kampanya brief'i oluştur.\n\n"
        f"TUR BİLGİLERİ:\n{facts}\n\n"
        f"{brand_block}"
        f"İstenen JSON şeması:\n{schema}\n\n"
        "Kurallar:\n"
        "- concepts: birbirinden farklı 3 kreatif konsept.\n"
        "- slogans: en az 5 kısa slogan.\n"
        "- ad_copy: kısa/orta/uzun reklam metinleri.\n"
        "- hashtags: YALNIZCA Reels/reklam içerikleri için 8-12 etiket; normal "
        "post/afiş için boş liste bırak.\n"
        "- Tüm içerik Türkçe.\n"
        "- Yalnızca JSON döndür."
    )
    return system, user


def extract_json(text: str) -> dict:
    if not text or not text.strip():
        raise AppError("AI boş yanıt döndürdü.", status_code=502, code="ai_empty_response")

    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise AppError(
            "AI yanıtında JSON bulunamadı.",
            status_code=502,
            code="ai_invalid_json",
            details={"preview": cleaned[:300]},
        )

    candidate = cleaned[start : end + 1]
    try:
        return json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise AppError(
            "AI yanıtı geçerli JSON değil.",
            status_code=502,
            code="ai_invalid_json",
            details={"error": str(exc), "preview": candidate[:300]},
        ) from exc


def generate_brief(
    provider: TextProvider, *, campaign: Campaign, tour: Tour | None, brand_context: str = ""
) -> CampaignBrief:
    system, user = build_prompt(tour, campaign, brand_context=brand_context)
    result = provider.generate(
        user, system=system, temperature=0.6, json_format=True,
        think=get_settings().brief_think,
    )
    data = extract_json(result.text)
    try:
        return CampaignBrief.model_validate(data)
    except PydanticValidationError as exc:
        raise AppError(
            "AI çıktısı beklenen şemaya uymadı.",
            status_code=502,
            code="ai_schema_error",
            details={"errors": [e.get("msg") for e in exc.errors()][:6]},
        ) from exc


# --- İş yönetimi ---


def create_brief_job(db: Session, campaign: Campaign) -> AIJob:
    settings = get_settings()
    job = AIJob(
        tenant_id=default_tenant_id(db),
        provider=settings.text_provider,
        job_type="brief",
        status="queued",
        progress=0,
        stage="Kuyruğa alındı",
        params={
            "campaign_id": str(campaign.id),
            "tour_id": str(campaign.tour_id) if campaign.tour_id else None,
        },
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _mark_running(db: Session, job: AIJob, stage: str, progress: int) -> None:
    mark_running(db, job, stage, progress)


def run_brief_job(
    db: Session, job_id: uuid.UUID, *, provider: TextProvider | None = None
) -> AIJob:
    """Brief görevini yürütür (Celery worker tarafından çağrılır)."""

    job = db.get(AIJob, job_id)
    if job is None:
        raise NotFoundError("İş bulunamadı.")

    campaign_id = job.params.get("campaign_id")
    campaign = db.get(Campaign, uuid.UUID(campaign_id)) if campaign_id else None
    if campaign is None:
        mark_failed(job, "Kampanya bulunamadı.")
        db.commit()
        return job

    tour = db.get(Tour, campaign.tour_id) if campaign.tour_id else None
    project = db.get(Project, campaign.project_id) if campaign.project_id else None
    context = build_brand_context(db, project.brand_id if project else None)

    try:
        _mark_running(db, job, "Brief oluşturuluyor", 40)
        db.commit()

        active_provider = provider or text_provider_from_settings(
            provider_settings_for_project(db, campaign.project_id)
        )
        brief = generate_brief(
            active_provider, campaign=campaign, tour=tour, brand_context=context
        )

        campaign.brief = brief.model_dump(mode="json")
        campaign.status = "review"
        job.result = {"brief": campaign.brief}
        mark_succeeded(job)
        record_audit(
            db,
            action="campaign.brief.generate",
            entity_type="campaign",
            entity_id=campaign.id,
            detail={"job_id": str(job.id)},
        )
        record_version(
            db,
            entity_type="campaign",
            entity_id=campaign.id,
            snapshot=campaign.brief,
            change_note="Brief üretildi",
        )
    except AppError as exc:
        mark_failed(job, exc.message)
    except Exception as exc:  # noqa: BLE001 - iş durumuna yaz
        mark_failed(job, str(exc)[:500])

    db.commit()
    db.refresh(job)
    return job
