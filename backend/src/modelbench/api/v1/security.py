"""Security findings API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from modelbench.api.dependencies import DatabaseDependency
from modelbench.core.auth import require_permission
from modelbench.security import service
from modelbench.security.schemas import SecurityFindingCreateRequest, SecurityFindingUpdateRequest

router = APIRouter(
    prefix="/security-findings",
    tags=["security"],
    dependencies=[Depends(require_permission("security:read"))],
)


@router.get("", summary="List security findings")
async def list_security_findings(
    database: DatabaseDependency,
    severity: str | None = Query(default=None),
    category: str | None = Query(default=None),
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> dict[str, Any]:
    async with database.session() as session:
        items = await service.list_findings(
            session,
            severity=severity,
            category=category,
            status=status,
            search=search,
        )
        return {"items": items, "summary": service.findings_summary(items)}


@router.post(
    "",
    status_code=201,
    summary="Create a security finding",
    dependencies=[Depends(require_permission("security:write"))],
)
async def create_security_finding(
    payload: SecurityFindingCreateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.create_finding(session, payload)


@router.get("/{identifier}", summary="Get security finding detail")
async def get_security_finding(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.get_finding(session, identifier)


@router.patch(
    "/{identifier}",
    summary="Update security finding status or remediation",
    dependencies=[Depends(require_permission("security:write"))],
)
async def update_security_finding(
    identifier: str,
    payload: SecurityFindingUpdateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.update_finding(session, identifier, payload)


@router.post(
    "/{identifier}/retest",
    summary="Retest a security finding",
    dependencies=[Depends(require_permission("security:write"))],
)
async def retest_security_finding(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.retest_finding(session, identifier)
