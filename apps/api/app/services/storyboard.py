"""Storyboard (sahne planı) üretimi — Motion Studio.

Tur/kampanya verisinden + brief'ten sahne sahne bir video planı üretir. Tur
gerçekleri korunur; çıktı katı bir JSON şemasına doğrulanır.
"""

from __future__ import annotations

import json
import uuid

from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.models.job import AIJob
from app.models.project import Campaign, Project, Tour
from app.models.video import Video
from app.providers import TextProvider, get_text_provider
from app.schemas.brief import CampaignBrief
from app.schemas.storyboard import Storyboard
from app.services.audit import record_audit
from app.services.brief import extract_json
from app.services.jobs import mark_failed, mark_running, mark_succeeded

# Her sahne görseli için tutarlı fotoğrafik stil (kod tarafında da zorlanır).
STYLE_SUFFIX = (
    ", photorealistic travel photograph, cinematic natural light, 35mm, "
    "high detail, sharp focus, no text, no watermark, no ui, no screenshot"
)


def _facts(tour: Tour | None, campaign: Campaign | None, brief: CampaignBrief | None) -> str:
    lines: list[str] = []
    if tour:
        lines.append(f"- Tur: {tour.name}")
        if tour.destination:
            lines.append(f"- Destinasyon: {tour.destination}")
        if tour.duration_days:
            lines.append(f"- Süre: {tour.duration_days} gün")
        if tour.inclusions:
            lines.append(f"- Dahil: {', '.join(map(str, tour.inclusions))}")
    if campaign:
        lines.append(f"- Kampanya: {campaign.name}")
        if campaign.objective:
            lines.append(f"- Amaç: {campaign.objective}")
    if brief:
        lines.append(f"- Ana mesaj: {brief.key_message}")
        if brief.slogans:
            lines.append(f"- Sloganlar: {'; '.join(brief.slogans[:3])}")
    return "\n".join(lines) if lines else "- (ek bilgi yok)"


def build_prompt(
    tour: Tour | None, campaign: Campaign | None, brief: CampaignBrief | None
) -> tuple[str, str]:
    example = json.dumps(
        {
            "title": "Kısa video adı",
            "summary": "1-2 cümle özet",
            "aspect_ratio": "9:16",
            "scenes": [
                {
                    "index": 1,
                    "type": "hook",
                    "title": "Sahne adı",
                    "description": "Sahnede ne görünüyor",
                    "camera_movement": "push-in",
                    "duration_seconds": 4,
                    "on_screen_text": "Ekran metni (Türkçe)",
                    "image_prompt": "scene visual in English, no text",
                }
            ],
        },
        ensure_ascii=False,
        indent=2,
    )
    system = (
        "Sen bir turizm reklam filmi kreatif yönetmenisin. YALNIZCA verilen tur "
        "bilgilerini kullan; gerçekleri uydurma/değiştirme. Tüm ekran metinleri Türkçe "
        "olmalı. Yanıtı SADECE istenen JSON nesnesi olarak ver."
    )
    user = (
        "Aşağıdaki turdan 15-30 saniyelik kısa bir tanıtım videosu storyboard'u üret.\n\n"
        f"TUR BİLGİLERİ:\n{_facts(tour, campaign, brief)}\n\n"
        "ÇIKTI ŞEKLİ (TAM olarak bu yapıda, tek bir JSON nesnesi):\n"
        f"{example}\n\n"
        "Kurallar:\n"
        "- scenes: 5-8 sahne; index 1..N artan.\n"
        "- type: hook (ilk sahne), info, map (rota/harita sahnesi), cta (kapanış).\n"
        "- En az bir sahnenin type'ı \"map\" olsun (destinasyon rotası); bu sahnede "
        "on_screen_text kısa rota metni olsun.\n"
        "- camera_movement: push-in, pan-left, drone-orbit, dolly, tilt gibi.\n"
        "- duration_seconds: 3-6 (tamsayı).\n"
        "- on_screen_text: kısa, Türkçe (en fazla ~6 kelime).\n"
        "- image_prompt: İngilizce, virgüllü, 12-25 kelime. MUTLAKA gerçek destinasyonun "
        "FOTOĞRAFİK bir sahnesi olsun (manzara, mimari, yerel yaşam, yemek, aktivite, tren). "
        "Işık ve atmosfer belirt (golden hour, snowfall, moody). KESİNLİKLE yasak: telefon/"
        "ekran/mockup, arayüz (UI), düğme, uygulama, afiş/poster, infografik, harita grafiği, "
        "çizim/illüstrasyon, yazı/metin/logo içeren görseller. map sahnesi için de fotoğrafik "
        "bir rota-manzarası yaz; on_screen_text rota metnidir.\n"
        "- cta sahnesi de fotoğrafik ve davetkâr bir manzara olsun (rezervasyon ekranı DEĞİL).\n"
        "- image_prompt (map hariç) şu stil sonekiyle bitsin: \"" + STYLE_SUFFIX.strip(", ") + "\".\n"
        "- aspect_ratio: 9:16.\n"
        "- SADECE bu JSON nesnesini döndür; 'properties', '$defs', 'type', 'required' "
        "gibi ŞEMA anahtarlarını YAZMA."
    )
    return system, user


