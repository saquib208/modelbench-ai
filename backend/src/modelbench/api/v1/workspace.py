"""Workspace settings, API key and audit log API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from modelbench.api.dependencies import DatabaseDependency, SettingsDependency
from modelbench.core.auth import require_permission
from modelbench.workspace import service
from modelbench.workspace.schemas import ApiKeyCreateRequest, SettingsPatchRequest

router = APIRouter(tags=["workspace"])
summary_router = APIRouter(
    prefix="/workspace",
    tags=["workspace"],
    dependencies=[Depends(require_permission("workspace:read"))],
)
settings_router = APIRouter(
    prefix="/settings",
    tags=["workspace"],
    dependencies=[Depends(require_permission("settings:read"))],
)
api_keys_router = APIRouter(
    prefix="/api-keys",
    tags=["workspace"],
    dependencies=[Depends(require_permission("api_keys:read"))],
)
audit_logs_router = APIRouter(
    prefix="/audit-logs",
    tags=["workspace"],
    dependencies=[Depends(require_permission("audit:read"))],
)


@summary_router.get("/summary", summary="Get a lightweight workspace summary")
async def get_workspace_summary(
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, str]:
    del settings
    async with database.session() as session:
        name = await service.get_workspace_summary_name(
            session, str(service.SECTIONS["general"]["workspace_name"])
        )
    return {"workspace_name": name}


@settings_router.get("", summary="Get workspace settings")
async def get_settings(
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.get_workspace_settings(session, settings)


@settings_router.patch(
    "",
    summary="Update workspace settings",
    dependencies=[Depends(require_permission("settings:write"))],
)
async def update_settings(
    payload: SettingsPatchRequest,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.update_workspace_settings(session, payload, settings)


@api_keys_router.get("", summary="List API keys")
async def list_api_keys(database: DatabaseDependency) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await service.list_api_keys(session)


@api_keys_router.post(
    "",
    status_code=201,
    summary="Create an API key",
    dependencies=[Depends(require_permission("api_keys:write"))],
)
async def create_api_key(
    payload: ApiKeyCreateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.create_api_key(session, payload)


@api_keys_router.post(
    "/{identifier}/revoke",
    summary="Revoke an API key",
    dependencies=[Depends(require_permission("api_keys:write"))],
)
@api_keys_router.delete(
    "/{identifier}",
    summary="Revoke an API key",
    dependencies=[Depends(require_permission("api_keys:write"))],
)
async def revoke_api_key(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.revoke_api_key(session, identifier)


@audit_logs_router.get("", summary="List audit log entries")
async def list_audit_logs(
    database: DatabaseDependency,
    action: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await service.list_audit_logs(session, action=action, search=search, limit=limit)
