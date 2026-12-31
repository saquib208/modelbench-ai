"""Dataset persistence and versioning service."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.config import Settings
from modelbench.core.exceptions import AppError
from modelbench.core.types import JsonValue
from modelbench.database.models import (
    Dataset,
    DatasetVersion,
    Evaluation,
    Experiment,
    TestCase,
    TestSuite,
)
from modelbench.datasets.importer import (
    DatasetImportError,
    ParsedTestCase,
    canonical_hash,
    export_csv,
    export_jsonl,
    validate_import_content,
)
from modelbench.datasets.schemas import (
    DatasetCreateRequest,
    DatasetImportRequest,
    DatasetUpdateRequest,
    DuplicateDatasetRequest,
    NewVersionRequest,
    TestCaseInput,
)


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


def _input_text(value: JsonValue) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in ("prompt", "question", "query", "text", "input"):
            candidate = value.get(key)
            if isinstance(candidate, str):
                return candidate
    return str(value)


def case_to_dict(case: TestCase) -> dict[str, Any]:
    """Serialize a test case with both canonical and display-friendly fields."""

    return {
        "id": case.id,
        "test_id": case.test_id,
        "category": case.category,
        "input": case.input,
        "prompt": _input_text(case.input),
        "reference_answer": case.reference_answer,
        "context": case.context,
        "expected_behavior": case.expected_behavior,
        "expected_output": case.expected_output,
        "expected_tool_calls": case.expected_tool_calls,
        "constraints": case.constraints,
        "evaluation_method": case.evaluation_method,
        "threshold": case.threshold,
        "severity": case.severity,
        "tags": case.tags,
        "metadata": case.extra_metadata,
        "position": case.position,
        "created_at": _iso(case.created_at),
        "updated_at": _iso(case.updated_at),
    }


def version_to_dict(version: DatasetVersion, *, latest: bool = False) -> dict[str, Any]:
    return {
        "id": version.id,
        "dataset_id": version.dataset_id,
        "version": version.version,
        "version_label": version.version_label,
        "change_summary": version.change_summary,
        "content_hash": version.content_hash,
        "source_format": version.source_format,
        "immutable": version.immutable,
        "test_case_count": version.test_case_count,
        "created_at": _iso(version.created_at),
        "latest": latest,
    }


def _latest_version(dataset: Dataset) -> DatasetVersion | None:
    return max(dataset.versions, key=lambda item: item.version) if dataset.versions else None


async def find_dataset(session: AsyncSession, identifier: str) -> Dataset:
    """Resolve a dataset by UUID or name, raising a 404-style AppError."""

    dataset = await session.get(Dataset, identifier)
    if dataset is None:
        result = await session.scalars(select(Dataset).where(Dataset.name == identifier))
        dataset = result.first()
    if dataset is None:
        raise AppError(
            f"Dataset {identifier!r} was not found.",
            code="dataset_not_found",
            status_code=404,
        )
    return dataset


async def _load_versions(session: AsyncSession, dataset: Dataset) -> list[DatasetVersion]:
    result = await session.scalars(
        select(DatasetVersion)
        .where(DatasetVersion.dataset_id == dataset.id)
        .order_by(DatasetVersion.version.desc())
    )
    return list(result.all())


async def resolve_version(
    session: AsyncSession,
    dataset: Dataset,
    version_id: str | None = None,
) -> DatasetVersion | None:
    """Return a specific version or the latest version when none is supplied."""

    if version_id:
        return await find_version(session, dataset, version_id)
    versions = await _load_versions(session, dataset)
    return versions[0] if versions else None


async def _load_cases(session: AsyncSession, version_id: str) -> list[TestCase]:
    result = await session.scalars(
        select(TestCase)
        .where(TestCase.dataset_version_id == version_id)
        .order_by(TestCase.position)
    )
    return list(result.all())


async def dataset_to_dict(session: AsyncSession, dataset: Dataset) -> dict[str, Any]:
    versions = await _load_versions(session, dataset)
    latest = versions[0] if versions else None
    return {
        "id": dataset.id,
        "name": dataset.name,
        "description": dataset.description,
        "category": dataset.category,
        "owner": dataset.owner,
        "tags": dataset.tags,
        "created_at": _iso(dataset.created_at),
        "updated_at": _iso(dataset.updated_at),
        "version_count": len(versions),
        "latest_version": version_to_dict(latest, latest=True) if latest else None,
        "version_history": [version_to_dict(version) for version in versions],
    }


async def dataset_detail_to_dict(session: AsyncSession, dataset: Dataset) -> dict[str, Any]:
    detail = await dataset_to_dict(session, dataset)
    versions = await _load_versions(session, dataset)
    if versions:
        latest = versions[0]
        cases = await _load_cases(session, latest.id)
        detail["cases"] = [case_to_dict(case) for case in cases]
    else:
        detail["cases"] = []
    return detail


async def list_datasets(
    session: AsyncSession,
    *,
    source_format: str | None = None,
    category: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    result = await session.scalars(select(Dataset).order_by(Dataset.name))
    datasets = list(result.all())
    items: list[dict[str, Any]] = []
    query = search.strip().lower() if search else None
    for dataset in datasets:
        if (
            category
            and category.lower() not in {"all", "all formats"}
            and dataset.category.lower() != category.lower()
        ):
            continue
        if query and query not in dataset.name.lower() and query not in dataset.description.lower():
            continue
        item = await dataset_to_dict(session, dataset)
        latest = item["latest_version"]
        if (
            source_format
            and source_format.lower() not in {"all", "all formats"}
            and (not latest or latest["source_format"].lower() != source_format.lower())
        ):
            continue
        items.append(item)
    return items


async def _create_version(
    session: AsyncSession,
    dataset: Dataset,
    cases: list[ParsedTestCase],
    *,
    source_format: str,
    version_label: str | None,
    change_summary: str,
    version_number: int | None = None,
) -> DatasetVersion:
    existing_versions = await _load_versions(session, dataset)
    next_number = version_number or (
        max((version.version for version in existing_versions), default=0) + 1
    )
    label = version_label or f"v{next_number}.0"
    version = DatasetVersion(
        dataset_id=dataset.id,
        version=next_number,
        version_label=label,
        change_summary=change_summary or "Dataset version",
        content_hash=canonical_hash(cases),
        source_format=source_format,
        immutable=False,
        test_case_count=len(cases),
    )
    session.add(version)
    await session.flush()
    for position, parsed in enumerate(cases):
        session.add(
            TestCase(
                dataset_version_id=version.id,
                test_id=parsed.test_id,
                category=parsed.category,
                input=parsed.input,
                reference_answer=parsed.reference_answer,
                context=parsed.context,
                expected_behavior=parsed.expected_behavior,
                expected_output=parsed.expected_output,
                expected_tool_calls=parsed.expected_tool_calls,
                constraints=parsed.constraints,
                evaluation_method=parsed.evaluation_method,
                threshold=parsed.threshold,
                severity=parsed.severity,
                tags=parsed.tags,
                extra_metadata=parsed.metadata,
                position=position,
            )
        )
    await session.flush()
    return version


def _parsed_from_case(case: TestCase) -> ParsedTestCase:
    return ParsedTestCase(
        test_id=case.test_id,
        category=case.category,
        input=case.input,
        reference_answer=case.reference_answer,
        context=case.context,
        expected_behavior=case.expected_behavior,
        expected_output=case.expected_output,
        expected_tool_calls=case.expected_tool_calls,
        constraints=case.constraints,
        evaluation_method=case.evaluation_method,
        threshold=case.threshold,
        severity=case.severity,
        tags=case.tags,
        metadata=case.extra_metadata,
    )


def _validate_content_size(content: str, settings: Settings) -> None:
    size = len(content.encode("utf-8"))
    if size > settings.max_import_bytes:
        raise AppError(
            f"Dataset import exceeds the {settings.max_import_bytes} byte limit.",
            code="dataset_import_too_large",
            status_code=413,
            details={"max_bytes": settings.max_import_bytes, "received_bytes": size},
        )


async def import_dataset(
    session: AsyncSession,
    payload: DatasetImportRequest,
    settings: Settings,
) -> dict[str, Any]:
    """Create a new dataset and first version from imported content."""

    _validate_content_size(payload.content, settings)
    existing = await session.scalars(select(Dataset).where(Dataset.name == payload.name))
    if existing.first() is not None:
        raise AppError(
            f"A dataset named {payload.name!r} already exists.",
            code="dataset_name_conflict",
            status_code=409,
        )
    try:
        cases = validate_import_content(payload.content, payload.format)
    except DatasetImportError as exc:
        raise AppError(
            "Dataset import validation failed.",
            code="dataset_validation_error",
            status_code=422,
            details=exc.errors,
        ) from exc
    dataset = Dataset(
        name=payload.name,
        description=payload.description,
        category=payload.category,
        owner=payload.owner,
        tags=payload.tags,
    )
    session.add(dataset)
    await session.flush()
    await _create_version(
        session,
        dataset,
        cases,
        source_format=payload.format,
        version_label=payload.version_label,
        change_summary=payload.change_summary,
    )
    await session.flush()
    return await dataset_detail_to_dict(session, dataset)


async def create_empty_dataset(
    session: AsyncSession,
    payload: DatasetCreateRequest,
) -> dict[str, Any]:
    """Create an empty dataset container with no versions yet."""

    existing = await session.scalars(select(Dataset).where(Dataset.name == payload.name))
    if existing.first() is not None:
        raise AppError(
            f"A dataset named {payload.name!r} already exists.",
            code="dataset_name_conflict",
            status_code=409,
        )
    dataset = Dataset(
        name=payload.name,
        description=payload.description,
        category=payload.category,
        owner=payload.owner,
        tags=payload.tags,
    )
    session.add(dataset)
    await session.flush()
    return await dataset_detail_to_dict(session, dataset)


async def update_dataset(
    session: AsyncSession,
    identifier: str,
    payload: DatasetUpdateRequest,
) -> dict[str, Any]:
    dataset = await find_dataset(session, identifier)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if value is not None:
            setattr(dataset, field, value)
    await session.flush()
    return await dataset_to_dict(session, dataset)


async def delete_dataset(session: AsyncSession, identifier: str) -> None:
    dataset = await find_dataset(session, identifier)
    db_versions = await _load_versions(session, dataset)
    version_ids = [version.id for version in db_versions]
    if version_ids:
        reference = await session.scalar(
            select(func.count())
            .select_from(Experiment)
            .where(Experiment.dataset_version_id.in_(version_ids))
        )
        if reference:
            raise AppError(
                "Dataset versions referenced by experiments cannot be deleted.",
                code="dataset_in_use",
                status_code=409,
            )
        suite_references = await session.scalar(
            select(func.count())
            .select_from(TestSuite)
            .where(TestSuite.dataset_version_id.in_(version_ids))
        )
        if suite_references:
            raise AppError(
                "Dataset versions referenced by test suites cannot be deleted; "
                "archive them instead.",
                code="dataset_in_use",
                status_code=409,
            )
        case_ids = list(
            await session.scalars(
                select(TestCase.id).where(TestCase.dataset_version_id.in_(version_ids))
            )
        )
        if case_ids:
            evaluation_count = await session.scalar(
                select(func.count())
                .select_from(Evaluation)
                .where(Evaluation.test_case_id.in_(case_ids))
            )
            if evaluation_count:
                raise AppError(
                    "Dataset cases with evaluation history cannot be deleted.",
                    code="dataset_in_use",
                    status_code=409,
                )
    await session.delete(dataset)
    await session.flush()


async def create_version(
    session: AsyncSession,
    identifier: str,
    payload: NewVersionRequest,
    settings: Settings,
) -> dict[str, Any]:
    dataset = await find_dataset(session, identifier)
    versions = await _load_versions(session, dataset)
    if payload.content is not None:
        _validate_content_size(payload.content, settings)
        source_format = payload.format or (versions[0].source_format if versions else "jsonl")
        try:
            cases = validate_import_content(payload.content, source_format)
        except DatasetImportError as exc:
            raise AppError(
                "Dataset import validation failed.",
                code="dataset_validation_error",
                status_code=422,
                details=exc.errors,
            ) from exc
    elif versions:
        existing_cases = await _load_cases(session, versions[0].id)
        cases = [_parsed_from_case(case) for case in existing_cases]
        source_format = versions[0].source_format
    else:
        raise AppError(
            "Cannot create a version for an empty dataset without content.",
            code="dataset_empty",
            status_code=422,
        )
    await _create_version(
        session,
        dataset,
        cases,
        source_format=source_format,
        version_label=payload.version_label,
        change_summary=payload.change_summary or "New dataset version",
    )
    await session.flush()
    return await dataset_detail_to_dict(session, dataset)


async def duplicate_dataset(
    session: AsyncSession,
    identifier: str,
    payload: DuplicateDatasetRequest,
) -> dict[str, Any]:
    source = await find_dataset(session, identifier)
    new_name = (payload.name or f"{source.name}-copy").strip()
    existing = await session.scalars(select(Dataset).where(Dataset.name == new_name))
    if existing.first() is not None:
        raise AppError(
            f"A dataset named {new_name!r} already exists.",
            code="dataset_name_conflict",
            status_code=409,
        )
    copy = Dataset(
        name=new_name,
        description=source.description,
        category=source.category,
        owner=payload.owner or source.owner,
        tags=list(source.tags),
    )
    session.add(copy)
    await session.flush()
    versions = await _load_versions(session, source)
    if versions:
        cases = [_parsed_from_case(case) for case in await _load_cases(session, versions[0].id)]
        await _create_version(
            session,
            copy,
            cases,
            source_format=versions[0].source_format,
            version_label=versions[0].version_label,
            change_summary=f"Duplicated from {source.name}",
        )
    await session.flush()
    return await dataset_detail_to_dict(session, copy)


async def _ensure_editable_version(
    session: AsyncSession,
    dataset: Dataset,
    version: DatasetVersion,
) -> None:
    experiment_reference = await session.scalar(
        select(func.count())
        .select_from(Experiment)
        .where(Experiment.dataset_version_id == version.id)
    )
    if version.immutable or experiment_reference:
        if not version.immutable:
            version.immutable = True
        raise AppError(
            "This dataset version is immutable because it is referenced by an experiment. "
            "Create a new version to make changes.",
            code="dataset_version_immutable",
            status_code=409,
            details={"dataset_id": dataset.id, "version_id": version.id},
        )


async def add_test_case(
    session: AsyncSession,
    identifier: str,
    payload: TestCaseInput,
) -> dict[str, Any]:
    dataset = await find_dataset(session, identifier)
    versions = await _load_versions(session, dataset)
    if not versions:
        raise AppError(
            "Create a dataset version before adding test cases.",
            code="dataset_version_required",
            status_code=409,
        )
    version = versions[0]
    await _ensure_editable_version(session, dataset, version)
    cases = await _load_cases(session, version.id)
    test_id = (payload.test_id or f"tc_{len(cases) + 1:04d}").strip()
    if any(case.test_id == test_id for case in cases):
        raise AppError(
            f"Test case {test_id!r} already exists in {version.version_label}.",
            code="test_case_conflict",
            status_code=409,
        )
    if payload.input in (None, "", {}, []):
        raise AppError(
            "Input prompt is required.",
            code="test_case_validation_error",
            status_code=422,
            details=[{"field": "input", "message": "Input prompt is required."}],
        )
    case = TestCase(
        dataset_version_id=version.id,
        test_id=test_id,
        category=payload.category,
        input=payload.input,
        reference_answer=payload.reference_answer,
        context=payload.context,
        expected_behavior=payload.expected_behavior,
        expected_output=payload.expected_output,
        expected_tool_calls=payload.expected_tool_calls,
        constraints=payload.constraints,
        evaluation_method=payload.evaluation_method,
        threshold=payload.threshold,
        severity=payload.severity,
        tags=payload.tags,
        extra_metadata=payload.metadata,
        position=len(cases),
    )
    session.add(case)
    await session.flush()
    await _refresh_version_metadata(session, version)
    return case_to_dict(case)


async def find_version(
    session: AsyncSession,
    dataset: Dataset,
    version_id: str,
) -> DatasetVersion:
    version = await session.get(DatasetVersion, version_id)
    if version is None or version.dataset_id != dataset.id:
        raise AppError(
            "Dataset version was not found.",
            code="dataset_version_not_found",
            status_code=404,
        )
    return version


async def update_test_case(
    session: AsyncSession,
    identifier: str,
    version_id: str,
    case_id: str,
    payload: TestCaseInput,
) -> dict[str, Any]:
    dataset = await find_dataset(session, identifier)
    version = await find_version(session, dataset, version_id)
    await _ensure_editable_version(session, dataset, version)
    case = await session.get(TestCase, case_id)
    if case is None or case.dataset_version_id != version.id:
        raise AppError("Test case was not found.", code="test_case_not_found", status_code=404)
    if payload.test_id and payload.test_id != case.test_id:
        duplicate = await session.scalar(
            select(TestCase).where(
                TestCase.dataset_version_id == version.id,
                TestCase.test_id == payload.test_id,
                TestCase.id != case.id,
            )
        )
        if duplicate is not None:
            raise AppError(
                f"Test case {payload.test_id!r} already exists in this version.",
                code="test_case_conflict",
                status_code=409,
            )
        case.test_id = payload.test_id
    case.category = payload.category
    case.input = payload.input
    case.reference_answer = payload.reference_answer
    case.context = payload.context
    case.expected_behavior = payload.expected_behavior
    case.expected_output = payload.expected_output
    case.expected_tool_calls = payload.expected_tool_calls
    case.constraints = payload.constraints
    case.evaluation_method = payload.evaluation_method
    case.threshold = payload.threshold
    case.severity = payload.severity
    case.tags = payload.tags
    case.extra_metadata = payload.metadata
    await session.flush()
    await _refresh_version_metadata(session, version)
    return case_to_dict(case)


async def delete_test_case(
    session: AsyncSession,
    identifier: str,
    version_id: str,
    case_id: str,
) -> None:
    dataset = await find_dataset(session, identifier)
    version = await find_version(session, dataset, version_id)
    await _ensure_editable_version(session, dataset, version)
    case = await session.get(TestCase, case_id)
    if case is None or case.dataset_version_id != version.id:
        raise AppError("Test case was not found.", code="test_case_not_found", status_code=404)
    await session.delete(case)
    await session.flush()
    await _refresh_version_metadata(session, version)


async def _refresh_version_metadata(session: AsyncSession, version: DatasetVersion) -> None:
    cases = await _load_cases(session, version.id)
    version.test_case_count = len(cases)
    version.content_hash = canonical_hash([_parsed_from_case(case) for case in cases])
    for index, case in enumerate(cases):
        if case.position != index:
            case.position = index
    await session.flush()


async def export_dataset(
    session: AsyncSession,
    identifier: str,
    *,
    export_format: str = "jsonl",
) -> tuple[str, str, str]:
    """Return export content, media type and filename."""

    dataset = await find_dataset(session, identifier)
    versions = await _load_versions(session, dataset)
    if not versions:
        raise AppError("Dataset has no version to export.", code="dataset_empty", status_code=409)
    version = versions[0]
    cases = [case_to_dict(case) for case in await _load_cases(session, version.id)]
    normalized_format = export_format.lower()
    if normalized_format == "json":
        import json

        content = json.dumps(cases, indent=2, ensure_ascii=False)
        return content, "application/json", f"{dataset.name}-{version.version_label}.json"
    if normalized_format == "csv":
        return export_csv(cases), "text/csv", f"{dataset.name}-{version.version_label}.csv"
    if normalized_format == "jsonl":
        return (
            export_jsonl(cases),
            "application/x-ndjson",
            f"{dataset.name}-{version.version_label}.jsonl",
        )
    raise AppError(
        f"Unsupported export format {export_format!r}.",
        code="invalid_export_format",
        status_code=422,
    )


async def freeze_version(session: AsyncSession, version_id: str) -> None:
    """Mark a dataset version immutable when an experiment references it."""

    version = await session.get(DatasetVersion, version_id)
    if version is not None and not version.immutable:
        version.immutable = True
        await session.flush()


async def cases_for_version(
    session: AsyncSession,
    version_id: str,
) -> list[TestCase]:
    return await _load_cases(session, version_id)


async def version_by_id(session: AsyncSession, version_id: str) -> DatasetVersion | None:
    return await session.get(DatasetVersion, version_id)
