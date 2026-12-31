"""Model registry API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from modelbench.api.dependencies import DatabaseDependency, SettingsDependency
from modelbench.core.auth import require_permission
from modelbench.registry import service
from modelbench.registry.schemas import (
    ConnectionTestRequest,
    ModelCreateRequest,
    ModelUpdateRequest,
)


class PromptTestRequest(BaseModel):
    prompt: str = Field(default="Say hello in one short sentence.", min_length=1, max_length=4000)


router = APIRouter(
    prefix="/models",
    tags=["models"],
    dependencies=[Depends(require_permission("models:read"))],
)
providers_router = APIRouter(
    prefix="/providers",
    tags=["models"],
    dependencies=[Depends(require_permission("models:read"))],
)


@providers_router.get("", summary="List supported model providers")
async def list_providers(settings: SettingsDependency) -> list[dict[str, Any]]:
    return service.provider_catalog(settings)


@router.get("", summary="List registered models")
async def list_models(
    database: DatabaseDependency,
    provider: str | None = Query(default=None),
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await service.list_models(
            session,
            provider_type=provider,
            status=status,
            search=search,
        )


@router.post(
    "",
    status_code=201,
    summary="Register a model target",
    dependencies=[Depends(require_permission("models:write"))],
)
async def create_model(
    payload: ModelCreateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.create_model(session, payload)


@router.get("/{identifier}", summary="Get model details")
async def get_model(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        model = await service.find_model(session, identifier)
        return service.model_to_dict(model)


@router.patch(
    "/{identifier}",
    summary="Update a registered model",
    dependencies=[Depends(require_permission("models:write"))],
)
async def update_model(
    identifier: str,
    payload: ModelUpdateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.update_model(session, identifier, payload)


@router.delete(
    "/{identifier}",
    summary="Deactivate or delete a model",
    dependencies=[Depends(require_permission("models:write"))],
)
async def delete_model(
    identifier: str,
    database: DatabaseDependency,
    hard: bool = Query(default=False),
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.delete_model(session, identifier, hard=hard)


@router.post(
    "/{identifier}/test-connection",
    summary="Test model provider connectivity",
    dependencies=[Depends(require_permission("models:write"))],
)
async def test_connection(
    identifier: str,
    database: DatabaseDependency,
    settings: SettingsDependency,
    payload: ConnectionTestRequest | None = None,  # noqa: PT028
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.check_connection(session, identifier, settings, overrides=payload)


@router.post(
    "/{identifier}/test-prompt",
    summary="Run a one-off prompt against a model",
    dependencies=[Depends(require_permission("models:write"))],
)
async def test_prompt(
    identifier: str,
    payload: PromptTestRequest,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.test_prompt(session, identifier, payload.prompt, settings)
