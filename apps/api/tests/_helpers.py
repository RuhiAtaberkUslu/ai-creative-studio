"""Test yardımcıları."""

import io
import random
from pathlib import Path

from PIL import Image


def make_png(size: tuple[int, int] = (800, 600), unique: bool = True) -> bytes:
    """Benzersiz PNG üretir; ``unique=False`` sabit içerik verir."""

    color = (
        (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))
        if unique
        else (200, 50, 50)
    )
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def write_bytes(path: Path, data: bytes) -> Path:
    path.write_bytes(data)
    return path
