"""Uygulama seviyesinde hata sınıfları ve HTTP eşlemesi.

Domain hataları FastAPI'den bağımsız tutulur; ``main.py`` içinde HTTP
yanıtlarına dönüştürülür. Böylece servis katmanı HTTP'yi bilmez.
"""

from typing import Any


class AppError(Exception):
    """Tüm uygulama hatalarının taban sınıfı."""

    status_code: int = 400
    code: str = "app_error"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code
        self.details = details or {}


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ValidationError(AppError):
    status_code = 422
    code = "validation_error"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class ProviderNotConfigured(AppError):
    """AI sağlayıcısı yapılandırılmadığında fırlatılır.

    Bu hata fırlatıldığında sistem ASLA sahte üretim yapmaz; kullanıcıya
    sağlayıcının yapılandırılmadığı açıkça bildirilir.
    """

    status_code = 409
    code = "provider_not_configured"


class ProviderUnavailable(AppError):
    """Sağlayıcı yapılandırılmış ama şu an erişilemiyor."""

    status_code = 503
    code = "provider_unavailable"
