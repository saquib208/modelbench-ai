"""Health and readiness endpoints."""

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from modelbench.config import Settings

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


def _get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


@router.get("/health", response_model=HealthResponse, summary="Liveness check")
async def health(request: Request) -> HealthResponse:
    """Report that the API process is running."""

    settings = _get_settings(request)
    return HealthResponse(application=settings.app_name, version=settings.app_version)


@router.get("/ready", response_model=ReadinessResponse, summary="Readiness check")
async def ready(request: Request) -> ReadinessResponse:
    """Report application readiness.

    Only the application process is checked in Phase 1. External dependencies
    such as PostgreSQL and Redis will be added when those integrations exist.
    """

    settings = _get_settings(request)
    return ReadinessResponse(
        application=settings.app_name,
        version=settings.app_version,
        checks={"application": "ok"},
    )
