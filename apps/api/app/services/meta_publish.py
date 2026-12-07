"""Meta (Instagram Graph API) yayın sağlayıcısı — Facebook Login (Page'li).

Akış: container oluştur → durum poll → ``media_publish``. Medya **herkese açık**
bir URL'de olmalı (Meta kendisi indirir). Görselde Meta yalnızca JPEG kabul eder;
çağıran taraf JPEG URL'i vermelidir.

Anahtar/token yalnızca ortam değişkeninden gelir; yoksa ``AppError`` fırlatır
(sahte yayın yapılmaz).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import httpx

from app.core.config import get_settings
from app.core.errors import AppError

_READY = {"FINISHED"}
_FATAL = {"ERROR", "EXPIRED"}


@dataclass
class PublishResult:
    media_id: str
    container_id: str
    raw: dict = field(default_factory=dict)


class MetaPublisher:
    def __init__(
        self,
        *,
        host: str,
        version: str,
        access_token: str,
        ig_user_id: str,
        timeout: float = 120.0,
        poll_interval: float = 6.0,
        max_wait: float = 300.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.host = host
        self.version = version
        self.access_token = access_token
        self.ig_user_id = ig_user_id
        self.timeout = timeout
        self.poll_interval = poll_interval
        self.max_wait = max_wait
        self._client = client

    def is_configured(self) -> bool:
        return bool(self.access_token and self.ig_user_id and self.host)

    def _check(self) -> None:
        if not self.is_configured():
            raise AppError(
                "Meta yayın yapılandırılmadı (META_ACCESS_TOKEN / META_IG_USER_ID).",
                status_code=503,
                code="meta_not_configured",
            )

    def _base(self) -> str:
        return f"https://{self.host}/{self.version}"

    def _client_ctx(self):
        import contextlib

        if self._client is not None:
            return contextlib.nullcontext(self._client)
        return httpx.Client(timeout=self.timeout)

    def _post(self, url: str, data: dict) -> dict:
        with self._client_ctx() as client:
            response = client.post(url, data=data)
        if response.status_code != 200:
            raise AppError(
                f"Meta hatası (HTTP {response.status_code}): {response.text[:300]}",
                status_code=502,
                code="meta_error",
            )
        return response.json()

    def _get(self, url: str, params: dict) -> dict:
        with self._client_ctx() as client:
            response = client.get(url, params=params)
        if response.status_code != 200:
            raise AppError(
                f"Meta hatası (HTTP {response.status_code}): {response.text[:300]}",
                status_code=502,
                code="meta_error",
            )
        return response.json()

    def create_container(
        self,
        *,
        media_url: str,
        caption: str | None = None,
        kind: str = "image",
        media_type: str | None = None,
        is_ai_generated: bool = True,
    ) -> str:
        self._check()
        data: dict = {"access_token": self.access_token, "is_ai_generated": "true" if is_ai_generated else "false"}
        if media_type:
            data["media_type"] = media_type
        if kind == "video":
            data["video_url"] = media_url
        else:
            data["image_url"] = media_url
        if caption:
            data["caption"] = caption
        result = self._post(f"{self._base()}/{self.ig_user_id}/media", data)
        container_id = result.get("id")
        if not container_id:
            raise AppError("Meta container id döndürmedi.", status_code=502, code="meta_error")
        return str(container_id)

    def container_status(self, container_id: str) -> str:
        result = self._get(
            f"{self._base()}/{container_id}",
            {"fields": "status_code", "access_token": self.access_token},
        )
        return str(result.get("status_code") or "")

    def wait_container(self, container_id: str) -> str:
        deadline = time.monotonic() + self.max_wait
        while True:
            status = self.container_status(container_id)
            if status in _READY:
                return status
            if status in _FATAL:
                raise AppError(f"Meta container hazırlanamadı: {status}", status_code=502, code="meta_container")
            if time.monotonic() >= deadline:
                raise AppError("Meta container zaman aşımı.", status_code=504, code="meta_timeout")
            time.sleep(self.poll_interval)

    def publish(self, container_id: str) -> PublishResult:
        result = self._post(
            f"{self._base()}/{self.ig_user_id}/media_publish",
            {"creation_id": container_id, "access_token": self.access_token},
        )
        media_id = result.get("id")
        if not media_id:
            raise AppError("Meta media id döndürmedi.", status_code=502, code="meta_error")
        return PublishResult(media_id=str(media_id), container_id=container_id, raw=result)

    def publish_media(
        self,
        *,
        media_url: str,
        caption: str | None = None,
        kind: str = "image",
        media_type: str | None = None,
        is_ai_generated: bool = True,
    ) -> PublishResult:
        container_id = self.create_container(
            media_url=media_url, caption=caption, kind=kind, media_type=media_type,
            is_ai_generated=is_ai_generated,
        )
        self.wait_container(container_id)
        return self.publish(container_id)


def get_meta_publisher() -> MetaPublisher:
    settings = get_settings()
    return MetaPublisher(
        host=settings.meta_graph_host,
        version=settings.meta_api_version,
        access_token=settings.meta_access_token,
        ig_user_id=settings.meta_ig_user_id,
    )
