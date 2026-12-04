"""Tasarım API endpoint'leri."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.design import DesignRead
from app.services import design as design_service

router = APIRouter(prefix="/designs", tags=["designs"])


@router.get("", response_model=list[DesignRead])
def list_designs(
    project_id: uuid.UUID | None = Query(None),
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[DesignRead]:
    return [
        DesignRead.model_validate(design)
        for design in design_service.list_designs(
            db, project_id=project_id, limit=limit
        )
    ]


@router.get("/{design_id}", response_model=DesignRead)
def get_design(design_id: uuid.UUID, db: Session = Depends(get_db)) -> DesignRead:
    return DesignRead.model_validate(design_service.get_design_or_404(db, design_id))


@router.delete("/{design_id}", status_code=204)
def delete_design(design_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    design = design_service.get_design_or_404(db, design_id)
    design_service.delete_design(db, design)
    return Response(status_code=204)
