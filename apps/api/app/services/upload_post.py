"""Upload-Post yönetilen yayın sağlayıcısı.

Meta uygulaması / app review gerekmez; Instagram hesabı Upload-Post panelinden
bağlanır. Medya **doğrudan dosya** olarak yüklenir (public URL gerekmez).

Auth: ``Authorization: Apikey <key>`` başlığı. Panel: https://app.upload-post.com
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass, field

import httpx

from app.core.config import get_settings
from app.core.errors import AppError


@dataclass
class UploadPostResult:
    raw: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return bool(self.raw)


class UploadPostPublisher:
    name = "upload-post"

    def __init__(
        self,
        *,
        api_key: str,
        user: str,
        base_url: str = "https://api.upload-post.com",
        timeout: float = 300.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key
        self.user = user
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client = client

    def is_configured(self) -> bool:
        return bool(self.api_key and self.user)

    def _check(self) -> None:
        if not self.is_configured():
            raise AppError(
                "Upload-Post yapılandırılmadı (UPLOAD_POST_API_KEY / UPLOAD_POST_USER).",
                status_code=503,
                code="upload_post_not_configured",
            )

    def _client_ctx(self) -> contextlib.AbstractContextManager[httpx.Client]:
        if self._client is not None:
            return contextlib.nullcontext(self._client)
        return httpx.Client(timeout=self.timeout)

    def _post(self, path: str, data: dict, files: list) -> dict:
        headers = {"Authorization": f"Apikey {self.api_key}"}
        with self._client_ctx() as client:
            try:
                response = client.post(
                    f"{self.base_url}{path}", data=data, files=files, headers=headers
                )
            except httpx.HTTPError as exc:
                raise AppError(
                    f"Upload-Post'a ulaşılamadı: {exc}", status_code=502, code="upload_post_error"
                ) from exc
        if response.status_code not in (200, 201):
            raise AppError(
                f"Upload-Post hatası (HTTP {response.status_code}): {response.text[:300]}",
                status_code=502,
                code="upload_post_error",
            )
        try:
            return response.json()
        except ValueError:
            return {"raw": response.text}

    def _get(self, path: str, params: dict | None = None) -> dict:
        """Salt-okuma GET çağrısı (istatistik vb.). Yazma yapmaz."""
        self._check()
        headers = {"Authorization": f"Apikey {self.api_key}"}
        with self._client_ctx() as client:
            try:
                response = client.get(
                    f"{self.base_url}{path}", params=params or None, headers=headers
                )
            except httpx.HTTPError as exc:
                raise AppError(
                    f"Upload-Post'a ulaşılamadı: {exc}", status_code=502, code="upload_post_error"
                ) from exc
        if response.status_code != 200:
            raise AppError(
                f"Upload-Post hatası (HTTP {response.status_code}): {response.text[:300]}",
                status_code=502,
                code="upload_post_error",
            )
        try:
            return response.json()
        except ValueError:
            return {"raw": response.text}

    def get_post_analytics(self, request_id: str, *, platform: str | None = None) -> dict:
        """Bir yayının platform metrikleri (salt-okuma)."""
        params = {"platform": platform} if platform else None
        return self._get(f"/api/uploadposts/post-analytics/{request_id}", params)

    def get_total_impressions(self, *, platform: str | None = None) -> dict:
        """Hesap toplam görüntüleme/erişim özeti (salt-okuma)."""
        params = {"platform": platform} if platform else None
        return self._get(f"/api/uploadposts/total-impressions/{self.user}", params)

    # --- Topluluk (yorum/DM) ---

    def list_comments(self, post_id: str, *, platform: str = "instagram", limit: int = 50) -> dict:
        """Bir gönderinin yorumları (salt-okuma)."""
        return self._get(
            "/api/uploadposts/comments",
            {"platform": platform, "user": self.user, "post_id": post_id, "limit": limit},
        )

    def list_dm_conversations(self, *, platform: str = "instagram", limit: int = 25) -> dict:
        """DM konuşmaları (salt-okuma)."""
        return self._get(
            "/api/uploadposts/dms/conversations",
            {"platform": platform, "user": self.user, "limit": limit},
        )

    def _post_json(self, path: str, body: dict) -> dict:
        self._check()
        headers = {
            "Authorization": f"Apikey {self.api_key}",
            "Content-Type": "application/json",
        }
        with self._client_ctx() as client:
            try:
                response = client.post(f"{self.base_url}{path}", json=body, headers=headers)
            except httpx.HTTPError as exc:
                raise AppError(
                    f"Upload-Post'a ulaşılamadı: {exc}", status_code=502, code="upload_post_error"
                ) from exc
        if response.status_code not in (200, 201):
            raise AppError(
                f"Upload-Post hatası (HTTP {response.status_code}): {response.text[:300]}",
                status_code=502,
                code="upload_post_error",
            )
        try:
            return response.json()
        except ValueError:
            return {"raw": response.text}

    def reply_comment(
        self, *, post_id: str, comment_id: str, text: str, platform: str = "instagram"
    ) -> dict:
        """Bir yoruma cevap yazar (YAZMA — yalnız onaylı + kapı açıkken çağrılır)."""
        return self._post_json(
            "/api/uploadposts/comments/create",
            {"platform": platform, "user": self.user, "post_id": post_id,
             "comment_id": comment_id, "message": text},
        )

    def send_dm(self, *, recipient_id: str, text: str, platform: str = "instagram") -> dict:
        """Bir kişiye DM gönderir (YAZMA — yalnız onaylı + kapı açıkken çağrılır).

        Instagram'da ``recipient_id`` kişinin IG-scoped id'sidir (string)."""
        return self._post_json(
            "/api/uploadposts/dms/send",
            {"platform": platform, "user": self.user,
             "recipient_id": str(recipient_id), "message": text},
        )

    def publish_image(self, image_bytes: bytes, caption: str | None = None) -> UploadPostResult:
        self._check()
        files = [("photos[]", ("gorsel.jpg", image_bytes, "image/jpeg"))]
        data = {"title": caption or "", "user": self.user, "platform[]": "instagram"}
        return UploadPostResult(raw=self._post("/api/upload_photos", data, files))

    def publish_video(
        self, video_bytes: bytes, caption: str | None = None, *, media_type: str = "REELS"
    ) -> UploadPostResult:
        self._check()
        files = [("video", ("video.mp4", video_bytes, "video/mp4"))]
        data = {"title": caption or "", "user": self.user, "platform[]": "instagram"}
        if media_type:
            data["media_type"] = media_type
        return UploadPostResult(raw=self._post("/api/upload", data, files))


def get_upload_post_publisher() -> UploadPostPublisher:
    settings = get_settings()
    return UploadPostPublisher(
        api_key=settings.upload_post_api_key,
        user=settings.upload_post_user,
        base_url=settings.upload_post_base_url,
    )
