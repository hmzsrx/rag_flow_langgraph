"""Health and readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.api.deps import ContainerDep

router = APIRouter()


@router.get("/", include_in_schema=False)
def home() -> dict:
    return {"message": "Job Recommendation API is running"}


@router.get("/health", tags=["health"])
def health(container: ContainerDep) -> dict:
    return {
        "status": "ok",
        "version": container.settings.app_version,
    }


@router.get("/health/ready", tags=["health"])
def readiness(container: ContainerDep) -> JSONResponse:
    payload = container.readiness()
    status_code = 200 if payload["status"] == "ok" else 503
    return JSONResponse(status_code=status_code, content=payload)
