"""Medya yükleme ve kayıt servisi.

Kurallar:
- Yüklemeler MIME/uzantı/boyut açısından doğrulanır.
- Görseller Pillow ile bütünlük kontrolünden geçer, ölçüleri ve thumbnail'i üretilir.
- ``origin`` alanı orijinal ile AI çıktısını ayırır; farklı klasörlere yazılır.
- Orijinaller asla AI çıktısıyla ezilmez (depolama üzerine yazmayı reddeder).
- Aynı içerik (checksum) tekrar yüklenirse mevcut kayıt döndürülür.
"""

from __future__ import annotations

import hashlib
import io
import mimetypes
import uuid
from pathlib import Path

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ValidationError
from app.models.enums import MediaCategory, MediaOrigin
from app.models.media import MediaFile
from app.services.tenant import default_tenant_id, tenant_id_for_project
from app.storage.base import StorageBackend

ALLOWED_IMAGE_MIME = {"image/jpeg", "image/png", "image/webp", "image/gif"}
ALLOWED_VIDEO_MIME = {"video/mp4", "video/quicktime", "video/webm"}
ALLOWED_AUDIO_MIME = {"audio/mpeg", "audio/wav", "audio/x-wav"}
ALLOWED_DOCUMENT_MIME = {"application/pdf", "image/svg+xml", "image/openraster"}
ALLOWED_FONT_MIME = {
    "font/ttf",
    "font/otf",
    "font/woff",
    "font/woff2",
    "application/x-font-ttf",
    "application/x-font-otf",
}
FONT_EXTENSIONS = {".ttf", ".otf", ".woff", ".woff2"}

THUMBNAIL_MAX_SIZE = (512, 512)

# origin → depolama üst klasörü. Orijinaller ayrı klasörde tutulur.
ORIGIN_FOLDER = {
    MediaOrigin.ORIGINAL.value: "originals",
    MediaOrigin.UPLOADED.value: "originals",
    MediaOrigin.AI_GENERATED.value: "generated",
    MediaOrigin.COMPOSED.value: "designs",
    MediaOrigin.EXPORT.value: "exports",
}


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _infer_mime(content_type: str | None, filename: str | None) -> str:
    if content_type and content_type != "application/octet-stream":
        return content_type
    guessed, _ = mimetypes.guess_type(filename or "")
    return guessed or content_type or "application/octet-stream"


def _categorize(mime: str, filename: str | None) -> MediaCategory | None:
    if mime in ALLOWED_IMAGE_MIME:
        return MediaCategory.IMAGE
    if mime in ALLOWED_VIDEO_MIME:
        return MediaCategory.VIDEO
    if mime in ALLOWED_AUDIO_MIME:
        return MediaCategory.AUDIO
    if mime in ALLOWED_DOCUMENT_MIME or mime in ALLOWED_FONT_MIME:
        return MediaCategory.DOCUMENT
    if Path(filename or "").suffix.lower() in FONT_EXTENSIONS:
        return MediaCategory.DOCUMENT
    return None


def _probe_image(data: bytes) -> tuple[int, int]:
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            return img.size
    except Exception as exc:  # Pillow çeşitli hatalar fırlatabilir (SyntaxError dahil)
        raise ValidationError("Geçersiz veya bozuk görsel dosyası.") from exc


def _make_thumbnail(data: bytes) -> bytes | None:
    try:
        with Image.open(io.BytesIO(data)) as img:
            rgb = img.convert("RGB")
            rgb.thumbnail(THUMBNAIL_MAX_SIZE)
            buffer = io.BytesIO()
            rgb.save(buffer, format="JPEG", quality=82)
            return buffer.getvalue()
    except Exception:
        return None


def _extension(mime: str, filename: str | None) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix:
        return suffix
    return mimetypes.guess_extension(mime) or ".bin"


def save_upload(
    db: Session,
    storage: StorageBackend,
    *,
    data: bytes,
    filename: str | None,
    content_type: str | None,
    origin: str = MediaOrigin.UPLOADED.value,
    project_id: uuid.UUID | None = None,
    source_provider: str | None = None,
) -> tuple[MediaFile, bool]:
    """Dosyayı doğrular, depolar ve kaydını oluşturur.

    Dönen değer: ``(media_file, deduplicated)``.
    """

    settings = get_settings()

    if origin not in ORIGIN_FOLDER:
        raise ValidationError(f"Geçersiz origin değeri: {origin}")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) == 0:
        raise ValidationError("Boş dosya yüklenemez.")
    if len(data) > max_bytes:
        raise ValidationError(
            f"Dosya çok büyük. En fazla {settings.max_upload_mb} MB."
        )

    mime = _infer_mime(content_type, filename)
    category = _categorize(mime, filename)
    if category is None:
        raise ValidationError(f"Desteklenmeyen dosya türü: {mime}")

    width = height = None
    if category is MediaCategory.IMAGE:
        width, height = _probe_image(data)

    checksum = sha256_hex(data)

    # Aynı içerik tekrar yüklendiyse mevcut kaydı döndür.
    existing = db.execute(
        select(MediaFile).where(
            MediaFile.checksum == checksum,
            MediaFile.origin == origin,
        )
    ).scalars().first()
    if existing is not None:
        return existing, True

    folder = ORIGIN_FOLDER[origin]
    extension = _extension(mime, filename)
    storage_key = f"{folder}/{uuid.uuid4().hex}{extension}"
    storage.save(storage_key, data)

    meta: dict = {}
    if category is MediaCategory.IMAGE:
        thumbnail = _make_thumbnail(data)
        if thumbnail is not None:
            thumbnail_key = f"thumbs/{uuid.uuid4().hex}.jpg"
            storage.save(thumbnail_key, thumbnail)
            meta["thumbnail_key"] = thumbnail_key

    tenant_id = tenant_id_for_project(db, project_id) if project_id else None
    if tenant_id is None:
        tenant_id = default_tenant_id(db)

    record = MediaFile(
        tenant_id=tenant_id,
        storage_key=storage_key,
        origin=origin,
        category=category.value,
        mime_type=mime,
        size_bytes=len(data),
        width=width,
        height=height,
        checksum=checksum,
        source_provider=source_provider,
        project_id=project_id,
        meta=meta,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record, False
