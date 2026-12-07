"""Paylaşım metni (caption) üreticisi.

Tur verilerinden DETERMİNİSTİK bir Instagram caption'ı üretir: fiyat, tarih,
dahil/hariç hizmetler AI tarafından uydurulmaz; doğrudan tur kaydından gelir.
Boş bölümler atlanır.
"""

from __future__ import annotations

import datetime as _dt

from app.core.config import get_settings
from app.models.project import Campaign, Tour

_MONTHS = [
    "", "OCAK", "ŞUBAT", "MART", "NİSAN", "MAYIS", "HAZİRAN",
    "TEMMUZ", "AĞUSTOS", "EYLÜL", "EKİM", "KASIM", "ARALIK",
]
_WEEKDAYS = [
    "PAZARTESİ", "SALI", "ÇARŞAMBA", "PERŞEMBE", "CUMA", "CUMARTESİ", "PAZAR",
]


_CURRENCY_SYMBOL = {"TRY": "₺", "USD": "$", "EUR": "€", "GBP": "£"}


def _fmt_date(value: str) -> str:
    try:
        date = _dt.date.fromisoformat(str(value))
        return f"{date.day:02d} {_MONTHS[date.month]} | {_WEEKDAYS[date.weekday()]}"
    except (ValueError, TypeError):
        return str(value)


def _fmt_price(price) -> str:
    try:
        return f"{float(price):,.0f}".replace(",", ".")
    except (TypeError, ValueError):
        return str(price)


def _bullets(items: list) -> list[str]:
    return [f"▪️ {item}" for item in items if str(item).strip()]


def _title_emoji(tour: Tour | None, campaign: Campaign) -> str:
    haystack = " ".join(
        str(x or "") for x in (
            (tour.name if tour else ""), (tour.destination if tour else ""),
            ((tour.transport or {}).get("train_segment") if tour and tour.transport else ""),
            campaign.name,
        )
    ).lower()
    if any(word in haystack for word in ("ekspres", "ekspresi", "tren", "train", "demiryolu")):
        return "🚂"
    return "🧳"


def build_caption(tour: Tour | None, campaign: Campaign) -> str:
    lines: list[str] = []

    title = (tour.name if tour else campaign.name) or campaign.name
    duration = f" {tour.duration_days} GÜN" if tour and tour.duration_days else ""
    lines.append(f"{_title_emoji(tour, campaign)} {title.upper()}{duration}")

    if tour and tour.destination:
        lines.append(f"📍 {tour.destination}")

    booking = (tour.booking_info if tour else {}) or {}
    dates = booking.get("departure_dates") or []
    if dates:
        lines.append("")
        lines.append("📅 ÇIKIŞ TARİHLERİ:")
        lines.extend(_bullets([_fmt_date(d) for d in dates]))

    if tour and tour.price is not None:
        lines.append("")
        symbol = _CURRENCY_SYMBOL.get((tour.currency or "").upper(), tour.currency or "")
        lines.append(f"💰 Kişi başı: {_fmt_price(tour.price)} {symbol}".strip())
        deposit = booking.get("deposit")
        if deposit:
            lines.append(f"   ({deposit})")

    note = ((tour.transport or {}) if tour else {}).get("note")
    if note:
        lines.append("")
        lines.append(f"🔴 NOT: {note}")

    if tour and tour.itinerary:
        lines.append("")
        lines.append("🗺️ PROGRAM:")
        lines.extend(
            _bullets([item.get("title", "") for item in tour.itinerary if item.get("title")])
        )

    if tour and tour.inclusions:
        lines.append("")
        lines.append("✅ FİYATA DAHİL OLANLAR:")
        lines.extend(_bullets(tour.inclusions))

    if tour and tour.exclusions:
        lines.append("")
        lines.append("❌ ÜCRETE DAHİL OLMAYANLAR:")
        lines.extend(_bullets(tour.exclusions))

    contacts = []
    booking_phone = booking.get("phone") or get_settings().default_phone
    if booking_phone:
        contacts.append(f"📞 {booking_phone}")
    if booking.get("whatsapp"):
        contacts.append(f"📱 WhatsApp: {booking['whatsapp']}")
    if contacts:
        lines.append("")
        lines.append("REZERVASYON & BİLGİ İÇİN:")
        lines.append("   ".join(contacts))

    return "\n".join(lines).strip()
