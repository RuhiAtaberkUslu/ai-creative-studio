"""Faz A / M2 — İçerik Direktörü (kapalı döngü) testleri."""

from __future__ import annotations

import datetime as _dt
import json
import types
from pathlib import Path

from sqlalchemy.orm import Session

from app.agent import decisions as decisions_mod
from app.agent import director
from app.models.approval import Approval
from app.models.project import Tour
from app.services import strategy as strategy_service
from app.services import templates as template_service
from app.storage.local import LocalStorage


class _StubProvider:
    name = "stub"

    def __init__(self, tour_id) -> None:  # noqa: ANN001
        self._tour_id = tour_id

    def generate(self, prompt, *, system=None, temperature=0.0, json_format=False):  # noqa: ANN001
        payload = {
            "diagnosis": "Takvim boş, poster üret.",
            "summary": "Günlük direktör",
            "tasks": [
                {
                    "kind": "poster",
                    "tour_id": str(self._tour_id),
                    "format": "4:5",
                    "scheduled_for": _dt.date.today().isoformat(),
                    "note": "Tanıtım",
                    "rationale": "Etkileşimi artırır",
                }
            ],
        }
        return types.SimpleNamespace(text=json.dumps(payload, ensure_ascii=False))


def _setup(session: Session, project):
    template_service.ensure_default_templates(session)
    tour = Tour(project_id=project.id, name="Kaçkarlar Turu")
    session.add(tour)
    session.commit()
    return tour


def _approvals(session: Session) -> list[Approval]:
    return session.query(Approval).filter(Approval.subject_type == "design").all()


def test_director_l0_only_proposes(session: Session, project, tmp_path: Path) -> None:
    tour = _setup(session, project)
    strategy_service.update_strategy(session, project.id, autonomy="L0")

    run = director.start(session, project_id=project.id, goal="Bu hafta")
    run = director.advance(
        session, run.id, provider=_StubProvider(tour.id), storage=LocalStorage(tmp_path)
    )

    assert run.status == "planned"  # L0: üretim yok
    assert _approvals(session) == []
    decisions = decisions_mod.list_decisions(session, run_id=run.id)
    assert all(d.status == "proposed" for d in decisions)
    assert any(d.kind == "plan" for d in decisions)


def test_director_l1_produces_to_approval(session: Session, project, tmp_path: Path) -> None:
    tour = _setup(session, project)
    strategy_service.update_strategy(session, project.id, autonomy="L1")

    run = director.start(session, project_id=project.id, goal="Bu hafta")
    run = director.advance(
        session, run.id, provider=_StubProvider(tour.id), storage=LocalStorage(tmp_path)
    )

    assert run.status == "waiting_approval"
    approvals = _approvals(session)
    assert len(approvals) == 1
    assert approvals[0].state == "in_review"  # L1: onay insanın
    # Kararlar icra edildi olarak işaretlendi.
    decisions = decisions_mod.list_decisions(session, run_id=run.id)
    assert any(d.kind == "create" and d.status == "executed" for d in decisions)


def test_director_l2_auto_approves_and_schedules(
    session: Session, project, tmp_path: Path
) -> None:
    tour = _setup(session, project)
    strategy_service.update_strategy(session, project.id, autonomy="L2")

    run = director.start(session, project_id=project.id, goal="Bu hafta")
    run = director.advance(
        session, run.id, provider=_StubProvider(tour.id), storage=LocalStorage(tmp_path)
    )

    assert run.status == "waiting_approval"
    approvals = _approvals(session)
    assert len(approvals) == 1
    assert approvals[0].state == "scheduled"  # L2: otomatik onay + zamanlama
    assert approvals[0].scheduled_at is not None


def test_director_advance_is_idempotent(session: Session, project, tmp_path: Path) -> None:
    tour = _setup(session, project)
    strategy_service.update_strategy(session, project.id, autonomy="L1")
    run = director.start(session, project_id=project.id, goal="x")
    first = director.advance(
        session, run.id, provider=_StubProvider(tour.id), storage=LocalStorage(tmp_path)
    )
    assert first.status == "waiting_approval"
    # İkinci çağrı yeni içerik üretmez (idempotent).
    again = director.advance(
        session, run.id, provider=_StubProvider(tour.id), storage=LocalStorage(tmp_path)
    )
    assert again.status == "waiting_approval"
    assert len(_approvals(session)) == 1
