from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(tmp_path):
    app = create_app(tmp_path / "test.db")
    with TestClient(app) as test_client:
        yield test_client


def create(client, **overrides):
    payload = {"company": "Acme", "role": "Backend Engineer"}
    payload.update(overrides)
    return client.post("/applications", json=payload)


def test_home_lists_docs_and_endpoints(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Job Tracker API"
    assert body["docs"] == "/docs"
    assert "POST /applications" in body["endpoints"]


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_create_application_returns_201_and_all_fields(client):
    response = create(client, notes="Referred by Ana", job_url="https://acme.example/jobs/1")
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["company"] == "Acme"
    assert body["role"] == "Backend Engineer"
    assert body["status"] == "applied"
    assert body["applied_on"] == date.today().isoformat()
    assert body["job_url"] == "https://acme.example/jobs/1"
    assert body["notes"] == "Referred by Ana"
    assert body["created_at"] == body["updated_at"]


def test_create_application_trims_spaces(client):
    body = create(client, company="  Acme  ", role="  Data Analyst ").json()
    assert body["company"] == "Acme"
    assert body["role"] == "Data Analyst"


def test_create_application_needs_company(client):
    assert create(client, company=None).status_code == 422
    response = client.post("/applications", json={"role": "Backend Engineer"})
    assert response.status_code == 422


def test_create_application_rejects_blank_company(client):
    assert create(client, company="   ").status_code == 422


def test_create_application_rejects_unknown_status(client):
    response = create(client, status="hired")
    assert response.status_code == 422


def test_create_application_rejects_future_date(client):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    response = create(client, applied_on=tomorrow)
    assert response.status_code == 422
    assert "future" in response.text


def test_create_application_rejects_bad_url(client):
    assert create(client, job_url="acme.example/jobs/1").status_code == 422


def test_create_application_rejects_unknown_field(client):
    response = create(client, salary="lots")
    assert response.status_code == 422


def test_list_returns_newest_application_first(client):
    create(client, company="Old", applied_on="2025-01-10")
    create(client, company="New", applied_on="2025-03-20")
    create(client, company="Middle", applied_on="2025-02-15")
    body = client.get("/applications").json()
    assert [item["company"] for item in body["items"]] == ["New", "Middle", "Old"]
    assert body["total"] == 3
    assert body["limit"] == 20
    assert body["offset"] == 0


def test_list_filters_by_status(client):
    create(client, company="One", status="applied")
    create(client, company="Two", status="interview")
    create(client, company="Three", status="interview")
    body = client.get("/applications", params={"status": "interview"}).json()
    assert body["total"] == 2
    assert {item["company"] for item in body["items"]} == {"Two", "Three"}


def test_list_paginates(client):
    for number in range(3):
        create(client, company=f"Company {number}", applied_on=f"2025-01-0{number + 1}")
    first = client.get("/applications", params={"limit": 2, "offset": 0}).json()
    second = client.get("/applications", params={"limit": 2, "offset": 2}).json()
    assert [item["company"] for item in first["items"]] == ["Company 2", "Company 1"]
    assert [item["company"] for item in second["items"]] == ["Company 0"]
    assert second["total"] == 3


def test_list_rejects_bad_query_values(client):
    assert client.get("/applications", params={"limit": 0}).status_code == 422
    assert client.get("/applications", params={"limit": 101}).status_code == 422
    assert client.get("/applications", params={"offset": -1}).status_code == 422
    assert client.get("/applications", params={"status": "hired"}).status_code == 422


def test_get_one_application(client):
    created = create(client).json()
    response = client.get(f"/applications/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_get_unknown_application_returns_404(client):
    response = client.get("/applications/99")
    assert response.status_code == 404
    assert response.json() == {"detail": "Application 99 not found"}


def test_patch_changes_only_the_given_fields(client):
    created = create(client, notes="First version").json()
    response = client.patch(f"/applications/{created['id']}", json={"status": "interview"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "interview"
    assert body["notes"] == "First version"
    assert body["company"] == "Acme"
    assert body["updated_at"] >= created["updated_at"]


def test_patch_can_clear_optional_fields(client):
    created = create(client, notes="Remove me").json()
    body = client.patch(f"/applications/{created['id']}", json={"notes": None}).json()
    assert body["notes"] is None
    assert body["status"] == "applied"


def test_patch_rejects_bad_values(client):
    created = create(client).json()
    url = f"/applications/{created['id']}"
    assert client.patch(url, json={}).status_code == 422
    assert client.patch(url, json={"company": None}).status_code == 422
    assert client.patch(url, json={"status": "hired"}).status_code == 422
    assert client.patch(url, json={"job_url": "not-a-url"}).status_code == 422
    assert client.patch(url, json={"boss": "Ana"}).status_code == 422


def test_patch_unknown_application_returns_404(client):
    response = client.patch("/applications/99", json={"status": "interview"})
    assert response.status_code == 404


def test_delete_removes_the_application(client):
    created = create(client).json()
    assert client.delete(f"/applications/{created['id']}").status_code == 204
    assert client.get(f"/applications/{created['id']}").status_code == 404
    assert client.get("/applications").json()["total"] == 0


def test_delete_unknown_application_returns_404(client):
    assert client.delete("/applications/99").status_code == 404


def test_stats_counts_each_status(client):
    create(client, status="applied")
    create(client, status="interview")
    create(client, status="interview")
    create(client, status="rejected")
    assert client.get("/stats").json() == {
        "total": 4,
        "by_status": {
            "applied": 1,
            "screening": 0,
            "interview": 2,
            "offer": 0,
            "rejected": 1,
        },
    }


def test_stats_is_empty_without_applications(client):
    body = client.get("/stats").json()
    assert body["total"] == 0
    assert body["by_status"] == {
        "applied": 0,
        "screening": 0,
        "interview": 0,
        "offer": 0,
        "rejected": 0,
    }
