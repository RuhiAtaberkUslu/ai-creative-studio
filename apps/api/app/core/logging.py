"""Yapılandırılmış loglama.

Hassas alanlar (API anahtarı, parola, token) log satırlarından maskelenir;
prensipler gereği anahtarlar hiçbir zaman loglanmaz.
"""

import logging
import re
import sys

# Metin içinde geçebilecek hassas değerler için maskeleme kalıpları.
_MASK_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)(api[_-]?key|token|secret|password)\s*[=:]\s*\S+"),
)


class _MaskingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)
        for pattern in _MASK_PATTERNS:
            message = pattern.sub(r"\1=***", message)
        return message


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        _MaskingFormatter("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s")
    )

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())

    # Aşırı gürültülü kütüphaneleri sakinleştir.
    logging.getLogger("uvicorn.access").setLevel("WARNING")
