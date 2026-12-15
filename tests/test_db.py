from fastapi.testclient import TestClient

from app.db import Database
from app.main import create_app


def test_data_survives_a_restart(tmp_path):
    """A new app on the same database file still sees the saved applications."""
    db_path = tmp_path / "jobs.db"
    first = TestClient(create_app(db_path))
    created = first.post("/applications", json={"company": "Acme", "role": "Backend Engineer"})
    assert created.status_code == 201

    second = TestClient(create_app(db_path))
    body = second.get("/applications").json()
    assert body["total"] == 1
    assert body["items"][0]["company"] == "Acme"


def test_database_path_comes_from_the_jobs_db_variable(tmp_path, monkeypatch):
    db_path = tmp_path / "from-env.db"
    monkeypatch.setenv("JOBS_DB", str(db_path))
    database = Database()
    assert database.path == str(db_path)
    assert db_path.exists()


def test_two_databases_do_not_share_rows(tmp_path):
    first = Database(tmp_path / "one.db")
    second = Database(tmp_path / "two.db")
    first.create({"company": "Acme", "role": "Backend Engineer", "applied_on": "2025-01-15"})
    assert len(first.list()[0]) == 1
    assert second.list() == ([], 0)


def test_update_returns_none_for_unknown_id(tmp_path):
    database = Database(tmp_path / "jobs.db")
    assert database.update(42, {"status": "interview"}) is None
