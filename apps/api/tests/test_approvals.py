"""Onay akışı testleri."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _create_design(client: TestClient) -> str:
    client.post("/api/v1/templates/seed")
    template_id = client.get("/api/v1/templates").json()[0]["id"]
    project_id = client.post(
        "/api/v1/projects", json={"name": "P", "project_type": "single"}
    ).json()["id"]
    design = client.post(
        f"/api/v1/projects/{project_id}/designs/render",
        json={"template_id": template_id},
    ).json()
    return design["id"]


def test_submit_and_approve_design(client: TestClient) -> None:
    design_id = _create_design(client)

    submitted = client.post(
        "/api/v1/approvals", json={"subject_type": "design", "subject_id": design_id}
    )
    assert submitted.status_code == 201
    approval = submitted.json()
    assert approval["status"] == "pending"
    assert approval["subject_label"]

    # Tasarım durumu "review" olmalı.
    assert client.get(f"/api/v1/designs/{design_id}").json()["status"] == "review"

    decided = client.post(
        f"/api/v1/approvals/{approval['id']}/approve",
        json={"reviewer": "Kreatif Direktör", "comment": "Onaylandı"},
    )
    assert decided.status_code == 200
    assert decided.json()["status"] == "approved"
    assert decided.json()["decided_at"]

    # Tasarım durumu "approved" olmalı (yayın kapısı açıldı).
    assert client.get(f"/api/v1/designs/{design_id}").json()["status"] == "approved"


def test_reject_design(client: TestClient) -> None:
    design_id = _create_design(client)
    approval = client.post(
        "/api/v1/approvals", json={"subject_type": "design", "subject_id": design_id}
    ).json()

    rejected = client.post(
        f"/api/v1/approvals/{approval['id']}/reject",
        json={"comment": "Başlık düzeltilmeli"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert client.get(f"/api/v1/designs/{design_id}").json()["status"] == "rejected"


def test_list_pending_approvals(client: TestClient) -> None:
    design_id = _create_design(client)
    client.post(
        "/api/v1/approvals", json={"subject_type": "design", "subject_id": design_id}
    )
    listing = client.get("/api/v1/approvals", params={"status": "pending"}).json()
    assert len(listing) == 1
    assert listing[0]["subject_type"] == "design"


def test_invalid_subject_type_rejected(client: TestClient) -> None:
    import uuid

    response = client.post(
        "/api/v1/approvals",
        json={"subject_type": "gecersiz", "subject_id": str(uuid.uuid4())},
    )
    assert response.status_code == 422
