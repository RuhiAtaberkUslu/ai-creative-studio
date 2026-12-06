"""Faz 0 düzeltme testleri: facts serializer, gün/gece, caption emoji, hero prompt, kamera."""

from __future__ import annotations

from types import SimpleNamespace

from app.services import caption as caption_service
from app.services import design as design_service
from app.services.facts import serialize_facts
from app.services.motion import _camera
from app.services.oneclick import _hero_prompt


def _tour(**overrides) -> SimpleNamespace:
    base = dict(
        name="Kars-Erzurum Doğu Ekspresi Turu",
        destination="Kars / Erzurum · Sarıkamış",
        duration_days=2,
        price="7750.00",
        currency="TRY",
        inclusions=["1 Gece Konaklama", "2 Sabah Kahvaltısı"],
        exclusions=["Öğle yemekleri"],
        accommodation={"nights": 1},
        transport={"note": "Tren yataklı değildir", "train_segment": "Erzurum-Kars"},
        itinerary=[{"day": 1, "title": "Kars yolculuğu"}, {"day": 2, "title": "Sarıkamış"}],
        target_audience={},
        booking_info={
            "phone": "0850 303 01 60",
            "whatsapp": "0532 490 16 16",
            "deposit": "3.500 TRY kapora",
            "departure_dates": ["2027-01-09", "2027-01-23"],
        },
        campaign_goal="Kış dönemi rezervasyonları",
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _campaign(**overrides) -> SimpleNamespace:
    base = dict(name="Kış Kampanyası", objective="Rezervasyon")
    base.update(overrides)
    return SimpleNamespace(**base)


# --- Facts serializer (repr yok) ---


def test_facts_has_no_python_repr() -> None:
    text = serialize_facts(_tour(), _campaign())
    assert "[" not in text and "]" not in text
    assert "{" not in text and "}" not in text
    assert "'" not in text  # Python repr'undaki tek tırnaklar yok


def test_facts_contains_plain_fields() -> None:
    text = serialize_facts(_tour(), _campaign())
    assert "- Tur adı: Kars-Erzurum Doğu Ekspresi Turu" in text
    assert "- Süre: 2 gün 1 gece" in text
    assert "Dahil olanlar: 1 Gece Konaklama; 2 Sabah Kahvaltısı" in text
    assert "1. Gün: Kars yolculuğu" in text
    assert "telefon 0850 303 01 60" in text
    assert "kalkış tarihleri: 2027-01-09, 2027-01-23" in text


def test_facts_empty() -> None:
    assert serialize_facts(None, None) == "- (ek bilgi yok)"


# --- Gün/gece (design) ---


def test_duration_label_two_days() -> None:
    data = design_service.build_design_data(_tour(duration_days=2))
    assert data["duration_label"] == "2 GÜN 1 GECE"


def test_duration_label_single_day() -> None:
    data = design_service.build_design_data(_tour(duration_days=1))
    assert data["duration_label"] == "1 GÜN"


def test_duration_label_three_days() -> None:
    data = design_service.build_design_data(_tour(duration_days=3))
    assert data["duration_label"] == "3 GÜN 2 GECE"


# --- Caption emoji (koşullu) ---


def test_caption_train_emoji() -> None:
    text = caption_service.build_caption(_tour(), _campaign())
    assert text.startswith("🚂 ")


def test_caption_generic_emoji() -> None:
    tour = _tour(name="Kapadokya Balon Turu", destination="Nevşehir", transport={})
    text = caption_service.build_caption(tour, _campaign())
    assert text.startswith("🧳 ")


# --- Hero prompt (Türkçe ad girmez) ---


def test_hero_prompt_excludes_turkish_name() -> None:
    prompt = _hero_prompt(_tour(), _campaign())
    assert "Doğu" not in prompt and "Sarıkamış" not in prompt
    assert "photograph" in prompt


def test_hero_prompt_ascii_destination_kept() -> None:
    prompt = _hero_prompt(_tour(destination="Kas"), _campaign())
    assert prompt.startswith("Kas,")


# --- Kamera eşlemesi ---


def test_camera_push_in_default_center() -> None:
    assert _camera("push-in") == (True, "none")
    assert _camera("") == (True, "none")
    assert _camera("drone-orbit") == (True, "none")


def test_camera_pan_and_pull() -> None:
    assert _camera("pan-left") == (True, "left")
    assert _camera("tilt-down") == (True, "down")
    assert _camera("pull-out") == (False, "none")
