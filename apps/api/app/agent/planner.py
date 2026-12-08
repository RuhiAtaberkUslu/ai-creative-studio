"""Agent planlayıcı (HİBRİT): LLM yapılandırılmış plan üretir, kod doğrular ve
bir kez kendini onarır. Ardından orkestratör planı belirleyici çalıştırır.
"""

from __future__ import annotations

import datetime as _dt
import json
import uuid

from app.core.errors import AppError
from app.providers.base import TextProvider
from app.schemas.agent import ALLOWED_FORMATS, ALLOWED_KINDS, AgentPlan
from app.services.brief import extract_json


def build_prompt(
    *,
    goal: str,
    brand_context: str,
    tours: list[dict],
    max_items: int,
    horizon_days: int,
    today: str,
    signals_text: str = "",
) -> tuple[str, str]:
    example = json.dumps(
        {
            "diagnosis": "Kısa durum teşhisi (neden bu plan)",
            "summary": "Bu hafta için içerik planı",
            "tasks": [
                {
                    "kind": "poster",
                    "tour_id": str(tours[0]["id"]) if tours else None,
                    "format": "4:5",
                    "scheduled_for": today,
                    "note": "Kısa yaratıcı yön (Türkçe)",
                    "rationale": "Bu görevi neden seçtim (kısa, Türkçe)",
                }
            ],
        },
        ensure_ascii=False,
        indent=2,
    )
    tour_lines = "\n".join(
        f"- {t['id']} | {t.get('name','')} | {t.get('destination') or ''} | "
        f"{t.get('duration_days') or ''} gün"
        for t in tours
    ) or "- (tur yok)"

    system = (
        "Sen bir turizm içerik planlama ajanısın. YALNIZCA verilen tur listesini "
        "kullan; tur uydurma, fiyat/tarih uydurma. Yanıtı SADECE geçerli JSON olarak ver."
    )
    brand_block = f"{brand_context}\n\n" if brand_context else ""
    signals_block = f"SİNYALLER (gerçek durum):\n{signals_text}\n\n" if signals_text else ""
    user = (
        f"HEDEF: {goal or 'Bu hafta için içerikler'}\n"
        f"BUGÜN: {today} (önümüzdeki {horizon_days} gün)\n\n"
        f"MEVCUT TURLAR (id | ad | destinasyon | süre):\n{tour_lines}\n\n"
        f"{brand_block}"
        f"{signals_block}"
        "GÖREV: Yukarıdaki tur(lar) için bu haftanın içerik planını çıkar.\n\n"
        "Kurallar:\n"
        f"- tasks: 1..{max_items} görev.\n"
        f"- kind şunlardan biri: {', '.join(sorted(ALLOWED_KINDS))}.\n"
        f"- format şunlardan biri: {', '.join(sorted(ALLOWED_FORMATS))}.\n"
        "- tour_id MUTLAKA yukarıdaki listeden olmalı (yoksa null).\n"
        f"- scheduled_for: bugünden itibaren {horizon_days} gün içinde ISO tarih (YYYY-AA-GG).\n"
        "- note: kısa, Türkçe yaratıcı yön.\n"
        "- rationale: bu görevi NEDEN seçtiğin (sinyallere dayan, kısa, Türkçe).\n"
        "- diagnosis: mevcut duruma dair kısa teşhis (neden bu plan).\n"
        "- Uydurma fiyat/tarih/destinasyon yok.\n\n"
        "ÇIKTI ŞEKLİ (TAM bu yapı, tek JSON nesnesi):\n"
        f"{example}\n\n"
        "SADECE JSON döndür; 'properties', '$defs' gibi şema anahtarları yazma."
    )
    return system, user


def validate_plan(
    plan: AgentPlan,
    *,
    valid_tour_ids: set[uuid.UUID],
    max_items: int,
    today: _dt.date,
    horizon_days: int,
) -> list[str]:
    errors: list[str] = []
    if not plan.tasks:
        errors.append("Plan boş; en az bir görev olmalı.")
    if len(plan.tasks) > max_items:
        errors.append(f"Çok fazla görev ({len(plan.tasks)} > {max_items}).")
    horizon_end = today + _dt.timedelta(days=horizon_days)
    for i, task in enumerate(plan.tasks, start=1):
        if task.kind not in ALLOWED_KINDS:
            errors.append(f"{i}. görev geçersiz kind: {task.kind}")
        if task.format and task.format not in ALLOWED_FORMATS:
            errors.append(f"{i}. görev geçersiz format: {task.format}")
        if task.tour_id is not None and task.tour_id not in valid_tour_ids:
            errors.append(f"{i}. görev bilinmeyen tur id'si: {task.tour_id}")
        if task.scheduled_for:
            try:
                day = _dt.date.fromisoformat(str(task.scheduled_for))
                if not (today <= day <= horizon_end):
                    errors.append(f"{i}. görev tarihi ufuk dışında: {task.scheduled_for}")
            except ValueError:
                errors.append(f"{i}. görev tarihi geçersiz: {task.scheduled_for}")
    return errors


