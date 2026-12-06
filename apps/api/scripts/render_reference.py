"""Referans sahne üretici (geliştirme aracı).

Gerçek tur verisiyle tek bir poster-düzeni sahne üretir; mp4 + değerlendirme
kareleri yazar. Ürün kodu değildir, hızlı görsel iterasyon içindir.

Kullanım (api konteynerinde):
    python scripts/render_reference.py /tmp/bg.png /tmp/out.mp4 [lower|upper]
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.motion_design import compose_scene_layers, render_reference_scene  # noqa: E402
from app.services.motion_design import _run  # noqa: E402
from app.core.config import get_settings  # noqa: E402

ACCENT = (226, 58, 46)

REFERENCE = dict(
    kicker="Bu kış kaçırma",
    title="Doğu Ekspresi",
    accent_word="Ekspresi",
    meta="Kars · Erzurum · Sarıkamış",
    pill_text="2 gün  ·  ₺7.750'den başlayan",
)


def main() -> None:
    bg_path = sys.argv[1]
    out_path = sys.argv[2]
    mode = sys.argv[3] if len(sys.argv) > 3 else "lower"
    music_path = sys.argv[4] if len(sys.argv) > 4 else None
    width, height = 1080, 1920
    duration = 6.0
    if mode == "upper":
        variant, scrim = "center", (0.52, 0.0, 240)
    elif mode == "hero":
        variant, scrim = "hero", (0.30, 1.0, 240)
    else:
        variant, scrim = "standard", (0.30, 1.0, 240)
    composed = compose_scene_layers(
        width=width, height=height, accent=ACCENT, variant=variant, **REFERENCE
    )
    bg = open(bg_path, "rb").read()
    music = open(music_path, "rb").read() if music_path else None
    mp4 = render_reference_scene(
        bg, composed["layers"], composed["bar"], width, height, duration=duration, accent=ACCENT,
        scrim=scrim, music=music, sweep=composed["sweep"],
    )
    open(out_path, "wb").write(mp4)
    # değerlendirme kareleri
    for t in ("0.6", "2.5", "4.4"):
        _run([get_settings().ffmpeg_path, "-y", "-ss", t, "-i", out_path, "-frames:v", "1",
              f"{out_path}.t{t}.png"])
    print("mp4:", out_path, len(mp4), "bytes")


if __name__ == "__main__":
    main()
