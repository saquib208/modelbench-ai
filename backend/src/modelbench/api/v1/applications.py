"""Application integrations and trace ingestion API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from modelbench.api.dependencies import DatabaseDependency, SettingsDependency
from modelbench.core.auth import require_permission
from modelbench.integrations import service
from modelbench.integrations.schemas import (
    ApplicationCreateRequest,
    ApplicationTestRunRequest,
    ApplicationUpdateRequest,
    TraceBatchRequest,
    TraceCreateRequest,
)

router = APIRouter(
    prefix="/applications",
    tags=["applications"],
    dependencies=[Depends(require_permission("applications:read"))],
)
traces_router = APIRouter(
    prefix="/traces",
    tags=["applications"],
    dependencies=[Depends(require_permission("applications:read"))],
)


@router.get("", summary="List application integrations")
async def list_applications(
    database: DatabaseDependency,
    search: str | None = Query(default=None),
    integration_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await service.list_applications(
            session,
            search=search,
            integration_type=integration_type,
            status=status,
        )


@router.post(
    "",
    status_code=201,
    summary="Register an application integration",
    dependencies=[Depends(require_permission("applications:write"))],
)
async def create_application(
    payload: ApplicationCreateRequest,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.create_application(session, payload, settings)


@router.get("/{identifier}", summary="Get application integration details")
async def get_application(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.get_application(session, identifier)


@router.patch(
    "/{identifier}",
    summary="Update an application integration",
    dependencies=[Depends(require_permission("applications:write"))],
)
async def update_application(
    identifier: str,
    payload: ApplicationUpdateRequest,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.update_application(session, identifier, payload, settings)


@router.delete(
    "/{identifier}",
    summary="Delete an application integration",
    dependencies=[Depends(require_permission("applications:write"))],
)
async def delete_application(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        await service.delete_application(session, identifier)
    return {"id": identifier, "deleted": True}


@router.post(
    "/{identifier}/test-connection",
    summary="Test application connectivity",
    dependencies=[Depends(require_permission("applications:write"))],
)
async def test_connection(
    identifier: str,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.run_test_connection(session, identifier, settings)


@router.post(
    "/{identifier}/test-run",
    summary="Execute a sample request against an application",
    dependencies=[Depends(require_permission("applications:write"))],
)
async def test_run(
    identifier: str,
    database: DatabaseDependency,
    settings: SettingsDependency,
    payload: ApplicationTestRunRequest | None = None,  # noqa: PT028
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.test_run_application(
            session,
            identifier,
            payload or ApplicationTestRunRequest(),
            settings,
        )


@router.get("/{identifier}/stats", summary="Get application trace and health statistics")
async def application_stats(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.application_stats(session, identifier)


@router.get("/{identifier}/traces", summary="List ingested application traces")
async def list_traces(
    identifier: str,
    database: DatabaseDependency,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict[str, Any]]:
    async with database.session() as session:
        application = await service.find_application(session, identifier)
        return await service.list_traces(session, application.id, limit=limit)


@router.post(
    "/{identifier}/traces",
    status_code=201,
    summary="Ingest a redacted trace",
    dependencies=[Depends(require_permission("applications:write"))],
)
async def ingest_trace(
    identifier: str,
    payload: TraceCreateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.ingest_trace(session, identifier, payload)


@router.post(
    "/{identifier}/traces/batch",
    status_code=201,
    summary="Batch ingest traces",
    dependencies=[Depends(require_permission("applications:write"))],
)
async def ingest_trace_batch(
    identifier: str,
    payload: TraceBatchRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        results = [
            await service.ingest_trace(session, identifier, trace) for trace in payload.traces
        ]
    return {
        "ingested": len([item for item in results if not item.get("duplicate")]),
        "duplicates": len([item for item in results if item.get("duplicate")]),
        "traces": results,
    }


@traces_router.get("/{trace_identifier}", summary="Get a trace by ID or trace code")
async def get_trace(trace_identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.get_trace(session, trace_identifier)
