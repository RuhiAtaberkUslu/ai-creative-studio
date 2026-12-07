"""Agent Parça 2 testleri: icra (ACT) — tasarım + caption üret, onaya gönder."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.agent import orchestrator
from app.schemas.brand import BrandCreate
from app.schemas.project import ProjectCreate, TourCreate
from app.services import brand as brand_service
from app.services import project as project_service
from app.services import templates as template_service
from app.storage.local import LocalStorage


def _setup(session: Session):
    template_service.ensure_default_templates(session)
    brand = brand_service.create_brand(session, BrandCreate(name="ExecBrand"))
    project = project_service.create_project(
        session, ProjectCreate(name="ExecProj", project_type="campaign", brand_id=brand.id)
    )
    tour = project_service.create_tour(
        session, project, TourCreate(name="Rize Yayla Turu", destination="Rize / Ayder")
    )
    return brand, project, tour


def _run_with_plan(session: Session, project, tasks: list[dict]):
    run = orchestrator.create_run(session, project_id=project.id, goal="icra")
    run.plan = {"summary": "plan", "tasks": tasks}
    session.commit()
    return run


def test_execute_creates_design_and_approval(session: Session, tmp_path: Path) -> None:
    _, project, tour = _setup(session)
    run = _run_with_plan(
        session, project,
        [
            {"kind": "poster", "format": "4:5", "tour_id": str(tour.id), "note": "net"},
            {"kind": "caption", "tour_id": str(tour.id)},
        ],
    )
    orchestrator.execute_run(session, run, storage=LocalStorage(tmp_path))
    session.refresh(run)

    assert run.status == "waiting_approval"
    execute_step = next(s for s in run.steps if s["step"] == "execute")
    results = execute_step["results"]
    assert any(r.get("design_id") and r.get("approval_id") for r in results)
    assert any(r.get("caption") for r in results)


def test_execute_skips_unsupported_kind(session: Session, tmp_path: Path) -> None:
    _, project, tour = _setup(session)
    run = _run_with_plan(
        session, project, [{"kind": "belirsiz", "format": "9:16", "tour_id": str(tour.id)}]
    )
    orchestrator.execute_run(session, run, storage=LocalStorage(tmp_path))
    session.refresh(run)

    execute_step = next(s for s in run.steps if s["step"] == "execute")
    assert execute_step["results"][0].get("skipped") is True
    assert run.status == "done"  # hiç onay üretilmedi


def test_execute_reel_produces_video(session: Session, tmp_path: Path, monkeypatch) -> None:
    from app.models.video import Video

    _, project, tour = _setup(session)

    def fake_render(db, project, tour, *, provider=None, generate_scenes=True):  # noqa: ANN001
        video = Video(project_id=project.id, title="Reel", aspect_ratio="9:16", status="ready")
        db.add(video)
        db.commit()
        db.refresh(video)
        return video

    monkeypatch.setattr(orchestrator, "_render_reel_video", fake_render)

    run = _run_with_plan(
        session, project, [{"kind": "reel", "format": "9:16", "tour_id": str(tour.id)}]
    )
    orchestrator.execute_run(session, run, storage=LocalStorage(tmp_path))
    session.refresh(run)

    execute_step = next(s for s in run.steps if s["step"] == "execute")
    result = execute_step["results"][0]
    assert result.get("video_id")
    assert result.get("approval_id")
    assert run.status == "waiting_approval"
