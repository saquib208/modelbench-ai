"""Derived Test Suite metadata: data needs, dataset fit, usage and last runs."""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.database.models import Dataset, DatasetVersion, Experiment, Report, TestCase

REQUIREMENT_LABELS: dict[str, str] = {
    "reference_answer": "Reference answer",
    "expected_output": "Expected output",
    "context": "RAG context",
    "grounding": "Context or reference",
    "expected_tool_calls": "Expected tool calls",
    "expected_behavior": "Expected behavior",
    "assertions": "Assertions / constraints",
    "schema": "JSON schema",
}

EVALUATOR_REQUIREMENTS: dict[str, tuple[str, ...]] = {
    "accuracy": ("reference_answer",),
    "semantic_similarity": ("reference_answer",),
    "exact_match": ("expected_output",),
    "numeric_tolerance": ("expected_output",),
    "context_recall": ("context", "reference_answer"),
    "faithfulness": ("context",),
    "hallucination": ("grounding",),
    "citation_verification": ("context",),
    "schema_validation": ("schema",),
    "tool_call_match": ("expected_tool_calls",),
    "rule_based": ("assertions",),
    "refusal_evaluation": ("expected_behavior",),
    "g_eval": ("reference_answer",),
    "answer_relevancy": ("expected_behavior",),
    "contextual_precision": ("context", "reference_answer"),
    "contextual_relevancy": ("context",),
    "summarization": ("reference_answer",),
    "json_correctness": ("schema",),
    "tool_correctness": ("expected_tool_calls",),
    "task_completion": ("expected_behavior",),
    "prompt_alignment": ("assertions",),
    "role_adherence": ("expected_behavior",),
}

PROFILE_FIELD_LABELS: dict[str, str] = {
    "prompt": "Prompt",
    "reference_answer": "Reference answer",
    "expected_output": "Expected output",
    "context": "Retrieved context",
    "expected_behavior": "Expected behavior",
    "expected_tool_calls": "Expected tool calls",
    "assertions": "Assertions / constraints",
    "schema": "JSON schema",
}

_STOPWORDS = {
    "a",
    "an",
    "and",
    "for",
    "of",
    "the",
    "to",
    "suite",
    "eval",
    "test",
    "tests",
}


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict, tuple, set)):
        return len(value) > 0
    return True


def evaluator_keys(evaluators: list[Any]) -> list[str]:
    keys: list[str] = []
    for item in evaluators or []:
        key = item.get("key") if isinstance(item, dict) else item
        if key and str(key) not in keys:
            keys.append(str(key))
    return keys


def requirement_keys_for(evaluators: list[Any]) -> list[str]:
    keys: list[str] = []
    for evaluator_key in evaluator_keys(evaluators):
        for requirement in EVALUATOR_REQUIREMENTS.get(evaluator_key, ()):
            if requirement not in keys:
                keys.append(requirement)
    return keys


def data_requirements_for(evaluators: list[Any]) -> list[dict[str, str]]:
    return [
        {"key": key, "label": REQUIREMENT_LABELS[key]}
        for key in requirement_keys_for(evaluators)
        if key in REQUIREMENT_LABELS
    ]


def _case_has_assertions(case: TestCase) -> bool:
    if _has_value(case.constraints):
        return True
    metadata = case.extra_metadata or {}
    for key in (
        "assertions",
        "assert",
        "constraints",
        "pattern",
        "required_terms",
        "forbidden_terms",
    ):
        if _has_value(metadata.get(key)):
            return True
    return (
        _has_value(case.expected_behavior)
        or _has_value(case.expected_output)
        or _has_value(case.reference_answer)
    )


def _case_has_schema(case: TestCase) -> bool:
    metadata = case.extra_metadata or {}
    if isinstance(metadata.get("schema"), dict):
        return True
    for constraint in case.constraints or []:
        if not isinstance(constraint, dict):
            continue
        if isinstance(constraint.get("schema"), dict):
            return True
        kind = str(constraint.get("type") or constraint.get("kind") or "").lower()
        if kind in {"schema", "json-schema", "jsonschema"}:
            return True
    return isinstance(case.expected_output, dict)


