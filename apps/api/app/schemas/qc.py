"""Quality Control şemaları."""

from __future__ import annotations

import uuid

from pydantic import BaseModel


class QcCheck(BaseModel):
    id: str
    label: str
    status: str  # pass | warn | fail
    detail: str = ""
    suggestion: str | None = None


class QcReport(BaseModel):
    design_id: uuid.UUID
    status: str  # ok | review | error
    passed: int
    warned: int
    failed: int
    checks: list[QcCheck]
