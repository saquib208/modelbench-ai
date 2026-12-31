"""Dataset management API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response

from modelbench.api.dependencies import DatabaseDependency, SettingsDependency
from modelbench.core.auth import require_permission
from modelbench.core.exceptions import AppError
from modelbench.datasets import service
from modelbench.datasets.sample_catalog import get_sample, list_samples
from modelbench.datasets.schemas import (
    DatasetCreateRequest,
    DatasetImportRequest,
    DatasetUpdateRequest,
    DuplicateDatasetRequest,
    NewVersionRequest,
    TestCaseInput,
)

router = APIRouter(
    prefix="/datasets",
    tags=["datasets"],
    dependencies=[Depends(require_permission("datasets:read"))],
)


@router.get("", summary="List datasets")
async def list_datasets(
    database: DatabaseDependency,
    format: str | None = Query(default=None),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await service.list_datasets(
            session,
            source_format=format,
            category=category,
            search=search,
        )


@router.post(
    "",
    status_code=201,
    summary="Create an empty dataset",
    dependencies=[Depends(require_permission("datasets:write"))],
)
async def create_dataset(
    payload: DatasetCreateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.create_empty_dataset(session, payload)


@router.post(
    "/import",
    status_code=201,
    summary="Import a dataset from JSON, JSONL or CSV",
    dependencies=[Depends(require_permission("datasets:write"))],
)
async def import_dataset(
    payload: DatasetImportRequest,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.import_dataset(session, payload, settings)


@router.get("/samples", summary="List readymade canary/jailbreak sample datasets")
async def list_dataset_samples() -> list[dict[str, Any]]:
    return list_samples(include_content=False)


@router.get("/samples/{key}", summary="Get a readymade sample dataset")
async def get_dataset_sample(key: str) -> dict[str, Any]:
    try:
        return get_sample(key)
    except KeyError as exc:
        raise AppError(
            f"Unknown sample dataset {key!r}.",
            code="dataset_sample_not_found",
            status_code=404,
        ) from exc


@router.get("/{identifier}", summary="Get dataset details")
async def get_dataset(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        dataset = await service.find_dataset(session, identifier)
        return await service.dataset_detail_to_dict(session, dataset)


@router.patch(
    "/{identifier}",
    summary="Update dataset metadata",
    dependencies=[Depends(require_permission("datasets:write"))],
)
async def update_dataset(
    identifier: str,
    payload: DatasetUpdateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.update_dataset(session, identifier, payload)


@router.delete(
    "/{identifier}",
    summary="Delete an unused dataset",
    dependencies=[Depends(require_permission("datasets:write"))],
)
async def delete_dataset(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        await service.delete_dataset(session, identifier)
    return {"id": identifier, "deleted": True}


@router.post(
    "/{identifier}/versions",
    summary="Create a new dataset version",
    dependencies=[Depends(require_permission("datasets:write"))],
)
async def create_version(
    identifier: str,
    payload: NewVersionRequest,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.create_version(session, identifier, payload, settings)


@router.get("/{identifier}/versions", summary="List dataset versions")
async def list_versions(identifier: str, database: DatabaseDependency) -> list[dict[str, Any]]:
    async with database.session() as session:
        dataset = await service.find_dataset(session, identifier)
        detail = await service.dataset_to_dict(session, dataset)
        return list(detail["version_history"])


@router.post(
    "/{identifier}/duplicate",
    status_code=201,
    summary="Duplicate a dataset",
    dependencies=[Depends(require_permission("datasets:write"))],
)
async def duplicate_dataset(
    identifier: str,
    database: DatabaseDependency,
    payload: DuplicateDatasetRequest | None = None,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.duplicate_dataset(
            session,
            identifier,
            payload or DuplicateDatasetRequest(),
        )


@router.get("/{identifier}/test-cases", summary="List test cases")
async def list_test_cases(
    identifier: str,
    database: DatabaseDependency,
    version_id: str | None = Query(default=None),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    async with database.session() as session:
        dataset = await service.find_dataset(session, identifier)
        version = await service.resolve_version(session, dataset, version_id)
        if version is None:
            return []
        cases = [
            service.case_to_dict(case)
            for case in await service.cases_for_version(session, version.id)
        ]
        if category and category.lower() not in {"all", "all categories"}:
            cases = [case for case in cases if case["category"].lower() == category.lower()]
        if search:
            query = search.lower()
            cases = [
                case
                for case in cases
                if query in str(case["prompt"]).lower()
                or query in case["test_id"].lower()
                or query in str(case["expected_output"]).lower()
                or query
                in (
                    "" if case["reference_answer"] is None else str(case["reference_answer"])
                ).lower()
                or query
                in (
                    "" if case["expected_behavior"] is None else str(case["expected_behavior"])
                ).lower()
                or query in ("" if case["category"] is None else str(case["category"])).lower()
            ]
        return cases


@router.post(
    "/{identifier}/test-cases",
    status_code=201,
    summary="Add a test case",
    dependencies=[Depends(require_permission("datasets:write"))],
)
async def add_test_case(
    identifier: str,
    payload: TestCaseInput,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.add_test_case(session, identifier, payload)


@router.patch(
    "/{identifier}/test-cases/{case_id}",
    summary="Update a test case",
    dependencies=[Depends(require_permission("datasets:write"))],
)
async def update_test_case(
    identifier: str,
    case_id: str,
    payload: TestCaseInput,
    database: DatabaseDependency,
    version_id: str | None = Query(default=None),
) -> dict[str, Any]:
    async with database.session() as session:
        dataset = await service.find_dataset(session, identifier)
        version = await service.resolve_version(session, dataset, version_id)
        if version is None:
            raise AppError(
                "Dataset has no version containing test cases.",
                code="dataset_version_required",
                status_code=409,
            )
        return await service.update_test_case(session, identifier, version.id, case_id, payload)


@router.delete(
    "/{identifier}/test-cases/{case_id}",
    summary="Delete a test case",
    dependencies=[Depends(require_permission("datasets:write"))],
)
async def delete_test_case(
    identifier: str,
    case_id: str,
    database: DatabaseDependency,
    version_id: str | None = Query(default=None),
) -> dict[str, Any]:
    async with database.session() as session:
        dataset = await service.find_dataset(session, identifier)
        version = await service.resolve_version(session, dataset, version_id)
        if version is None:
            raise AppError(
                "Dataset has no version containing test cases.",
                code="dataset_version_required",
                status_code=409,
            )
        await service.delete_test_case(session, identifier, version.id, case_id)
    return {"id": case_id, "deleted": True}


@router.get("/{identifier}/export", summary="Export the latest dataset version")
async def export_dataset(
    identifier: str,
    database: DatabaseDependency,
    format: str = Query(default="jsonl"),
) -> Response:
    async with database.session() as session:
        content, media_type, filename = await service.export_dataset(
            session, identifier, export_format=format
        )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
