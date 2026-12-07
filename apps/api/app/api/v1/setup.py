"""Kurulum (onboarding) API'si — düz dilde işletme kaydı. Teknik alan yok."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import onboarding
from app.services import seed as seed_service

router = APIRouter(prefix="/setup", tags=["setup"])


class SetupRequest(BaseModel):
    business_name: str = Field(min_length=1, max_length=200)
    website: str | None = Field(default=None, max_length=500)
    instagram: str | None = Field(default=None, max_length=200)


class SetupResponse(BaseModel):
    brand_id: str
    name: str
    slug: str
    website: str | None = None
    instagram: str | None = None


@router.post("", response_model=SetupResponse, status_code=201)
def setup(data: SetupRequest, db: Session = Depends(get_db)) -> SetupResponse:
    brand = onboarding.create_business(
        db, name=data.business_name, website=data.website, instagram=data.instagram
    )
    meta = brand.meta or {}
    return SetupResponse(
        brand_id=str(brand.id),
        name=brand.name,
        slug=brand.slug,
        website=meta.get("website"),
        instagram=meta.get("instagram"),
    )


@router.post("/seed", response_model=dict)
def run_seed(db: Session = Depends(get_db)) -> dict:
    """Erova marka sesi yedeğini uygular (varsa)."""
    return {"result": seed_service.ensure_erova_seed(db)}
