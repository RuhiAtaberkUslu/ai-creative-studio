"""Tasarım API endpoint'leri."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.design import DesignRead
from app.schemas.qc import QcReport
from app.services import design as design_service
from app.services import qc as qc_service
from app.storage import get_storage
from app.storage.base import StorageBackend

router = APIRouter(prefix="/designs", tags=["designs"])


@router.get("", response_model=list[DesignRead])
def list_designs(
    project_id: uuid.UUID | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[DesignRead]:
    return [
        DesignRead.model_validate(design)
        for design in design_service.list_designs(
            db, project_id=project_id, status=status, limit=limit
        )
    ]


@router.get("/{design_id}", response_model=DesignRead)
def get_design(design_id: uuid.UUID, db: Session = Depends(get_db)) -> DesignRead:
    return DesignRead.model_validate(design_service.get_design_or_404(db, design_id))


@router.get("/{design_id}/qc", response_model=QcReport)
def design_qc(design_id: uuid.UUID, db: Session = Depends(get_db)) -> QcReport:
    design = design_service.get_design_or_404(db, design_id)
    return qc_service.evaluate_design(db, design)


@router.post("/{design_id}/regenerate", response_model=DesignRead, status_code=201)
def regenerate_design(
    design_id: uuid.UUID,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> DesignRead:
    design = design_service.get_design_or_404(db, design_id)
    new_design, _media = design_service.regenerate_design(db, storage, design)
    return DesignRead.model_validate(new_design)


@router.delete("/{design_id}", status_code=204)
def delete_design(design_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    design = design_service.get_design_or_404(db, design_id)
    design_service.delete_design(db, design)
    return Response(status_code=204)
