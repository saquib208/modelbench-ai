"""Test suite API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from modelbench.api.dependencies import DatabaseDependency
from modelbench.core.auth import require_permission
from modelbench.suites import service
from modelbench.suites.schemas import (
    SuiteCreateRequest,
    SuiteDuplicateRequest,
    SuiteUpdateRequest,
)

router = APIRouter(
    prefix="/test-suites",
    tags=["test-suites"],
    dependencies=[Depends(require_permission("suites:read"))],
)


@router.get("", summary="List built-in templates and custom test suites")
async def list_suites(
    database: DatabaseDependency,
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    status: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await service.list_suites(session, category=category, search=search, status=status)


@router.post(
    "",
    status_code=201,
    summary="Create a custom test suite",
    dependencies=[Depends(require_permission("suites:write"))],
)
async def create_suite(
    payload: SuiteCreateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.create_suite(session, payload)


@router.get("/recommendations", summary="Recommend suites for a dataset version")
async def recommend_suites(
    database: DatabaseDependency,
    dataset_version_id: str = Query(...),
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.recommend_suites_for_dataset(session, dataset_version_id)


@router.get("/{identifier}", summary="Get a test suite")
async def get_suite(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.find_suite(session, identifier)


@router.patch(
    "/{identifier}",
    summary="Update a custom test suite",
    dependencies=[Depends(require_permission("suites:write"))],
)
async def update_suite(
    identifier: str,
    payload: SuiteUpdateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.update_suite(session, identifier, payload)


@router.delete(
    "/{identifier}",
    summary="Delete a custom test suite",
    dependencies=[Depends(require_permission("suites:write"))],
)
async def delete_suite(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        await service.delete_suite(session, identifier)
    return {"id": identifier, "deleted": True}


@router.post(
    "/{identifier}/duplicate",
    status_code=201,
    summary="Clone a test suite",
    dependencies=[Depends(require_permission("suites:write"))],
)
async def duplicate_suite(
    identifier: str,
    database: DatabaseDependency,
    payload: SuiteDuplicateRequest | None = None,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.duplicate_suite(
            session,
            identifier,
            payload or SuiteDuplicateRequest(),
        )


@router.get("/{identifier}/versions", summary="List immutable suite versions")
async def list_suite_versions(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.list_suite_versions(session, identifier)
