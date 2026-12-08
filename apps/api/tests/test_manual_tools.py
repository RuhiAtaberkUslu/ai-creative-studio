"""Manuel işlemler testleri: toplu onay, istek API, üretim, takvim taşıma."""

from __future__ import annotations

import datetime as _dt

from sqlalchemy.orm import Session

from app.models.design import Design
from app.services import approval as approval_service
from app.services import produce as produce_service
from app.services import templates as template_service


def _design_approval(session: Session, project, media_file):
    design = Design(
        project_id=project.id, media_file_id=media_file.id, kind="post", status="draft"
    )
    session.add(design)
    session.commit()
    return approval_service.submit_for_approval(
        session, subject_type="design", subject_id=design.id
    )


def test_bulk_approve_api(client, project, media_file, session) -> None:
    a1 = _design_approval(session, project, media_file)
    a2 = _design_approval(session, project, media_file)
    r = client.post(
        "/api/v1/approvals/bulk-approve",
        json={"approval_ids": [str(a1.id), str(a2.id)]},
    )
    assert r.status_code == 200
    assert r.json()["approved"] == 2


def test_requests_api(client, project) -> None:
    r = client.post(
        "/api/v1/requests",
        json={"project_id": str(project.id), "kind": "change",
              "title": "Renk değişikliği", "description": "mavi yerine kırmızı"},
    )
    assert r.status_code == 201
    rid = r.json()["id"]
    r2 = client.get(f"/api/v1/requests?project_id={project.id}")
    assert any(x["id"] == rid for x in r2.json())
    r3 = client.patch(f"/api/v1/requests/{rid}", json={"status": "done"})
    assert r3.json()["status"] == "done"


def test_produce_with_hero(session: Session, project, media_file, monkeypatch) -> None:
    import app.services.produce as produce_mod
    from app.models.media import MediaFile
    from app.services import media as media_service
    from app.storage.local import LocalStorage
    from pathlib import Path

    template_service.ensure_default_templates(session)
    storage = LocalStorage(Path("/tmp/acs_produce_test"))
    monkeypatch.setattr(produce_mod, "get_storage", lambda: storage)

    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (200, 60, 60)).save(buf, format="PNG")
    record, _ = media_service.save_upload(
        session, storage, data=buf.getvalue(), filename="hero.png",
        content_type="image/png", origin="ai_generated", project_id=project.id,
    )

    class _StubImgJob:
        def __init__(self) -> None:
            self.id = record.id
            self.result = {"media_ids": [str(record.id)]}
            self.stage = None
            self.status = "succeeded"

    import app.services.produce as produce_mod
    monkeypatch.setattr(
        produce_mod, "imagegen",
        type(
            "S",
            (),
            {
                "create_image_job": staticmethod(lambda *a, **k: _StubImgJob()),
                "run_image_job": staticmethod(lambda *a, **k: None),
            },
        ),
    )

    result = produce_service.produce(
        session, project_id=project.id,
        extra_prompt="kış atmosferi, sıcak tonlar", generate_hero=True,
    )
    assert result["design_id"]
    assert result["hero_media_id"] == record.id
    assert result["approval_id"]


def test_calendar_move_api(client, project) -> None:
    day = _dt.date(2026, 12, 20).isoformat()
    r = client.post(
        "/api/v1/calendar",
        json={"project_id": str(project.id), "kind": "story", "scheduled_for": day},
    )
    assert r.status_code == 201
    item = r.json()

    r2 = client.patch(
        f"/api/v1/calendar/{item['id']}",
        json={"scheduled_for": _dt.date(2026, 12, 22).isoformat()},
    )
    assert r2.status_code == 200
    assert r2.json()["scheduled_for"] == _dt.date(2026, 12, 22).isoformat()

    r3 = client.delete(f"/api/v1/calendar/{item['id']}")
    assert r3.status_code == 204


def test_calendar_drop_design(client, project, media_file, session) -> None:
    design = Design(
        project_id=project.id, media_file_id=media_file.id, kind="post", status="approved"
    )
    session.add(design)
    session.commit()
    r = client.post(
        "/api/v1/calendar",
        json={
            "project_id": str(project.id), "kind": "poster",
            "scheduled_for": _dt.date(2026, 12, 25).isoformat(),
            "design_id": str(design.id),
        },
    )
    assert r.status_code == 201
    assert r.json()["design_id"] == str(design.id)
