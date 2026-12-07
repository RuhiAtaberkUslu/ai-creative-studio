"""Medya API endpoint'leri."""

from __future__ import annotations

import io
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.db.session import get_db
from app.models.enums import MediaOrigin
from app.models.media import MediaFile
from app.schemas.media import MediaFileRead, MediaListResponse, MediaUploadResponse
from app.services.media import save_upload
from app.storage import get_storage
from app.storage.base import FileNotFoundInStorageError, StorageBackend

router = APIRouter(prefix="/media", tags=["media"])


@router.post("/upload", response_model=MediaUploadResponse, status_code=201)
async def upload_media(
    file: UploadFile = File(...),
    origin: str = Form(MediaOrigin.UPLOADED.value),
    project_id: uuid.UUID | None = Form(None),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> MediaUploadResponse:
    data = await file.read()
    record, deduplicated = save_upload(
        db,
        storage,
        data=data,
        filename=file.filename,
        content_type=file.content_type,
        origin=origin,
        project_id=project_id,
    )
    return MediaUploadResponse(
        media_file=MediaFileRead.model_validate(record),
        deduplicated=deduplicated,
        thumbnail_key=record.meta.get("thumbnail_key"),
    )


@router.get("", response_model=MediaListResponse)
def list_media(
    origin: str | None = Query(None),
    category: str | None = Query(None),
    project_id: uuid.UUID | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> MediaListResponse:
    stmt = select(MediaFile)
    count_stmt = select(func.count()).select_from(MediaFile)
    if origin:
        stmt = stmt.where(MediaFile.origin == origin)
        count_stmt = count_stmt.where(MediaFile.origin == origin)
    if category:
        stmt = stmt.where(MediaFile.category == category)
        count_stmt = count_stmt.where(MediaFile.category == category)
    if project_id:
        stmt = stmt.where(MediaFile.project_id == project_id)
        count_stmt = count_stmt.where(MediaFile.project_id == project_id)

    total = db.execute(count_stmt).scalar_one()
    rows = (
        db.execute(
            stmt.order_by(MediaFile.created_at.desc()).limit(limit).offset(offset)
        )
        .scalars()
        .all()
    )
    return MediaListResponse(
        items=[MediaFileRead.model_validate(row) for row in rows],
        total=total,
    )


def _get_or_404(db: Session, media_id: uuid.UUID) -> MediaFile:
    record = db.get(MediaFile, media_id)
    if record is None:
        raise NotFoundError("Medya kaydı bulunamadı.")
    return record


@router.get("/{media_id}", response_model=MediaFileRead)
def get_media(media_id: uuid.UUID, db: Session = Depends(get_db)) -> MediaFileRead:
    return MediaFileRead.model_validate(_get_or_404(db, media_id))


@router.get("/{media_id}/content")
def get_media_content(
    media_id: uuid.UUID,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> Response:
    record = _get_or_404(db, media_id)
    try:
        data = storage.read(record.storage_key)
    except FileNotFoundInStorageError as exc:
        raise NotFoundError("Dosya depoda bulunamadı.") from exc
    return Response(content=data, media_type=record.mime_type or "application/octet-stream")


@router.get("/{media_id}/thumbnail")
def get_media_thumbnail(
    media_id: uuid.UUID,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> Response:
    record = _get_or_404(db, media_id)
    thumbnail_key = record.meta.get("thumbnail_key")
    if not thumbnail_key:
        raise NotFoundError("Bu kayıt için thumbnail yok.")
    try:
        data = storage.read(thumbnail_key)
    except FileNotFoundInStorageError as exc:
        raise NotFoundError("Thumbnail depoda bulunamadı.") from exc
    return Response(content=data, media_type="image/jpeg")


@router.get("/{media_id}/ig.jpg")
def get_media_ig_jpeg(
    media_id: uuid.UUID,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> Response:
    """Instagram yayını için JPEG (Meta yalnızca JPEG görsel kabul eder)."""
    record = _get_or_404(db, media_id)
    try:
        data = storage.read(record.storage_key)
    except FileNotFoundInStorageError as exc:
        raise NotFoundError("Dosya depoda bulunamadı.") from exc
    try:
        image = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception as exc:  # noqa: BLE001
        raise NotFoundError("Bu kayıt bir görsel değil.") from exc
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=92)
    return Response(content=buffer.getvalue(), media_type="image/jpeg")


@router.delete("/{media_id}", status_code=204)
def delete_media(
    media_id: uuid.UUID,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> Response:
    record = _get_or_404(db, media_id)
    storage_key = record.storage_key
    thumbnail_key = record.meta.get("thumbnail_key")

    db.delete(record)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "Bu medya bir marka varlığı veya tasarım tarafından kullanılıyor."
        ) from exc

    storage.delete(storage_key)
    if thumbnail_key:
        storage.delete(thumbnail_key)
    return Response(status_code=204)
