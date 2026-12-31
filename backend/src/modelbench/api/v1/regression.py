"""Release gate API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from modelbench.api.dependencies import DatabaseDependency
from modelbench.core.auth import require_permission
from modelbench.regression import service
from modelbench.regression.schemas import ReleaseGateCreateRequest, ReleaseGateUpdateRequest

router = APIRouter(
    prefix="/release-gates",
    tags=["regression"],
    dependencies=[Depends(require_permission("gates:read"))],
)


@router.get("", summary="List release gates")
async def list_release_gates(
    database: DatabaseDependency,
    outcome: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> dict[str, Any]:
    async with database.session() as session:
        gates = await service.list_gates(session, outcome=outcome, search=search)
        return {
            "items": gates,
            "summary": service.gate_regression_report(gates),
        }


@router.post(
    "",
    status_code=201,
    summary="Create and evaluate a release gate",
    dependencies=[Depends(require_permission("gates:write"))],
)
async def create_release_gate(
    payload: ReleaseGateCreateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.create_gate(session, payload)


@router.get("/{identifier}", summary="Get release gate details")
async def get_release_gate(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        gate = await service.get_gate(session, identifier)
        data = service.gate_to_dict(gate)
        data["checks"] = (gate.summary or {}).get("checks") or []
        return data


@router.patch(
    "/{identifier}",
    summary="Update and re-evaluate a release gate",
    dependencies=[Depends(require_permission("gates:write"))],
)
async def update_release_gate(
    identifier: str,
    payload: ReleaseGateUpdateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.update_gate(session, identifier, payload)


@router.post(
    "/{identifier}/evaluate",
    summary="Re-evaluate a release gate",
    dependencies=[Depends(require_permission("gates:write"))],
)
async def evaluate_release_gate(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.evaluate_gate(session, identifier)


@router.delete(
    "/{identifier}",
    summary="Delete a release gate",
    dependencies=[Depends(require_permission("gates:write"))],
)
async def delete_release_gate(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        await service.delete_gate(session, identifier)
    return {"id": identifier, "deleted": True}
