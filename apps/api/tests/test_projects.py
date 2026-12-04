"""Proje / Tur / Kampanya ve sürüm testleri."""

from fastapi.testclient import TestClient


def _create_project(client: TestClient, name: str = "Kapadokya Kampanyası") -> str:
    response = client.post(
        "/api/v1/projects",
        json={"name": name, "project_type": "campaign", "status": "active"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_project_crud_records_versions(client: TestClient) -> None:
    project_id = _create_project(client)

    # Oluşturmada 1 sürüm olmalı.
    versions = client.get(f"/api/v1/projects/{project_id}/versions").json()
    assert len(versions) == 1
    assert versions[0]["version_no"] == 1

    # Güncelleme yeni sürüm ekler.
    updated = client.patch(
        f"/api/v1/projects/{project_id}", json={"status": "archived"}
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "archived"

    versions = client.get(f"/api/v1/projects/{project_id}/versions").json()
    assert len(versions) == 2
    assert versions[0]["version_no"] == 2
    assert versions[0]["snapshot"]["status"] == "archived"


def test_project_not_found(client: TestClient) -> None:
    import uuid

    response = client.get(f"/api/v1/projects/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_project_invalid_type_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/projects", json={"name": "X", "project_type": "gecersiz"}
    )
    assert response.status_code == 422


def test_tour_full_flow_with_turkish(client: TestClient) -> None:
    project_id = _create_project(client)

    payload = {
        "name": "Kapadokya Balon Turu",
        "destination": "Nevşehir / Göreme",
        "start_date": "2026-06-01",
        "end_date": "2026-06-03",
        "duration_days": 3,
        "price": "14999.00",
        "currency": "TRY",
        "inclusions": ["Uçuş", "Konaklama", "Balon turu"],
        "itinerary": [{"day": 1, "title": "Göreme'ye varış"}],
    }
    created = client.post(f"/api/v1/projects/{project_id}/tours", json=payload)
    assert created.status_code == 201
    tour = created.json()
    tour_id = tour["id"]
    assert tour["destination"] == "Nevşehir / Göreme"
    assert tour["inclusions"] == ["Uçuş", "Konaklama", "Balon turu"]

    listed = client.get(f"/api/v1/projects/{project_id}/tours").json()
    assert len(listed) == 1

    versions = client.get(
        f"/api/v1/projects/{project_id}/tours/{tour_id}/versions"
    ).json()
    assert len(versions) == 1

    patched = client.patch(
        f"/api/v1/projects/{project_id}/tours/{tour_id}", json={"price": "15999.00"}
    )
    assert patched.status_code == 200
    assert patched.json()["price"] == "15999.00"


def test_campaign_flow(client: TestClient) -> None:
    project_id = _create_project(client)
    tour_id = client.post(
        f"/api/v1/projects/{project_id}/tours", json={"name": "Ege Turu"}
    ).json()["id"]

    created = client.post(
        f"/api/v1/projects/{project_id}/campaigns",
        json={"name": "Yaz Kampanyası", "tour_id": tour_id, "objective": "Satış"},
    )
    assert created.status_code == 201
    assert created.json()["tour_id"] == tour_id

    listed = client.get(f"/api/v1/projects/{project_id}/campaigns").json()
    assert len(listed) == 1


def test_delete_project_cascades_tours(client: TestClient) -> None:
    project_id = _create_project(client)
    client.post(f"/api/v1/projects/{project_id}/tours", json={"name": "Tur A"})

    deleted = client.delete(f"/api/v1/projects/{project_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/projects/{project_id}").status_code == 404


def test_tour_requires_existing_project(client: TestClient) -> None:
    import uuid

    response = client.post(
        f"/api/v1/projects/{uuid.uuid4()}/tours", json={"name": "Tur"}
    )
    assert response.status_code == 404
