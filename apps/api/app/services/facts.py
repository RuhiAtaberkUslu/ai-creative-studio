"""Facts serializer — tur/kampanya verisini prompt'a DÜZ METİN olarak basar.

Amaç: `repr` (Python liste/dict gösterimi) ve okunması zor yapılar prompt'a
girmesin. AI yalnızca bu düz metni görür; gerçekleri tahmin etmez.

Kullanıldığı yerler: brief ve storyboard prompt'ları.
"""

from __future__ import annotations

from typing import Any

from app.core.config import get_settings

_CURRENCY = {"TRY": "TRY", "USD": "USD", "EUR": "EUR", "GBP": "GBP"}


def _clean(items: list[Any] | None) -> list[str]:
    return [str(i).strip() for i in (items or []) if str(i).strip()]


def _join(items: list[Any] | None) -> str:
    return "; ".join(_clean(items))


def _money(price: Any, currency: str | None) -> str:
    try:
        value = f"{float(price):,.0f}".replace(",", ".")
    except (TypeError, ValueError):
        value = str(price)
    symbol = _CURRENCY.get(str(currency or "TRY").upper(), str(currency or ""))
    return f"{value} {symbol}".strip()


def _duration(days: Any) -> str:
    try:
        d = int(days)
    except (TypeError, ValueError):
        return ""
    if d <= 0:
        return ""
    nights = d - 1
    return f"{d} gün {nights} gece" if nights > 0 else f"{d} gün"


def _accommodation(value: Any) -> str:
    if isinstance(value, dict):
        nights = value.get("nights")
        if nights:
            return f"{nights} gece"
        return "; ".join(f"{k}: {v}" for k, v in value.items() if v not in (None, "", [], {}))
    return str(value or "")


def _transport(value: Any) -> str:
    if isinstance(value, dict):
        parts = [str(v) for v in value.values() if v not in (None, "", [], {})]
        return "; ".join(parts)
    return str(value or "")


def _itinerary(value: Any) -> str:
    if not isinstance(value, list):
        return ""
    lines = []
    for item in value:
        if isinstance(item, dict):
            day = item.get("day")
            title = item.get("title") or item.get("description") or ""
            lines.append(f"{day}. Gün: {title}" if day else str(title))
        elif str(item).strip():
            lines.append(str(item).strip())
    return "\n    ".join(lines)


def _booking(value: Any) -> str:
    settings = get_settings()
    parts: list[str] = []
    if isinstance(value, dict):
        parts.append(
            f"telefon {value['phone']}" if value.get("phone") else f"telefon {settings.default_phone}"
        )
        if value.get("whatsapp"):
            parts.append(f"WhatsApp {value['whatsapp']}")
        if value.get("deposit"):
            deposit = str(value["deposit"])
            parts.append(deposit if "kapora" in deposit.lower() else f"kapora {deposit}")
        dates = _clean(value.get("departure_dates"))
        if dates:
            parts.append("kalkış tarihleri: " + ", ".join(dates))
        cities = _clean(value.get("departure_cities"))
    else:
        parts.append(f"telefon {settings.default_phone}")
        cities = []
    if not cities:
        cities = _clean(settings.default_departure_cities.split(","))
    if cities:
        parts.append("çıkış şehirleri: " + ", ".join(cities))
    return " | ".join(parts)


def _audience(value: Any) -> str:
    if isinstance(value, dict):
        return "; ".join(f"{k}: {v}" for k, v in value.items() if v not in (None, "", [], {}))
    return str(value or "")


def serialize_tour(tour: Any) -> str:
    if tour is None:
        return ""
    lines: list[str] = []

    def add(label: str, value: str | None) -> None:
        if value:
            lines.append(f"- {label}: {value}")

    add("Tur adı", getattr(tour, "name", None))
    add("Destinasyon", getattr(tour, "destination", None))
    add("Süre", _duration(getattr(tour, "duration_days", None)))
    if getattr(tour, "start_date", None) or getattr(tour, "end_date", None):
        add("Tarih aralığı", f"{tour.start_date or '?'} – {tour.end_date or '?'}")
    if getattr(tour, "price", None) is not None:
        add("Fiyat (kişi başı)", _money(tour.price, getattr(tour, "currency", None)))
    add("Dahil olanlar", _join(getattr(tour, "inclusions", None)))
    add("Hariç olanlar", _join(getattr(tour, "exclusions", None)))
    add("Konaklama", _accommodation(getattr(tour, "accommodation", None)))
    add("Ulaşım", _transport(getattr(tour, "transport", None)))
    itinerary = _itinerary(getattr(tour, "itinerary", None))
    add("Program", f"\n    {itinerary}" if itinerary else None)
    add("Rezervasyon", _booking(getattr(tour, "booking_info", None)))
    add("Hedef kitle (verilen)", _audience(getattr(tour, "target_audience", None)))
    add("Kampanya hedefi", getattr(tour, "campaign_goal", None))
    return "\n".join(lines)


def serialize_facts(tour: Any, campaign: Any = None, brief: Any = None) -> str:
    """Tur + kampanya + brief'i tek bir düz metin bloğuna çevirir."""
    blocks: list[str] = []

    campaign_lines: list[str] = []
    if campaign is not None:
        if getattr(campaign, "name", None):
            campaign_lines.append(f"- Kampanya: {campaign.name}")
        if getattr(campaign, "objective", None):
            campaign_lines.append(f"- Amaç: {campaign.objective}")
    if campaign_lines:
        blocks.append("\n".join(campaign_lines))

    tour_block = serialize_tour(tour)
    if tour_block:
        blocks.append(tour_block)

    brief_lines: list[str] = []
    if brief is not None:
        key_message = getattr(brief, "key_message", None)
        if key_message:
            brief_lines.append(f"- Ana mesaj: {key_message}")
        slogans = _clean(getattr(brief, "slogans", None))[:3]
        if slogans:
            brief_lines.append(f"- Sloganlar: {'; '.join(slogans)}")
    if brief_lines:
        blocks.append("\n".join(brief_lines))

    return "\n\n".join(blocks) if blocks else "- (ek bilgi yok)"
