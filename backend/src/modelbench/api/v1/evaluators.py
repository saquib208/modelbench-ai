"""Evaluator management API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from modelbench.api.dependencies import DatabaseDependency
from modelbench.core.auth import require_permission
from modelbench.evaluators import service
from modelbench.evaluators.schemas_api import EvaluatorPreviewRequest, EvaluatorUpdateRequest

router = APIRouter(
    prefix="/evaluators",
    tags=["evaluators"],
    dependencies=[Depends(require_permission("evaluators:read"))],
)


@router.get("", summary="List built-in evaluators and configured thresholds")
async def list_evaluators(
    database: DatabaseDependency,
    engine_type: str | None = Query(default=None),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await service.list_evaluators(
            session,
            engine_type=engine_type,
            category=category,
            search=search,
        )


@router.get("/{key}", summary="Get evaluator configuration")
async def get_evaluator(key: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.get_evaluator(session, key)


@router.patch(
    "/{key}",
    summary="Update evaluator threshold and configuration",
    dependencies=[Depends(require_permission("evaluators:write"))],
)
async def update_evaluator(
    key: str,
    payload: EvaluatorUpdateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.update_evaluator(session, key, payload)


@router.post(
    "/{key}/preview",
    summary="Preview evaluator scoring on a sample",
    dependencies=[Depends(require_permission("evaluators:write"))],
)
async def preview_evaluator(
    key: str,
    payload: EvaluatorPreviewRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.preview_evaluator(session, key, payload)