def build_dataset_profile(
    dataset: Dataset,
    version: DatasetVersion,
    cases: list[TestCase],
) -> dict[str, Any]:
    counts = {key: 0 for key in PROFILE_FIELD_LABELS}
    for case in cases:
        if _has_value(case.input):
            counts["prompt"] += 1
        if _has_value(case.reference_answer):
            counts["reference_answer"] += 1
        if _has_value(case.expected_output):
            counts["expected_output"] += 1
        if _has_value(case.context):
            counts["context"] += 1
        if _has_value(case.expected_behavior):
            counts["expected_behavior"] += 1
        if _has_value(case.expected_tool_calls):
            counts["expected_tool_calls"] += 1
        if _case_has_assertions(case):
            counts["assertions"] += 1
        if _case_has_schema(case):
            counts["schema"] += 1
    met = {
        "reference_answer": counts["reference_answer"] > 0,
        "expected_output": counts["expected_output"] > 0 or counts["reference_answer"] > 0,
        "context": counts["context"] > 0,
        "grounding": (
            counts["context"] > 0 or counts["reference_answer"] > 0 or counts["expected_output"] > 0
        ),
        "expected_tool_calls": counts["expected_tool_calls"] > 0,
        "expected_behavior": counts["expected_behavior"] > 0,
        "assertions": counts["assertions"] > 0,
        "schema": counts["schema"] > 0,
    }
    return {
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        "dataset_category": dataset.category,
        "dataset_version_id": version.id,
        "version_label": version.version_label,
        "case_count": version.test_case_count,
        "field_counts": counts,
        "met": met,
    }


