"""Görsel üretim politikası.

Ürünün kuralı: **üretilen görsellerde insan yok.** Bu politika sağlayıcı
seviyesinde zorunlu uygulanır; böylece hangi kod yolu olursa olsun (design,
reel sahnesi, doğrudan görsel üretimi) hiçbir üretimde insan/figür çıkmaz.
"""

from __future__ import annotations

HUMAN_BAN_NEGATIVE = (
    "person, people, human, humans, man, woman, men, women, boy, girl, child, "
    "children, face, faces, portrait, selfie, crowd, body, hands, arms, legs, "
    "model, tourist, travelers, group of people, human figure, someone, "
    "silhouette of a person, head, skin, nudity"
)

HUMAN_BAN_POSITIVE_SUFFIX = (
    " — empty scene, no people, no humans, no faces, no portraits, "
    "no persons; only landscape, nature, architecture, food, interiors, "
    "objects and textures"
)


def enforce_no_humans(prompt: str) -> str:
    """Olumlu prompt'a 'insan yok' yönergesini ekler (zaten yoksa dokunmaz)."""
    text = (prompt or "").strip()
    lowered = text.lower()
    if "no people" in lowered or "no humans" in lowered or "insan yok" in lowered:
        return text
    return f"{text}{HUMAN_BAN_POSITIVE_SUFFIX}"


def merge_negative(negative: str | None) -> str:
    """Olumsuz prompt'a insan yasağı terimlerini ekler."""
    base = (negative or "").strip()
    return f"{base}, {HUMAN_BAN_NEGATIVE}" if base else HUMAN_BAN_NEGATIVE
