"""Health and readiness endpoints."""

from typing import Literal

import structlog
from fastapi import APIRouter, Response
from pydantic import BaseModel

from modelbench.api.dependencies import DatabaseDependency, SettingsDependency

logger = structlog.get_logger(__name__)

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    """Response returned by the liveness endpoint."""

    status: Literal["healthy"] = "healthy"
    application: str
    version: str


class ReadinessResponse(BaseModel):
    """Response returned by the readiness endpoint."""

    status: Literal["ready", "not_ready"]
    application: str
    version: str
    checks: dict[str, str]


@router.get("/health", response_model=HealthResponse, summary="Liveness check")
async def health(settings: SettingsDependency) -> HealthResponse:
    """Report that the API process is running."""

    return HealthResponse(application=settings.app_name, version=settings.app_version)


@router.get("/ready", response_model=ReadinessResponse, summary="Readiness check")
async def ready(
    settings: SettingsDependency,
    database: DatabaseDependency,
    response: Response,
) -> ReadinessResponse:
    """Report application and database readiness.

    Returns HTTP 503 with ``status: not_ready`` when the database cannot be
    reached so orchestrators and load balancers stop routing traffic.
    """

    try:
        await database.check_schema()
    except Exception:
        logger.warning("readiness_check_failed", dependency="database", exc_info=True)
        response.status_code = 503
        return ReadinessResponse(
            status="not_ready",
            application=settings.app_name,
            version=settings.app_version,
            checks={"application": "ok", "database": "unavailable_or_unmigrated"},
        )

    return ReadinessResponse(
        status="ready",
        application=settings.app_name,
        version=settings.app_version,
        checks={"application": "ok", "database": "ok", "migrations": "ok"},
    )
