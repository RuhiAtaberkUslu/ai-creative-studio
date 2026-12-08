"""Faz B / B2 — sohbetten aksiyon testleri (onay/revizyon/istek/plan düzenleme)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.agent import orchestrator, tools_registry
from app.models.agent import AgentRun
from app.models.design import Design
from app.services import approval as approval_service
from app.services import request as request_service


def _design_approval(session: Session, project, media_file):
    design = Design(
        project_id=project.id, media_file_id=media_file.id, kind="post", status="draft"
    )
    session.add(design)
    session.commit()
    return approval_service.submit_for_approval(
        session, subject_type="design", subject_id=design.id
    )


def test_approve_contents_tool(session: Session, project, media_file) -> None:
    approval = _design_approval(session, project, media_file)
    assert approval.state == "in_review"

    result = tools_registry.execute(
        session, project.id, "approve_contents", {"approval_ids": [str(approval.id)]}
    )
    assert result["data"]["approved"] == 1
    session.refresh(approval)
    assert approval.state == "approved"


def test_reject_and_revision_tools(session: Session, project, media_file) -> None:
    a1 = _design_approval(session, project, media_file)
    tools_registry.execute(
        session, project.id, "reject_content", {"approval_id": str(a1.id), "reason": "sezon dışı"}
    )
    session.refresh(a1)
    assert a1.state == "changes_requested"

    a2 = _design_approval(session, project, media_file)
    tools_registry.execute(
        session, project.id, "request_revision",
        {"approval_id": str(a2.id), "note": "logo biraz daha büyük olsun"},
    )
    session.refresh(a2)
    assert a2.state == "changes_requested"


def test_open_and_list_requests(session: Session, project) -> None:
    tools_registry.execute(
        session, project.id, "open_request",
        {"kind": "image", "description": "Kars için tek kare kış görseli"},
    )
    result = tools_registry.execute(session, project.id, "list_requests", {})
    assert len(result["data"]["items"]) == 1
    assert result["card"]["type"] == "requests"

    direct = request_service.list_requests(session, project_id=project.id)
    assert len(direct) == 1


def test_remove_plan_task(session: Session, project) -> None:
    run = AgentRun(
        project_id=project.id, goal="x", trigger="manual", status="planned",
        plan={"tasks": [{"kind": "poster"}, {"kind": "story"}, {"kind": "reel"}]},
        steps=[], budget={},
    )
    session.add(run)
    session.commit()

    tools_registry.execute(
        session, project.id, "remove_plan_task", {"run_id": str(run.id), "index": 2}
    )
    session.refresh(run)
    kinds = [t["kind"] for t in run.plan["tasks"]]
    assert kinds == ["poster", "reel"]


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