def plan(
    provider: TextProvider,
    *,
    goal: str,
    brand_context: str,
    tours: list[dict],
    max_items: int = 6,
    horizon_days: int = 7,
    signals_text: str = "",
) -> AgentPlan:
    today = _dt.date.today()
    valid_ids = {uuid.UUID(str(t["id"])) for t in tours}
    system, user = build_prompt(
        goal=goal, brand_context=brand_context, tours=tours,
        max_items=max_items, horizon_days=horizon_days, today=today.isoformat(),
        signals_text=signals_text,
    )
    result = provider.generate(user, system=system, temperature=0.5, json_format=True)
    plan_obj = AgentPlan.model_validate(extract_json(result.text))
    errors = validate_plan(
        plan_obj, valid_tour_ids=valid_ids, max_items=max_items,
        today=today, horizon_days=horizon_days,
    )
    if errors:
        repair_user = (
            user
            + "\n\nÖNCEKİ PLAN GEÇERSİZDİ. Hatalar:\n- "
            + "\n- ".join(errors)
            + "\n\nBu hataları düzelterek planı YENİDEN ve yalnızca JSON olarak ver."
        )
        result = provider.generate(repair_user, system=system, temperature=0.3, json_format=True)
        plan_obj = AgentPlan.model_validate(extract_json(result.text))
        errors = validate_plan(
            plan_obj, valid_tour_ids=valid_ids, max_items=max_items,
            today=today, horizon_days=horizon_days,
        )
    if errors:
        raise AppError(
            "Agent planı doğrulanamadı: " + "; ".join(errors[:4]),
            status_code=502,
            code="agent_invalid_plan",
        )
    return plan_obj


def build_review_prompt(
    *,
    plan_json: str,
    signals_text: str,
    max_items: int,
    horizon_days: int,
    today: str,
) -> tuple[str, str]:
    system = (
        "Sen bir turizm içerik planı DENETÇİSİsin. Verilen planı gerçek sinyallere göre denetle. "
        "Yanıtı SADECE geçerli JSON olarak ver."
    )
    user = (
        f"BUGÜN: {today} (önümüzdeki {horizon_days} gün)\n\n"
        f"SİNYALLER (gerçek durum):\n{signals_text or '(yok)'}\n\n"
        f"MEVCUT PLAN (JSON):\n{plan_json}\n\n"
        "GÖREV: Bu planı denetle. Şunları ara: gerçek dışı tur/fiyat/tarih, ufuk dışı tarih, "
        f"çakışan/tutarsız görev, gereksiz tekrar, boş kalan önemli gün. Görev sayısı 1..{max_items} olmalı.\n"
        "- Plan iyiyse AYNI planı HİÇ değiştirmeden döndür.\n"
        "- Sorun varsa düzeltilmiş planı ver.\n"
        "- diagnosis ve her göreve rationale ekle. Uydurma bilgi yok.\n\n"
        "ÇIKTI ŞEKLİ (TAM bu yapı, tek JSON nesnesi):\n"
        '{"diagnosis": "...", "summary": "...", "tasks": [{"kind": "...", "tour_id": null, '
        '"format": "4:5", "scheduled_for": "YYYY-AA-GG", "note": "...", "rationale": "..."}]}\n\n'
        "SADECE JSON döndür."
    )
    return system, user


def reflect(
    provider: TextProvider,
    *,
    plan_obj: AgentPlan,
    signals_text: str,
    valid_tour_ids: set[uuid.UUID],
    max_items: int,
    today: _dt.date,
    horizon_days: int,
) -> AgentPlan:
    """Planı bir kez denetler; geçerli iyileştirme dönerse onu, yoksa orijinali döndürür."""
    system, user = build_review_prompt(
        plan_json=json.dumps(plan_obj.model_dump(mode="json"), ensure_ascii=False),
        signals_text=signals_text,
        max_items=max_items,
        horizon_days=horizon_days,
        today=today.isoformat(),
    )
    try:
        result = provider.generate(user, system=system, temperature=0.2, json_format=True)
        candidate = AgentPlan.model_validate(extract_json(result.text))
    except Exception:  # noqa: BLE001 - denetim başarısızsa orijinali koru
        return plan_obj
    errors = validate_plan(
        candidate, valid_tour_ids=valid_tour_ids, max_items=max_items,
        today=today, horizon_days=horizon_days,
    )
    if errors or not candidate.tasks:
        return plan_obj
    return candidate
