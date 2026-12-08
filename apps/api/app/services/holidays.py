"""Faz B — özel gün servisi.

TR resmî/dinî günler **Nager.Date**'ten (ücretsiz, anahtarsız) çekilir; buna
küratörlü **temalı günler** (Dünya Kahve Günü vb.) eklenir. Ağ erişilemezse yalnız
küratörlü liste döner (uydurma yok, sessizce boş bırakmaz).

Kaynak: https://date.nager.at (PublicHolidays/{year}/{countryCode}).
"""

from __future__ import annotations

import datetime as _dt

import httpx

_NAGER_BASE = "https://date.nager.at/api/v3"

# Küratörlü temalı günler (ay, gün, ad) — statik seed; müşteri kaçanı ekleyebilir.
_CURATED: list[tuple[int, int, str]] = [
    (2, 14, "Sevgililer Günü"),
    (3, 8, "Dünya Kadınlar Günü"),
    (4, 22, "Dünya Günü"),
    (5, 18, "Uluslararası Müzeler Günü"),
    (6, 5, "Dünya Çevre Günü"),
    (6, 21, "Dünya Müzik Günü"),
    (7, 30, "Dünya Dostluk Günü"),
    (8, 19, "Dünya Fotoğrafçılık Günü"),
    (9, 27, "Dünya Turizm Günü"),
    (10, 1, "Dünya Kahve Günü"),
    (10, 4, "Dünya Hayvanları Koruma Günü"),
    (12, 31, "Yılbaşı Gecesi"),
]


def _nager_year(year: int, country: str) -> list[dict]:
    """Nager.Date'ten bir yılın resmî günlerini çeker (hata → boş)."""
    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.get(f"{_NAGER_BASE}/PublicHolidays/{year}/{country}")
        if response.status_code != 200:
            return []
        data = response.json()
    except Exception:  # noqa: BLE001 - ağ hatası → küratörlüye düşer
        return []
    out: list[dict] = []
    for item in data if isinstance(data, list) else []:
        date = item.get("date")
        name = item.get("localName") or item.get("name")
        if date and name:
            out.append({"date": date, "name": name, "kind": "public"})
    return out


def upcoming(
    *, days: int = 60, country: str = "TR", today: _dt.date | None = None
) -> list[dict]:
    """Bugünden itibaren `days` gün içindeki özel günler (resmî + temalı)."""
    today = today or _dt.date.today()
    end = today + _dt.timedelta(days=max(1, min(days, 365)))

    items: dict[tuple[str, str], dict] = {}
    for year in {today.year, end.year}:
        for item in _nager_year(year, country):
            items[(item["date"], item["name"])] = item

    for month, day, name in _CURATED:
        for year in {today.year, end.year}:
            try:
                date = _dt.date(year, month, day).isoformat()
            except ValueError:
                continue
            items.setdefault((date, name), {"date": date, "name": name, "kind": "observance"})

    result = [
        item
        for item in items.values()
        if today <= _dt.date.fromisoformat(item["date"]) <= end
    ]
    result.sort(key=lambda x: (x["date"], x["kind"]))
    return result
