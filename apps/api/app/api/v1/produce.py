"""Manuel üretim API'si: tur şablonu + ek prompt."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.produce import ProduceRequest, ProduceResult
from app.services import produce as produce_service

router = APIRouter(prefix="/produce", tags=["produce"])


@router.post("", response_model=ProduceResult, status_code=201)
def produce_design(
    data: ProduceRequest,
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ProduceResult:
    """Tur şablonundan içerik üretir (ek prompt ile amacı belirt)."""
    result = produce_service.produce(
        db,
        project_id=project_id,
        tour_id=data.tour_id,
        template_id=data.template_id,
        format_id=data.format_id,
        extra_prompt=data.extra_prompt,
        generate_hero=data.generate_hero,
        kind=data.kind,
        submit_for_approval=data.submit_for_approval,
    )
    return ProduceResult(**result)
