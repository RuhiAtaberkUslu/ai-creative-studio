"""Quality Control — üretilen tasarımların kalite kontrolü.

Logo, hero kaynağı, Türkçe karakterler, fiyat/tarih doğruluğu, ölçü, palet ve
metin taşması kontrol edilir; sonuç kullanıcıya revizyon önerileriyle sunulur.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.models.design import Design
from app.models.project import Campaign, Project, Tour
from app.models.template import Template
from app.schemas.qc import QcCheck, QcReport
from app.services import brand as brand_service

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_ALLOWED_DIMENSIONS = {(1080, 1350), (1080, 1080), (1080, 1920), (1920, 1080)}


def _check(
    checks: list[QcCheck],
    cid: str,
    label: str,
    ok: bool,
    *,
    warn: bool = False,
    detail: str = "",
    suggestion: str | None = None,
) -> None:
    status = "pass" if ok else ("warn" if warn else "fail")
    checks.append(
        QcCheck(id=cid, label=label, status=status, detail=detail, suggestion=suggestion)
    )


def evaluate_design(db: Session, design: Design) -> QcReport:
    layers = design.layers or {}
    data = layers.get("data", {}) or {}
    layer_names = layers.get("layer_names", []) or []
    checks: list[QcCheck] = []

    template = db.get(Template, design.template_id) if design.template_id else None
    layout = (template.layout if template else {}) or {}
    palette = layers.get("palette") or layout.get("palette", {})
    project = db.get(Project, design.project_id) if design.project_id else None

    tour: Tour | None = None
    if design.campaign_id:
        campaign = db.get(Campaign, design.campaign_id)
        if campaign and campaign.tour_id:
            tour = db.get(Tour, campaign.tour_id)

    # 1) Hero kaynağı
    hero_source = layers.get("hero_source")
    if hero_source == "image":
        _check(checks, "hero", "Hero fotoğraf", True, detail="Gerçek/AI fotoğraf kullanıldı.")
    else:
        _check(
            checks,
            "hero",
            "Hero fotoğraf",
            False,
            warn=True,
            detail="Geçici gradyan kullanıldı (AI/gerçek fotoğraf yok).",
            suggestion="Proje detayından AI görseli üretip hero olarak seçin.",
        )

    # 2) Logo
    has_logo = bool(
        project and project.brand_id and brand_service.primary_logo_media_id(db, project.brand_id)
    )
    logo_layer = any("Logo" in str(name) for name in layer_names)
    if has_logo and logo_layer:
        _check(checks, "logo", "Logo", True, detail="Marka logosu basıldı.")
    elif has_logo and not logo_layer:
        _check(
            checks,
            "logo",
            "Logo",
            False,
            warn=True,
            detail="Marka logosu var ama tasarıma basılmadı.",
            suggestion="Şablonu logolu düzende üretin.",
        )
    else:
        _check(
            checks,
            "logo",
            "Logo",
            False,
            warn=True,
            detail="Marka için birincil logo tanımlı değil.",
            suggestion="Brand Intelligence'ta marka logosu yükleyin.",
        )

    # 3) Başlık
    title = str(data.get("title", "") or "")
    _check(checks, "title", "Başlık", bool(title.strip()), detail=title or "Başlık boş.")

    # 4) Fiyat
    price_label = str(data.get("price_label", "") or "")
    if price_label:
        if tour and tour.price is not None:
            digits = re.sub(r"[^0-9]", "", price_label)
            expected = re.sub(r"[^0-9]", "", f"{float(tour.price):,.0f}")
            _check(
                checks,
                "price",
                "Fiyat doğruluğu",
                digits == expected,
                detail=f"Tasarım: {price_label} · Tur: {tour.price} {tour.currency or ''}",
                suggestion="Fiyatı tur verisiyle eşleştirin.",
            )
        else:
            _check(checks, "price", "Fiyat", True, detail=price_label)
    else:
        _check(
            checks,
            "price",
            "Fiyat",
            False,
            warn=True,
            detail="Fiyat bulunamadı.",
            suggestion="Tur için fiyat girip yeniden üretin.",
        )

    # 5) Çıkış tarihleri
    dates = data.get("dates") or []
    if tour and (tour.booking_info or {}).get("departure_dates"):
        expected_dates = tour.booking_info["departure_dates"]
        _check(
            checks,
            "dates",
            "Çıkış tarihleri",
            len(dates) == len(expected_dates),
            warn=len(dates) != len(expected_dates),
            detail=f"Tasarımda {len(dates)} tarih · Tur'da {len(expected_dates)} tarih.",
            suggestion="Tur tarihlerini kontrol edin.",
        )
    else:
        _check(
            checks,
            "dates",
            "Çıkış tarihleri",
            bool(dates),
            warn=not dates,
            detail=f"{len(dates)} tarih basıldı." if dates else "Tarih yok.",
        )

    # 6) Destinasyon (alt başlık)
    subtitle = str(data.get("subtitle", "") or "")
    if tour and tour.destination and subtitle:
        _check(
            checks,
            "destination",
            "Destinasyon",
            tour.destination.split("/")[0].strip().lower() in subtitle.lower()
            or subtitle.strip().lower() == tour.destination.strip().lower(),
            warn=True,
            detail=f"Alt başlık: {subtitle} · Tur: {tour.destination}",
            suggestion="Destinasyonu tur verisiyle uyumlu tutun.",
        )
    else:
        _check(checks, "destination", "Destinasyon", bool(subtitle), warn=not subtitle,
               detail=subtitle or "Destinasyon yok.")

    # 7) İletişim
    phone = str(data.get("phone", "") or "")
    _check(checks, "contact", "İletişim bilgisi", bool(phone.strip()),
           warn=not phone.strip(), detail=phone or "Telefon yok.",
           suggestion="Rezervasyon telefonu girin.")

    # 8) Ölçü
    dims = (int(design.format.get("width", 0)), int(design.format.get("height", 0)))
    _check(
        checks,
        "dimensions",
        "Ölçü",
        dims in _ALLOWED_DIMENSIONS,
        warn=dims not in _ALLOWED_DIMENSIONS,
        detail=f"{dims[0]}×{dims[1]}",
        suggestion="Hedef formatlardan birini seçin.",
    )

    # 9) Palet
    bad_colors = [v for v in palette.values() if not _HEX.match(str(v))]
    _check(
        checks,
        "palette",
        "Renk paleti",
        not bad_colors,
        warn=bool(bad_colors),
        detail="Palet geçerli." if not bad_colors else f"Geçersiz: {bad_colors}",
    )

    # 10) Türkçe karakterler
    joined = " ".join(str(v) for v in data.values() if isinstance(v, str))
    mojibake = any(ch in joined for ch in ("Ã", "\ufffd", "þ", "ð"))
    _check(
        checks,
        "turkish",
        "Türkçe karakterler",
        not mojibake,
        detail="Sağlıklı." if not mojibake else "Bozuk karakter tespit edildi.",
        suggestion="Şablon fontlarını (Türkçe destekli) kontrol edin.",
    )

    # 11) Metin taşması (yaklaşık)
    width = int(design.format.get("width", 1080))
    scale = min(width / 1080, int(design.format.get("height", 1350)) / 1350)
    overflow = False
    for element in layout.get("elements", []):
        if element.get("type") in {"text", "band"} and element.get("key") == "title" and title:
            size = int(element.get("size", 100) * scale)
            if len(title) * size * 0.56 > width * 0.95:
                overflow = True
    _check(
        checks,
        "overflow",
        "Metin taşması",
        not overflow,
        warn=overflow,
        detail="Başlık sığıyor." if not overflow
        else "Başlık kenarlara çok yakın/taşıyor.",
        suggestion="Başlığı kısaltın veya punto küçültün.",
    )

    passed = sum(1 for c in checks if c.status == "pass")
    warned = sum(1 for c in checks if c.status == "warn")
    failed = sum(1 for c in checks if c.status == "fail")
    status = "error" if failed else ("review" if warned else "ok")

    return QcReport(
        design_id=design.id,
        status=status,
        passed=passed,
        warned=warned,
        failed=failed,
        checks=checks,
    )
