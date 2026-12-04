"""Dashboard özet endpoint testleri."""

from fastapi.testclient import TestClient

from _helpers import make_png


def test_dashboard_summary_empty(client: TestClient) -> None:
    response = client.get("/api/v1/dashboard/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["counts"]["projects"] == 0
    assert body["counts"]["media_files"] == 0
    assert body["recent_projects"] == []


def test_dashboard_summary_reflects_real_data(client: TestClient) -> None:
    # Marka + proje + tur + kampanya + medya oluştur.
    brand_id = client.post("/api/v1/brands", json={"name": "Marka"}).json()["id"]
    project_id = client.post(
        "/api/v1/projects",
        json={"name": "Proje", "project_type": "campaign", "status": "active"},
    ).json()["id"]
    client.post(f"/api/v1/projects/{project_id}/tours", json={"name": "Tur"})
    client.post(
        f"/api/v1/projects/{project_id}/campaigns",
        json={"name": "Kampanya", "status": "generating"},
    )
    client.post(
        "/api/v1/media/upload",
        files={"file": ("a.png", make_png(), "image/png")},
    )

    body = client.get("/api/v1/dashboard/summary").json()
    counts = body["counts"]
    assert counts["brands"] == 1
    assert counts["projects"] == 1
    assert counts["active_projects"] == 1
    assert counts["tours"] == 1
    assert counts["campaigns"] == 1
    assert counts["active_campaigns"] == 1
    assert counts["media_files"] == 1
    assert counts["images"] == 1
    assert len(body["recent_projects"]) == 1
    assert len(body["recent_media"]) == 1
