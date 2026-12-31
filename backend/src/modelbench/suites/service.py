"""Test suite management service with built-in templates and custom suites."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.core.exceptions import AppError
from modelbench.database.models import Dataset, DatasetVersion, TestSuite, TestSuiteVersion
from modelbench.evaluators.registry import BUILTIN_EVALUATORS
from modelbench.suites.metadata import (
    data_requirements_for,
    dataset_recommendations_for_suite,
    load_dataset_profiles,
    load_suite_usage,
    recommendation_for_suite,
)
from modelbench.suites.schemas import (
    SuiteCreateRequest,
    SuiteDuplicateRequest,
    SuiteUpdateRequest,
)
from modelbench.suites.templates import BUILTIN_SUITE_TEMPLATES, template_to_dict
from modelbench.suites.versions import (
    content_hash,
    iso,
    make_suite_version,
    next_version_label,
    suite_version_to_dict,
    template_version_history,
)

_TEMPLATE_BY_ID = {template["id"]: template for template in BUILTIN_SUITE_TEMPLATES}
_TEMPLATE_BY_NAME = {template["name"].lower(): template for template in BUILTIN_SUITE_TEMPLATES}


def _validate_evaluator_specs(
    evaluators: list[dict[str, Any]],
    hard_gates: list[dict[str, Any]],
) -> None:
    if not evaluators:
        raise AppError(
            "A test suite requires at least one evaluator.",
            code="suite_validation_error",
            status_code=422,
            details=[{"field": "evaluators", "message": "At least one evaluator is required."}],
        )
    seen: set[str] = set()
    errors: list[dict[str, Any]] = []
    for index, spec in enumerate(evaluators):
        key = spec.get("key")
        if key not in BUILTIN_EVALUATORS:
            errors.append(
                {"field": f"evaluators.{index}.key", "message": f"Unknown evaluator {key!r}."}
            )
        elif key in seen:
            errors.append(
                {"field": f"evaluators.{index}.key", "message": f"Duplicate evaluator {key!r}."}
            )
        seen.add(str(key))
    for index, gate in enumerate(hard_gates):
        key = gate.get("evaluator_key")
        if key not in BUILTIN_EVALUATORS:
            errors.append(
                {
                    "field": f"hard_gates.{index}.evaluator_key",
                    "message": f"Unknown evaluator {key!r}.",
                }
            )
        elif key not in seen:
            errors.append(
                {
                    "field": f"hard_gates.{index}.evaluator_key",
                    "message": f"Hard gate {key!r} must be one of the suite evaluators.",
                }
            )
    if errors:
        raise AppError(
            "Test suite validation failed.",
            code="suite_validation_error",
            status_code=422,
            details=errors,
        )


async def _dataset_payload(
    session: AsyncSession,
    version_id: str | None,
) -> tuple[dict[str, Any] | None, int]:
    if not version_id:
        return None, 0
    version = await session.get(DatasetVersion, version_id)
    if version is None:
        raise AppError(
            f"Dataset version {version_id!r} was not found.",
            code="dataset_version_not_found",
            status_code=422,
        )
    dataset = await session.get(Dataset, version.dataset_id)
    return (
        {
            "id": version.id,
            "dataset_name": dataset.name if dataset is not None else None,
            "dataset_version_label": version.version_label,
        },
        version.test_case_count,
    )


def _suite_to_dict(
    suite: TestSuite,
    *,
    dataset_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    template = _TEMPLATE_BY_NAME.get(suite.name.lower())
    dataset_name = dataset_info.get("dataset_name") if dataset_info else None
    payload: dict[str, Any] = {
        "id": suite.id,
        "name": suite.name,
        "description": suite.description,
        "category": suite.category,
        "version_label": suite.version_label,
        "dataset_version_id": suite.dataset_version_id,
        "dataset_name": dataset_name,
        "dataset_version_label": (
            dataset_info.get("dataset_version_label") if dataset_info else None
        ),
        "evaluators": [dict(item) for item in (suite.evaluators or [])],
        "hard_gates": [dict(item) for item in (suite.hard_gates or [])],
        "pass_threshold": suite.pass_threshold,
        "case_count": suite.case_count,
        "status": suite.status,
        "built_in": suite.built_in,
        "locked": bool(suite.built_in),
        "active": suite.active,
        "is_template": False,
        "created_at": iso(suite.created_at),
        "updated_at": iso(suite.updated_at),
    }
    if template is not None:
        payload["template_id"] = template["id"]
        payload["dataset_hint"] = template.get("dataset_hint")
    return payload


def _legacy_custom_version(payload: dict[str, Any]) -> dict[str, Any]:
    snapshot = {
        "name": payload["name"],
        "description": payload["description"],
        "category": payload["category"],
        "dataset_version_id": payload["dataset_version_id"],
        "evaluators": payload["evaluators"],
        "hard_gates": payload["hard_gates"],
        "pass_threshold": payload["pass_threshold"],
        "case_count": payload["case_count"],
    }
    return {
        "id": f"{payload['id']}@legacy",
        "suite_id": payload["id"],
        "revision": 1,
        "version_label": payload["version_label"],
        "name": payload["name"],
        "description": payload["description"],
        "category": payload["category"],
        "dataset_version_id": payload["dataset_version_id"],
        "evaluators": payload["evaluators"],
        "hard_gates": payload["hard_gates"],
        "pass_threshold": payload["pass_threshold"],
        "case_count": payload["case_count"],
        "content_hash": content_hash(snapshot),
        "immutable": True,
        "current": True,
        "created_at": payload.get("created_at"),
    }


def _template_for_payload(payload: dict[str, Any]) -> dict[str, Any] | None:
    template_id = payload.get("template_id") or payload.get("id")
    if payload.get("built_in") or payload.get("is_template"):
        return _TEMPLATE_BY_ID.get(str(template_id)) or _TEMPLATE_BY_NAME.get(
            str(payload.get("name") or "").lower()
        )
    return _TEMPLATE_BY_NAME.get(str(payload.get("name") or "").lower())


def _custom_template_id(payload: dict[str, Any]) -> str | None:
    template = _TEMPLATE_BY_ID.get(str(payload.get("template_id") or "")) or _TEMPLATE_BY_NAME.get(
        str(payload.get("name") or "").lower()
    )
    return template["id"] if template is not None else None


async def _versions_by_suite(
    session: AsyncSession,
    suite_ids: list[str] | None = None,
) -> dict[str, list[TestSuiteVersion]]:
    query = select(TestSuiteVersion).order_by(
        TestSuiteVersion.suite_id.asc(), TestSuiteVersion.revision.asc()
    )
    if suite_ids is not None:
        if not suite_ids:
            return {}
        query = query.where(TestSuiteVersion.suite_id.in_(suite_ids))
    rows = (await session.scalars(query)).all()
    grouped: dict[str, list[TestSuiteVersion]] = {}
    for row in rows:
        grouped.setdefault(row.suite_id, []).append(row)
    return grouped


async def _enrich_payloads(
    session: AsyncSession,
    payloads: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if not payloads:
        return payloads
    profiles = await load_dataset_profiles(session)
    usage = await load_suite_usage(session)
    custom_ids = [
        str(item["id"])
        for item in payloads
        if not (item.get("built_in") or item.get("is_template"))
    ]
    versions_map = await _versions_by_suite(session, custom_ids)
    for payload in payloads:
        template = _template_for_payload(payload)
        evaluators = payload.get("evaluators") or []
        payload["locked"] = bool(payload.get("built_in") or payload.get("is_template"))
        payload["data_requirements"] = data_requirements_for(evaluators)
        if template is not None:
            history = template_version_history(template)
            current = history[-1]
            payload["template_id"] = template["id"]
            payload["dataset_hint"] = template.get("dataset_hint")
            payload["version_id"] = current["id"]
            payload["versions_count"] = len(history)
            payload["versions"] = list(reversed(history))
        else:
            rows = versions_map.get(str(payload["id"])) or []
            if rows:
                history = [
                    suite_version_to_dict(row, current=index == len(rows) - 1)
                    for index, row in enumerate(rows)
                ]
            else:
                history = [_legacy_custom_version(payload)]
            current = history[-1]
            payload["version_id"] = current["id"]
            payload["versions_count"] = len(history)
            payload["versions"] = list(reversed(history))
            template_id = _custom_template_id(payload)
            if template_id is not None:
                payload["template_id"] = template_id
        usage_entry = usage.get(str(payload["id"])) or {}
        last_run = usage_entry.get("last_run")
        payload["usage_count"] = int(usage_entry.get("usage_count") or 0)
        payload["last_run"] = last_run
        payload["run_status"] = (
            str(last_run.get("run_status") or "not_run")
            if isinstance(last_run, dict)
            else "not_run"
        )
        payload["dataset_recommendations"] = dataset_recommendations_for_suite(payload, profiles)
    return payloads


async def list_suites(
    session: AsyncSession,
    *,
    category: str | None = None,
    search: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    result = await session.scalars(select(TestSuite).order_by(TestSuite.created_at.asc()))
    rows = list(result.all())
    persisted_by_name = {row.name.lower(): row for row in rows}
    items: list[dict[str, Any]] = []
    for row in rows:
        dataset_info, _ = await _dataset_payload(session, row.dataset_version_id)
        items.append(_suite_to_dict(row, dataset_info=dataset_info))
    for template in BUILTIN_SUITE_TEMPLATES:
        if template["name"].lower() in persisted_by_name:
            continue
        items.append(template_to_dict(template))
    query = search.strip().lower() if search else None
    filtered: list[dict[str, Any]] = []
    for item in items:
        if (
            category
            and category.lower() not in {"all", "all categories"}
            and item["category"].lower() != category.lower()
        ):
            continue
        if (
            status
            and status.lower() not in {"all", "all statuses"}
            and item["status"].lower() != status.lower()
        ):
            continue
        if query:
            haystack = " ".join(
                [
                    item["name"],
                    item["description"],
                    item["category"],
                    str(item.get("dataset_name") or ""),
                    str(item.get("dataset_hint") or ""),
                ]
            ).lower()
            if query not in haystack:
                continue
        filtered.append(item)
    return await _enrich_payloads(session, filtered)


async def find_suite(
    session: AsyncSession,
    identifier: str,
    *,
    enrich: bool = True,
) -> dict[str, Any]:
    """Resolve a custom suite or built-in template by ID or name."""

    payload: dict[str, Any] | None = None
    suite = await session.get(TestSuite, identifier)
    if suite is not None:
        dataset_info, _ = await _dataset_payload(session, suite.dataset_version_id)
        payload = _suite_to_dict(suite, dataset_info=dataset_info)
    if payload is None:
        by_name = await session.scalars(select(TestSuite).where(TestSuite.name == identifier))
        suite = by_name.first()
        if suite is not None:
            dataset_info, _ = await _dataset_payload(session, suite.dataset_version_id)
            payload = _suite_to_dict(suite, dataset_info=dataset_info)
    if payload is None:
        template = _TEMPLATE_BY_ID.get(identifier) or _TEMPLATE_BY_NAME.get(identifier.lower())
        if template is not None:
            persisted = await session.scalars(
                select(TestSuite).where(TestSuite.name == template["name"])
            )
            row = persisted.first()
            if row is not None:
                dataset_info, _ = await _dataset_payload(session, row.dataset_version_id)
                payload = _suite_to_dict(row, dataset_info=dataset_info)
                payload["template_id"] = template["id"]
                payload["dataset_hint"] = template.get("dataset_hint")
            else:
                payload = template_to_dict(template)
    if payload is None:
        raise AppError(
            f"Test suite {identifier!r} was not found.",
            code="suite_not_found",
            status_code=404,
        )
    if not enrich:
        return payload
    enriched = await _enrich_payloads(session, [payload])
    return enriched[0]


async def list_suite_versions(session: AsyncSession, identifier: str) -> dict[str, Any]:
    """Return immutable version history for a template or custom suite."""

    payload = await find_suite(session, identifier, enrich=False)
    template = _template_for_payload(payload)
    if template is not None:
        versions = list(reversed(template_version_history(template)))
        return {
            "suite_id": payload["id"],
            "name": payload["name"],
            "built_in": True,
            "immutable": True,
            "current_version_id": versions[0]["id"] if versions else None,
            "versions": versions,
        }
    rows = (await _versions_by_suite(session, [str(payload["id"])])).get(str(payload["id"])) or []
    if rows:
        versions = [
            suite_version_to_dict(row, current=index == len(rows) - 1)
            for index, row in enumerate(rows)
        ]
    else:
        versions = [_legacy_custom_version(payload)]
    versions = list(reversed(versions))
    return {
        "suite_id": payload["id"],
        "name": payload["name"],
        "built_in": False,
        "immutable": True,
        "current_version_id": versions[0]["id"] if versions else None,
        "versions": versions,
    }


async def recommend_suites_for_dataset(
    session: AsyncSession,
    dataset_version_id: str,
) -> dict[str, Any]:
    """Rank suites for a dataset version using field compatibility and topic match."""

    profiles = await load_dataset_profiles(session, version_ids={dataset_version_id})
    if not profiles:
        raise AppError(
            f"Dataset version {dataset_version_id!r} was not found.",
            code="dataset_version_not_found",
            status_code=404,
        )
    profile = profiles[0]
    suites = await list_suites(session)
    for suite in suites:
        suite["recommendation"] = recommendation_for_suite(suite, profile)
    suites.sort(
        key=lambda item: (
            1 if item["recommendation"]["compatible"] else 0,
            item["recommendation"]["score"],
            item["recommendation"]["hint_matched"],
            item.get("name", ""),
        ),
        reverse=True,
    )
    return {
        "dataset": {
            "id": profile["dataset_id"],
            "name": profile["dataset_name"],
            "version_id": profile["dataset_version_id"],
            "version_label": profile["version_label"],
            "case_count": profile["case_count"],
        },
        "profile": profile,
        "recommendations": suites,
    }


async def create_suite(
    session: AsyncSession,
    payload: SuiteCreateRequest,
) -> dict[str, Any]:
    duplicate = await session.scalars(select(TestSuite).where(TestSuite.name == payload.name))
    if duplicate.first() is not None or payload.name.lower() in _TEMPLATE_BY_NAME:
        raise AppError(
            f"A test suite named {payload.name!r} already exists.",
            code="suite_name_conflict",
            status_code=409,
        )
    description = payload.description
    category = payload.category
    version_label = payload.version_label
    evaluators = [spec.model_dump() for spec in payload.evaluators]
    hard_gates = [gate.model_dump() for gate in payload.hard_gates]
    pass_threshold = payload.pass_threshold
    dataset_version_id = payload.dataset_version_id
    if payload.from_template:
        template = _TEMPLATE_BY_ID.get(payload.from_template) or _TEMPLATE_BY_NAME.get(
            payload.from_template.lower()
        )
        if template is None:
            raise AppError(
                f"Template {payload.from_template!r} was not found.",
                code="suite_template_not_found",
                status_code=404,
            )
        if not evaluators:
            evaluators = [dict(item) for item in template["evaluators"]]
        if not hard_gates:
            hard_gates = [dict(item) for item in template["hard_gates"]]
        if payload.description == "":
            description = template["description"]
        if payload.category == "General":
            category = template["category"]
        if payload.version_label == "v1.0":
            version_label = template["version_label"]
        if "pass_threshold" not in payload.model_fields_set:
            pass_threshold = float(template["pass_threshold"])
    _validate_evaluator_specs(evaluators, hard_gates)
    dataset_info, case_count = await _dataset_payload(session, dataset_version_id)
    suite = TestSuite(
        name=payload.name,
        description=description,
        category=category,
        version_label=version_label,
        dataset_version_id=dataset_version_id,
        evaluators=evaluators,
        hard_gates=hard_gates,
        pass_threshold=pass_threshold,
        case_count=case_count,
        status="ready",
        built_in=False,
        active=True,
    )
    session.add(suite)
    await session.flush()
    session.add(make_suite_version(suite, revision=1, version_label=version_label))
    await session.flush()
    result = _suite_to_dict(suite, dataset_info=dataset_info)
    if payload.from_template:
        template = _TEMPLATE_BY_ID.get(payload.from_template) or _TEMPLATE_BY_NAME.get(
            payload.from_template.lower()
        )
        if template is not None:
            result["template_id"] = template["id"]
    return (await _enrich_payloads(session, [result]))[0]


async def update_suite(
    session: AsyncSession,
    identifier: str,
    payload: SuiteUpdateRequest,
) -> dict[str, Any]:
    suite = await session.get(TestSuite, identifier)
    if suite is None:
        by_name = await session.scalars(select(TestSuite).where(TestSuite.name == identifier))
        suite = by_name.first()
    if suite is None:
        existing = await find_suite(session, identifier, enrich=False)
        if existing.get("built_in"):
            raise AppError(
                "Built-in test suite templates cannot be edited. Duplicate the template to "
                "customize it.",
                code="suite_builtin_immutable",
                status_code=409,
                details={"suite_id": existing["id"]},
            )
        raise AppError("Test suite was not found.", code="suite_not_found", status_code=404)
    if suite.built_in and suite.name.lower() in _TEMPLATE_BY_NAME:
        raise AppError(
            "Built-in test suite templates cannot be edited. Duplicate the template "
            "to customize it.",
            code="suite_builtin_immutable",
            status_code=409,
        )
    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is not None and changes["name"] != suite.name:
        duplicate = await session.scalar(
            select(TestSuite).where(
                TestSuite.name == changes["name"],
                TestSuite.id != suite.id,
            )
        )
        if duplicate is not None or str(changes["name"]).lower() in _TEMPLATE_BY_NAME:
            raise AppError(
                f"A test suite named {changes['name']!r} already exists.",
                code="suite_name_conflict",
                status_code=409,
            )
    evaluators = (
        [spec.model_dump() for spec in payload.evaluators]
        if payload.evaluators is not None
        else [dict(item) for item in (suite.evaluators or [])]
    )
    hard_gates = (
        [gate.model_dump() for gate in payload.hard_gates]
        if payload.hard_gates is not None
        else [dict(item) for item in (suite.hard_gates or [])]
    )
    _validate_evaluator_specs(evaluators, hard_gates)

    existing_versions = await _versions_by_suite(session, [suite.id])
    rows = existing_versions.get(suite.id) or []
    if not rows:
        legacy = make_suite_version(suite, revision=1, version_label=suite.version_label)
        session.add(legacy)
        await session.flush()
        rows = [legacy]
    latest = rows[-1]
    previous_hash = latest.content_hash
    previous_label = latest.version_label

    for field in ("name", "description", "category", "version_label", "pass_threshold", "status"):
        if field in changes and changes[field] is not None:
            setattr(suite, field, changes[field])
    if "dataset_version_id" in changes:
        dataset_version_id = changes["dataset_version_id"]
        _, case_count = await _dataset_payload(session, dataset_version_id)
        suite.dataset_version_id = dataset_version_id
        suite.case_count = case_count
    suite.evaluators = evaluators
    suite.hard_gates = hard_gates
    await session.flush()

    snapshot = {
        "name": suite.name,
        "description": suite.description,
        "category": suite.category,
        "dataset_version_id": suite.dataset_version_id,
        "evaluators": suite.evaluators,
        "hard_gates": suite.hard_gates,
        "pass_threshold": suite.pass_threshold,
        "case_count": suite.case_count,
    }
    new_hash = content_hash(snapshot)
    if new_hash != previous_hash or suite.version_label != previous_label:
        next_revision = latest.revision + 1
        if suite.version_label == previous_label and new_hash != previous_hash:
            suite.version_label = next_version_label(suite.version_label, next_revision)
        session.add(
            make_suite_version(
                suite,
                revision=next_revision,
                version_label=suite.version_label,
            )
        )
        await session.flush()

    dataset_info, _ = await _dataset_payload(session, suite.dataset_version_id)
    result = _suite_to_dict(suite, dataset_info=dataset_info)
    return (await _enrich_payloads(session, [result]))[0]


async def delete_suite(session: AsyncSession, identifier: str) -> None:
    suite = await session.get(TestSuite, identifier)
    if suite is None:
        by_name = await session.scalars(select(TestSuite).where(TestSuite.name == identifier))
        suite = by_name.first()
    if suite is None:
        existing = await find_suite(session, identifier, enrich=False)
        if existing.get("built_in"):
            raise AppError(
                "Built-in test suite templates cannot be deleted.",
                code="suite_builtin_immutable",
                status_code=409,
            )
        raise AppError("Test suite was not found.", code="suite_not_found", status_code=404)
    if suite.built_in:
        raise AppError(
            "Built-in test suite templates cannot be deleted.",
            code="suite_builtin_immutable",
            status_code=409,
        )
    await session.execute(delete(TestSuiteVersion).where(TestSuiteVersion.suite_id == suite.id))
    await session.delete(suite)
    await session.flush()


async def duplicate_suite(
    session: AsyncSession,
    identifier: str,
    payload: SuiteDuplicateRequest,
) -> dict[str, Any]:
    source = await find_suite(session, identifier, enrich=False)
    name = (payload.name or f"{source['name']} Copy").strip()
    existing = await session.scalars(select(TestSuite).where(TestSuite.name == name))
    if existing.first() is not None or name.lower() in _TEMPLATE_BY_NAME:
        raise AppError(
            f"A test suite named {name!r} already exists.",
            code="suite_name_conflict",
            status_code=409,
        )
    template = _TEMPLATE_BY_ID.get(source["id"]) or _TEMPLATE_BY_NAME.get(source["name"].lower())
    dataset_version_id = source.get("dataset_version_id")
    if template is not None and not dataset_version_id:
        persisted = await session.scalars(select(TestSuite).where(TestSuite.name == source["name"]))
        row = persisted.first()
        dataset_version_id = row.dataset_version_id if row is not None else None
    suite = TestSuite(
        name=name,
        description=payload.description
        if payload.description is not None
        else source["description"],
        category=source["category"],
        version_label=source["version_label"],
        dataset_version_id=dataset_version_id,
        evaluators=[dict(item) for item in source["evaluators"]],
        hard_gates=[dict(item) for item in source["hard_gates"]],
        pass_threshold=source["pass_threshold"],
        case_count=source["case_count"],
        status="ready",
        built_in=False,
        active=True,
    )
    session.add(suite)
    await session.flush()
    session.add(make_suite_version(suite, revision=1, version_label=suite.version_label))
    await session.flush()
    dataset_info, _ = await _dataset_payload(session, suite.dataset_version_id)
    result = _suite_to_dict(suite, dataset_info=dataset_info)
    if template is not None:
        result["template_id"] = template["id"]
    return (await _enrich_payloads(session, [result]))[0]


async def resolve_suite_specs(
    session: AsyncSession,
    suite_ids: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], float, list[dict[str, Any]]]:
    """Merge evaluator specs, hard gates and thresholds across suites."""

    merged: dict[str, dict[str, Any]] = {}
    hard_gates: list[dict[str, Any]] = []
    suite_payloads: list[dict[str, Any]] = []
    pass_threshold = 0.9
    for suite_id in suite_ids:
        suite = await find_suite(session, suite_id, enrich=False)
        suite_payloads.append(suite)
        for spec in suite["evaluators"]:
            key = spec["key"]
            definition = BUILTIN_EVALUATORS[key]
            threshold = spec.get("threshold")
            if threshold is None:
                threshold = definition.default_threshold
            existing = merged.get(key)
            weight = float(spec.get("weight", 1.0))
            if existing is None:
                merged[key] = {
                    "key": key,
                    "weight": weight,
                    "threshold": threshold,
                    "operator": definition.threshold_operator,
                }
            else:
                existing["weight"] = max(float(existing["weight"]), weight)
            if definition.hard_gate and not any(
                gate["evaluator_key"] == key for gate in hard_gates
            ):
                hard_gates.append(
                    {"evaluator_key": key, "reason": f"{definition.name} is a mandatory gate"}
                )
        for gate in suite["hard_gates"]:
            gate_key = gate["evaluator_key"]
            if not any(existing["evaluator_key"] == gate_key for existing in hard_gates):
                hard_gates.append(
                    {
                        "evaluator_key": gate_key,
                        "reason": gate.get("reason") or "Hard gate failed",
                    }
                )
        pass_threshold = max(pass_threshold, float(suite["pass_threshold"]))
    return list(merged.values()), hard_gates, pass_threshold, suite_payloads
