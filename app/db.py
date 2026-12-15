"""SQLite storage for job applications. Only the standard library is used here."""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

STATUSES = ("applied", "screening", "interview", "offer", "rejected")
DEFAULT_DB_PATH = "jobs.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company TEXT NOT NULL,
    role TEXT NOT NULL,
    status TEXT NOT NULL,
    applied_on TEXT NOT NULL,
    job_url TEXT,
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""

# Fields a client may change with PATCH.
UPDATABLE = ("company", "role", "status", "applied_on", "job_url", "notes")


def now_iso():
    """Current UTC time as an ISO 8601 string, for example 2026-01-15T09:30:00+00:00."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    """A small SQLite store. Every method opens and closes its own connection."""

    def __init__(self, path=None):
        self.path = str(path or os.environ.get("JOBS_DB") or DEFAULT_DB_PATH)
        with self._connect() as conn:
            conn.execute(SCHEMA)

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            with conn:  # commit on success, roll back on error
                yield conn
        finally:
            conn.close()

    def create(self, data):
        timestamp = now_iso()
        values = {
            "company": data["company"],
            "role": data["role"],
            "status": data.get("status", "applied"),
            "applied_on": data["applied_on"],
            "job_url": data.get("job_url"),
            "notes": data.get("notes"),
            "created_at": timestamp,
            "updated_at": timestamp,
        }
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO applications"
                " (company, role, status, applied_on, job_url, notes, created_at, updated_at)"
                " VALUES (:company, :role, :status, :applied_on, :job_url, :notes,"
                " :created_at, :updated_at)",
                values,
            )
            new_id = cursor.lastrowid
        return self.get(new_id)

    def get(self, application_id):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM applications WHERE id = ?", (application_id,)
            ).fetchone()
        return dict(row) if row is not None else None

    def list(self, status=None, limit=20, offset=0):
        """Return (items, total). Newest application date first."""
        where = " WHERE status = ?" if status else ""
        params = (status,) if status else ()
        with self._connect() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) FROM applications{where}", params
            ).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM applications{where}"
                " ORDER BY applied_on DESC, id DESC LIMIT ? OFFSET ?",
                (*params, limit, offset),
            ).fetchall()
        return [dict(row) for row in rows], total

    def update(self, application_id, changes):
        """Change some fields. Return the updated row, or None if the id is unknown."""
        if self.get(application_id) is None:
            return None
        fields = {name: changes[name] for name in UPDATABLE if name in changes}
        if fields:
            fields["updated_at"] = now_iso()
            assignments = ", ".join(f"{name} = :{name}" for name in fields)
            fields["id"] = application_id
            with self._connect() as conn:
                conn.execute(
                    f"UPDATE applications SET {assignments} WHERE id = :id", fields
                )
        return self.get(application_id)

    def delete(self, application_id):
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM applications WHERE id = ?", (application_id,)
            )
        return cursor.rowcount > 0

    def stats(self):
        """Count applications per status. Every status is present, even when it is 0."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS count FROM applications GROUP BY status"
            ).fetchall()
        by_status = {status: 0 for status in STATUSES}
        for row in rows:
            by_status[row["status"]] = row["count"]
        return {"total": sum(by_status.values()), "by_status": by_status}