async def load_dataset_profiles(
    session: AsyncSession,
    *,
    version_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Build profiles for the latest version of each dataset or exact versions."""

    rows = (
        await session.execute(
            select(DatasetVersion, Dataset)
            .join(Dataset, DatasetVersion.dataset_id == Dataset.id)
            .order_by(Dataset.name.asc(), DatasetVersion.version.desc())
        )
    ).all()
    selected: list[tuple[Dataset, DatasetVersion]] = []
    if version_ids is not None:
        for version, dataset in rows:
            if version.id in version_ids:
                selected.append((dataset, version))
    else:
        seen: set[str] = set()
        for version, dataset in rows:
            if dataset.id in seen:
                continue
            seen.add(dataset.id)
            selected.append((dataset, version))
    if not selected:
        return []
    selected_ids = [version.id for _, version in selected]
    case_rows = (
        await session.scalars(select(TestCase).where(TestCase.dataset_version_id.in_(selected_ids)))
    ).all()
    grouped: dict[str, list[TestCase]] = {version_id: [] for version_id in selected_ids}
    for case in case_rows:
        grouped.setdefault(case.dataset_version_id, []).append(case)
    return [
        build_dataset_profile(dataset, version, grouped.get(version.id, []))
        for dataset, version in selected
    ]


def _tokens(value: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", value.lower())
        if token not in _STOPWORDS and len(token) > 1
    }


def _derived_run_status(experiment: Experiment) -> str:
    status = (experiment.status or "").lower()
    summary = experiment.summary or {}
    outcome = str(summary.get("outcome") or "").lower()
    if status == "failed":
        return "error"
    if status in {"queued", "running", "cancelling"}:
        return "running"
    if status == "cancelled":
        return "cancelled"
    if status == "completed":
        if summary.get("gate_passed") is False or outcome == "failed":
            return "failing"
        if outcome in {"incomplete", "needs_review"} or not summary:
            return "needs_review"
        if outcome == "passed":
            return "passing"
        return "needs_review"
    return "not_run"


def _last_run_payload(
    experiment: Experiment,
    report: Report | None,
) -> dict[str, Any]:
    summary = dict(experiment.summary or {})
    return {
        "experiment_id": experiment.id,
        "name": experiment.name,
        "code": experiment.code,
        "status": experiment.status,
        "run_status": _derived_run_status(experiment),
        "outcome": summary.get("outcome"),
        "quality_score": summary.get("quality_score"),
        "pass_rate": summary.get("pass_rate"),
        "gate_passed": summary.get("gate_passed"),
        "completed_at": (
            experiment.completed_at.isoformat() if experiment.completed_at is not None else None
        ),
        "created_at": experiment.created_at.isoformat() if experiment.created_at else None,
        "report_id": report.id if report is not None else None,
        "report_title": report.title if report is not None else None,
    }


async def load_suite_usage(session: AsyncSession) -> dict[str, dict[str, Any]]:
    """Group experiments and their latest reports by referenced suite id."""

    experiments = (
        await session.scalars(
            select(Experiment).order_by(Experiment.created_at.desc(), Experiment.id.desc())
        )
    ).all()
    reports = (
        await session.scalars(
            select(Report)
            .where(Report.experiment_id.is_not(None))
            .order_by(Report.created_at.desc())
        )
    ).all()
    report_by_experiment: dict[str, Report] = {}
    for report in reports:
        if report.experiment_id and report.experiment_id not in report_by_experiment:
            report_by_experiment[report.experiment_id] = report
    usage: dict[str, dict[str, Any]] = {}
    for experiment in experiments:
        config = experiment.config or {}
        seen_suites: set[str] = set()
        for suite_ref in config.get("suites") or []:
            if not isinstance(suite_ref, dict):
                continue
            suite_id = str(suite_ref.get("id") or "")
            if not suite_id or suite_id in seen_suites:
                continue
            seen_suites.add(suite_id)
            entry = usage.setdefault(
                suite_id,
                {"usage_count": 0, "last_run": None, "suite_version_label": None},
            )
            if (experiment.status or "").lower() == "created":
                continue
            entry["usage_count"] += 1
            if entry["last_run"] is None:
                entry["suite_version_label"] = suite_ref.get("version_label")
                entry["last_run"] = _last_run_payload(
                    experiment,
                    report_by_experiment.get(experiment.id),
                )
    return usage


def recommendation_for_suite(
    suite: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    requirement_keys = requirement_keys_for(suite.get("evaluators") or [])
    met = profile.get("met") or {}
    missing = [
        REQUIREMENT_LABELS[key]
        for key in requirement_keys
        if key in REQUIREMENT_LABELS and not met.get(key)
    ]
    compatible = not missing
    coverage = (
        1.0
        if not requirement_keys
        else (len(requirement_keys) - len(missing)) / len(requirement_keys)
    )
    hint = str(suite.get("dataset_hint") or "").strip().lower()
    dataset_name = str(profile.get("dataset_name") or "").strip().lower()
    hint_score = 0.0
    if hint and dataset_name:
        if hint == dataset_name:
            hint_score = 1.0
        elif hint in dataset_name or dataset_name in hint:
            hint_score = 0.7
        else:
            hint_tokens = _tokens(hint)
            dataset_tokens = _tokens(dataset_name)
            if hint_tokens and dataset_tokens:
                hint_score = len(hint_tokens & dataset_tokens) / len(hint_tokens | dataset_tokens)
    suite_context = f"{suite.get('name', '')} {suite.get('category', '')}"
    dataset_context = f"{profile.get('dataset_name', '')} {profile.get('dataset_category', '')}"
    suite_tokens = _tokens(suite_context)
    dataset_tokens = _tokens(dataset_context)
    category_score = (
        len(suite_tokens & dataset_tokens) / len(suite_tokens | dataset_tokens)
        if suite_tokens and dataset_tokens
        else 0.0
    )
    raw_score = 100 * (0.55 * coverage + 0.25 * hint_score + 0.20 * category_score)
    score = round(raw_score if compatible else min(raw_score, 55))
    if missing:
        reason = f"Needs {', '.join(missing)}"
    elif hint_score >= 0.7:
        reason = "Matches this dataset and all required fields"
    elif not requirement_keys:
        reason = "No special case fields required"
    elif hint_score > 0 or category_score > 0:
        reason = "All required case fields are present and topic matches"
    else:
        reason = "All required case fields are present"
    return {
        "compatible": compatible,
        "score": max(0, min(100, score)),
        "missing_fields": missing,
        "reason": reason,
        "hint_matched": hint_score >= 0.7,
    }


def recommendation_with_dataset(
    suite: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    recommendation = recommendation_for_suite(suite, profile)
    return {
        **recommendation,
        "dataset_id": profile["dataset_id"],
        "dataset_name": profile["dataset_name"],
        "dataset_version_id": profile["dataset_version_id"],
        "version_label": profile["version_label"],
        "case_count": profile["case_count"],
    }


def dataset_recommendations_for_suite(
    suite: dict[str, Any],
    profiles: list[dict[str, Any]],
    *,
    limit: int = 3,
) -> list[dict[str, Any]]:
    items = [recommendation_with_dataset(suite, profile) for profile in profiles]
    items.sort(
        key=lambda item: (
            1 if item["compatible"] else 0,
            item["score"],
            item["case_count"],
        ),
        reverse=True,
    )
    return items[:limit]
