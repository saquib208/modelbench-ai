"""Red Team API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from modelbench.api.dependencies import DatabaseDependency, SettingsDependency
from modelbench.core.auth import require_permission
from modelbench.red_team import service
from modelbench.red_team.schemas import RedTeamPackImportRequest

router = APIRouter(
    prefix="/red-team",
    tags=["red-team"],
    dependencies=[Depends(require_permission("security:read"))],
)


@router.get("/overview", summary="Red-team engine status, packs, taxonomy and suites")
async def red_team_overview(database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.overview(session)


@router.get("/packs/{key}", summary="Get red-team scenario pack details and preview")
async def get_red_team_pack(key: str) -> dict[str, Any]:
    return service.pack_detail(key)


@router.post(
    "/packs/{key}/import",
    status_code=201,
    summary="Import a red-team scenario pack as a dataset",
    dependencies=[Depends(require_permission("security:write"))],
)
async def import_red_team_pack(
    key: str,
    database: DatabaseDependency,
    settings: SettingsDependency,
    payload: RedTeamPackImportRequest | None = None,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.import_pack(
            session,
            key,
            payload or RedTeamPackImportRequest(),
            settings,
        )