def generate_storyboard(
    provider: TextProvider,
    *,
    tour: Tour | None,
    campaign: Campaign | None,
    brief: CampaignBrief | None,
) -> Storyboard:
    system, user = build_prompt(tour, campaign, brief)
    result = provider.generate(user, system=system, temperature=0.7)
    data = extract_json(result.text)
    try:
        story = Storyboard.model_validate(data)
    except PydanticValidationError as exc:
        raise AppError(
            "AI storyboard çıktısı şemaya uymadı.",
            status_code=502,
            code="storyboard_schema_error",
            details={"errors": [e.get("msg") for e in exc.errors()][:6]},
        ) from exc
    # Model stil sonekini unutsa bile her fotoğrafik sahneye zorla ekle (tutarlılık).
    for scene in story.scenes:
        if scene.type == "map":
            continue
        prompt = (scene.image_prompt or "").rstrip(" .,")
        if "photorealistic" not in prompt.lower():
            scene.image_prompt = prompt + STYLE_SUFFIX
    return story


def create_storyboard_job(
    db: Session, *, project: Project, campaign: Campaign | None, tour: Tour | None
) -> AIJob:
    settings = get_settings()
    job = AIJob(
        provider=settings.text_provider,
        job_type="video_gen",
        status="queued",
        progress=0,
        stage="Kuyruğa alındı",
        project_id=project.id,
        params={
            "project_id": str(project.id),
            "campaign_id": str(campaign.id) if campaign else None,
            "tour_id": str(tour.id) if tour else None,
        },
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def run_storyboard_job(
    db: Session, job_id: uuid.UUID, *, provider: TextProvider | None = None
) -> AIJob:
    job = db.get(AIJob, job_id)
    if job is None:
        raise NotFoundError("İş bulunamadı.")

    params = job.params or {}
    project = db.get(Project, uuid.UUID(params["project_id"])) if params.get("project_id") else None
    if project is None:
        mark_failed(job, "Proje bulunamadı.")
        db.commit()
        return job

    campaign = db.get(Campaign, uuid.UUID(params["campaign_id"])) if params.get("campaign_id") else None
    tour = db.get(Tour, uuid.UUID(params["tour_id"])) if params.get("tour_id") else None
    brief = None
    if campaign and campaign.brief:
        try:
            brief = CampaignBrief.model_validate(campaign.brief)
        except PydanticValidationError:
            brief = None

    try:
        mark_running(db, job, "Storyboard oluşturuluyor", 40)
        db.commit()
        story = generate_storyboard(
            provider or get_text_provider(), tour=tour, campaign=campaign, brief=brief
        )
        total_ms = sum(scene.duration_seconds for scene in story.scenes) * 1000
        video = Video(
            project_id=project.id,
            title=story.title or (tour.name if tour else "Video"),
            aspect_ratio=story.aspect_ratio or "9:16",
            fps=30,
            duration_ms=total_ms,
            timeline={"storyboard": story.model_dump(mode="json")},
            status="draft",
        )
        db.add(video)
        db.flush()
        job.result = {"video_id": str(video.id), "scenes": len(story.scenes)}
        mark_succeeded(job)
        record_audit(
            db, action="video.storyboard", entity_type="video", entity_id=video.id,
            detail={"scenes": len(story.scenes)},
        )
    except AppError as exc:
        mark_failed(job, exc.message)
    except Exception as exc:  # noqa: BLE001
        mark_failed(job, str(exc)[:500])

    db.commit()
    db.refresh(job)
    return job
