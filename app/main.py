"""Job Tracker API: a small REST API to track job applications."""

from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi import status as http_status

from .db import Database
from .models import (
    Application,
    ApplicationCreate,
    ApplicationList,
    ApplicationUpdate,
    Status,
    StatusCounts,
)

DESCRIPTION = (
    "Track the jobs you apply to. Add an application, move it through the stages "
    "(applied, screening, interview, offer, rejected), and see your counts on /stats."
)

ENDPOINTS = [
    "GET /health",
    "GET /applications",
    "POST /applications",
    "GET /applications/{id}",
    "PATCH /applications/{id}",
    "DELETE /applications/{id}",
    "GET /stats",
]


def _not_found(application_id):
    return HTTPException(status_code=404, detail=f"Application {application_id} not found")


def create_app(db_path=None):
    """Build the app with its own database. Tests pass a temporary file here."""
    app = FastAPI(title="Job Tracker API", version="1.0.0", description=DESCRIPTION)
    app.state.db = Database(db_path)

    @app.get("/", tags=["meta"])
    def home():
        return {
            "name": "Job Tracker API",
            "docs": "/docs",
            "endpoints": ENDPOINTS,
        }

    @app.get("/health", tags=["meta"])
    def health():
        return {"status": "ok"}

    @app.post(
        "/applications",
        response_model=Application,
        status_code=http_status.HTTP_201_CREATED,
        tags=["applications"],
    )
    def create_application(payload: ApplicationCreate):
        return app.state.db.create(payload.model_dump(mode="json"))

    @app.get("/applications", response_model=ApplicationList, tags=["applications"])
    def list_applications(
        status: Optional[Status] = Query(
            default=None, description="Only show applications with this status"
        ),
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ):
        items, total = app.state.db.list(status=status, limit=limit, offset=offset)
        return {"items": items, "total": total, "limit": limit, "offset": offset}

    @app.get("/applications/{application_id}", response_model=Application, tags=["applications"])
    def get_application(application_id: int):
        item = app.state.db.get(application_id)
        if item is None:
            raise _not_found(application_id)
        return item

    @app.patch("/applications/{application_id}", response_model=Application, tags=["applications"])
    def update_application(application_id: int, payload: ApplicationUpdate):
        changes = payload.model_dump(mode="json", exclude_unset=True)
        if not changes:
            raise HTTPException(status_code=422, detail="Send at least one field to change.")
        item = app.state.db.update(application_id, changes)
        if item is None:
            raise _not_found(application_id)
        return item

    @app.delete(
        "/applications/{application_id}",
        status_code=http_status.HTTP_204_NO_CONTENT,
        tags=["applications"],
    )
    def delete_application(application_id: int):
        if not app.state.db.delete(application_id):
            raise _not_found(application_id)
        return Response(status_code=http_status.HTTP_204_NO_CONTENT)

    @app.get("/stats", response_model=StatusCounts, tags=["applications"])
    def stats():
        return app.state.db.stats()

    return app


app = create_app()
