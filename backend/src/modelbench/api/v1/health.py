"""Health and readiness endpoints."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from modelbench.api.dependencies import SettingsDependency

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    """Response returned by the liveness endpoint."""

    status: Literal["healthy"] = "healthy"
    application: str
    version: str


class ReadinessResponse(BaseModel):
    """Response returned by the readiness endpoint."""

    status: Literal["ready"] = "ready"
    application: str
    version: str
    checks: dict[str, str]


@router.get("/health", response_model=HealthResponse, summary="Liveness check")
async def health(settings: SettingsDependency) -> HealthResponse:
    """Report that the API process is running."""

    return HealthResponse(application=settings.app_name, version=settings.app_version)


@router.get("/ready", response_model=ReadinessResponse, summary="Readiness check")
async def ready(settings: SettingsDependency) -> ReadinessResponse:
    """Report application readiness.

    Only the application process is checked in Phase 1. External dependencies
    such as PostgreSQL and Redis will be added when those integrations exist.
    """

    return ReadinessResponse(
        application=settings.app_name,
        version=settings.app_version,
        checks={"application": "ok"},
    )
