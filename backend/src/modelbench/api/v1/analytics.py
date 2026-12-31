"""Overview dashboard and feature analytics API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from modelbench.analytics import service
from modelbench.api.dependencies import DatabaseDependency
from modelbench.core.auth import require_permission

router = APIRouter(
    tags=["analytics"],
    dependencies=[Depends(require_permission("workspace:read"))],
)


@router.get("/overview", summary="Dashboard overview derived from persisted data")
async def overview(database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.overview_data(session)


@router.get("/analytics/rag", summary="RAG testing analytics")
async def rag_analytics(database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.rag_analytics(session)


@router.get("/analytics/agents", summary="Agent testing analytics")
async def agent_analytics(database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.agent_analytics(session)


@router.get("/analytics/security", summary="Security and red-team analytics")
async def security_analytics(database: DatabaseDependency) -> dict[str, Any]:
    from modelbench.security import service as security_service

    async with database.session() as session:
        findings = await security_service.list_findings(session)
        return {
            "summary": security_service.findings_summary(findings),
            "findings": findings,
        }


@router.get("/analytics/performance", summary="Performance and cost analytics")
async def performance_analytics(
    database: DatabaseDependency,
    target_type: str | None = Query(default=None),
    provider: str | None = Query(default=None),
    target_label: str | None = Query(default=None),
    range: str | None = Query(default=None),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    experiment_id: str | None = Query(default=None),
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.performance_analytics(
            session,
            target_type=target_type,
            provider=provider,
            target_label=target_label,
            range_key=range,
            start_date=start_date,
            end_date=end_date,
            experiment_id=experiment_id,
        )
