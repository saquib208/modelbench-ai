"""Controlled experiment comparison with mismatch warnings."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.core.exceptions import AppError
from modelbench.database.models import (
    Evaluation,
    Execution,
    Experiment,
    ExperimentTarget,
    TestCase,
)
from modelbench.experiments.service import experiment_to_dict, find_experiment


def _target_metrics_from_summary(
    experiment: Experiment, summary: dict[str, Any]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in summary.get("by_target") or []:
        rows.append(
            {
                "experiment_id": experiment.id,
                "experiment_name": experiment.name,
                "target_key": f"{experiment.id}:{item.get('target_id')}",
                "target_id": item.get("target_id"),
                "target_label": item.get("target_label") or item.get("target_id"),
                "quality_score": item.get("quality_score"),
                "pass_rate": item.get("pass_rate"),
                "avg_latency_ms": item.get("avg_latency_ms"),
                "p50_latency_ms": item.get("p50_latency_ms"),
                "p95_latency_ms": item.get("p95_latency_ms"),
                "estimated_cost_usd": item.get("estimated_cost_usd"),
                "total_tokens": item.get("total_tokens"),
                "gate_passed": item.get("gate_passed"),
                "outcome": item.get("outcome"),
                "hard_gate_failures": len(item.get("hard_gate_failures") or []),
                "executions_completed": item.get("executions_completed"),
                "executions_failed": item.get("executions_failed"),
                "by_evaluator": item.get("by_evaluator") or [],
            }
        )
    if rows:
        return rows
    summary_metrics = summary if summary else {}
    return [
        {
            "experiment_id": experiment.id,
            "experiment_name": experiment.name,
            "target_key": f"{experiment.id}:{experiment.id}",
            "target_id": experiment.id,
            "target_label": experiment.name,
            "quality_score": summary_metrics.get("quality_score"),
            "pass_rate": summary_metrics.get("pass_rate"),
            "avg_latency_ms": summary_metrics.get("avg_latency_ms"),
            "p50_latency_ms": summary_metrics.get("p50_latency_ms"),
            "p95_latency_ms": summary_metrics.get("p95_latency_ms"),
            "estimated_cost_usd": summary_metrics.get("estimated_cost_usd"),
            "total_tokens": summary_metrics.get("total_tokens"),
            "gate_passed": summary_metrics.get("gate_passed"),
            "outcome": summary_metrics.get("outcome"),
            "hard_gate_failures": len(summary_metrics.get("hard_gate_failures") or []),
            "executions_completed": summary_metrics.get("executions_completed"),
            "executions_failed": summary_metrics.get("executions_failed"),
            "by_evaluator": summary_metrics.get("by_evaluator") or [],
        }
    ]


def _config_signature(experiment: Experiment) -> dict[str, Any]:
    config = dict(experiment.config or {})
    return {
        "dataset_version_id": experiment.dataset_version_id,
        "evaluators": [
            {
                "key": spec.get("key"),
                "weight": spec.get("weight"),
                "threshold": spec.get("threshold"),
            }
            for spec in (config.get("evaluators") or [])
        ],
        "temperature": config.get("temperature"),
        "repetitions": config.get("repetitions"),
        "pass_threshold": config.get("pass_threshold"),
    }


async def build_comparison(
    session: AsyncSession,
    experiment_identifiers: list[str],
) -> dict[str, Any]:
    if len(experiment_identifiers) < 2:
        raise AppError(
            "Select at least two experiments to compare.",
            code="comparison_requires_two_experiments",
            status_code=422,
            details=[
                {"field": "experiment_ids", "message": "At least two experiments are required."}
            ],
        )
    experiments: list[Experiment] = []
    for identifier in experiment_identifiers:
        experiment = await find_experiment(session, identifier)
        if experiment not in experiments:
            experiments.append(experiment)
    warnings: list[dict[str, Any]] = []
    signatures = [_config_signature(experiment) for experiment in experiments]
    baseline_signature = signatures[0]
    for index, experiment in enumerate(experiments[1:], start=1):
        signature = signatures[index]
        if signature["dataset_version_id"] != baseline_signature["dataset_version_id"]:
            warnings.append(
                {
                    "code": "dataset_mismatch",
                    "severity": "high",
                    "message": (
                        f"{experiment.name} uses a different dataset version than "
                        f"{experiments[0].name}."
                    ),
                    "experiment_ids": [experiments[0].id, experiment.id],
                }
            )
        if signature["evaluators"] != baseline_signature["evaluators"]:
            warnings.append(
                {
                    "code": "evaluator_mismatch",
                    "severity": "medium",
                    "message": (
                        f"{experiment.name} uses different evaluator configuration than "
                        f"{experiments[0].name}."
                    ),
                    "experiment_ids": [experiments[0].id, experiment.id],
                }
            )
        if signature["temperature"] != baseline_signature["temperature"]:
            warnings.append(
                {
                    "code": "generation_mismatch",
                    "severity": "medium",
                    "message": (
                        f"{experiment.name} uses temperature {signature['temperature']} vs "
                        f"{baseline_signature['temperature']}."
                    ),
                    "experiment_ids": [experiments[0].id, experiment.id],
                }
            )
        if signature["pass_threshold"] != baseline_signature["pass_threshold"]:
            warnings.append(
                {
                    "code": "threshold_mismatch",
                    "severity": "medium",
                    "message": f"{experiment.name} uses a different pass threshold.",
                    "experiment_ids": [experiments[0].id, experiment.id],
                }
            )
    enriched = [
        await experiment_to_dict(session, experiment, include_workflow=False)
        for experiment in experiments
    ]
    columns: list[dict[str, Any]] = []
    for experiment in experiments:
        summary = dict(experiment.summary or {})
        for item in _target_metrics_from_summary(experiment, summary):
            if not summary:
                # No persisted results yet: include the column with null metrics.
                targets = list(
                    (
                        await session.scalars(
                            select(ExperimentTarget).where(
                                ExperimentTarget.experiment_id == experiment.id
                            )
                        )
                    ).all()
                )
                for target in targets:
                    columns.append(
                        {
                            **item,
                            "target_key": f"{experiment.id}:{target.id}",
                            "target_id": target.id,
                            "target_label": target.label,
                        }
                    )
            else:
                columns.append(item)
    # Deduplicate target columns by target_key.
    unique_columns: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for column in columns:
        if column["target_key"] in seen_keys:
            continue
        seen_keys.add(column["target_key"])
        unique_columns.append(column)
    columns = unique_columns

    # Build per-test-case matrix.
    experiment_ids = [experiment.id for experiment in experiments]
    executions = list(
        (
            await session.scalars(
                select(Execution).where(Execution.experiment_id.in_(experiment_ids))
            )
        ).all()
    )
    targets_by_experiment: dict[str, dict[str, ExperimentTarget]] = {}
    for experiment_id in experiment_ids:
        target_rows = list(
            (
                await session.scalars(
                    select(ExperimentTarget).where(ExperimentTarget.experiment_id == experiment_id)
                )
            ).all()
        )
        targets_by_experiment[experiment_id] = {target.id: target for target in target_rows}
    evaluation_rows = list(
        (
            await session.scalars(
                select(Evaluation).where(Evaluation.experiment_id.in_(experiment_ids))
            )
        ).all()
    )
    evals_by_execution: dict[str, list[Evaluation]] = {}
    for evaluation in evaluation_rows:
        evals_by_execution.setdefault(evaluation.execution_id, []).append(evaluation)
    case_ids = {execution.test_case_id for execution in executions}
    cases: dict[str, TestCase] = {}
    if case_ids:
        case_rows = await session.scalars(select(TestCase).where(TestCase.id.in_(case_ids)))
        cases = {case.id: case for case in case_rows.all()}
    matrix_map: dict[str, dict[str, Any]] = {}
    for execution in executions:
        case = cases.get(execution.test_case_id)
        case_key = case.test_id if case is not None else execution.test_case_id
        matrix_target = targets_by_experiment.get(execution.experiment_id, {}).get(
            execution.target_id
        )
        target_key = f"{execution.experiment_id}:{execution.target_id}"
        evaluations = evals_by_execution.get(execution.id, [])
        valid = [ev for ev in evaluations if ev.verdict != "error"]
        passed = bool(valid) and all(ev.passed for ev in valid)
        failed = any((ev.verdict == "fail" or not ev.passed) for ev in valid)
        score = round(sum(ev.score for ev in valid) / len(valid), 4) if valid else None
        row = matrix_map.setdefault(
            case_key,
            {
                "case_key": case_key,
                "test_id": case.test_id if case is not None else execution.test_case_id,
                "category": case.category if case is not None else "general",
                "severity": case.severity if case is not None else "medium",
                "prompt": (case.input if case is not None else None),
                "cells": {},
            },
        )
        cell = {
            "target_key": target_key,
            "target_label": matrix_target.label
            if matrix_target is not None
            else execution.target_id,
            "experiment_id": execution.experiment_id,
            "experiment_name": next(
                (
                    experiment.name
                    for experiment in experiments
                    if experiment.id == execution.experiment_id
                ),
                "",
            ),
            "execution_id": execution.id,
            "status": execution.status,
            "passed": passed if execution.status == "completed" else False,
            "failed": failed,
            "score": score,
            "latency_ms": execution.duration_ms,
            "estimated_cost_usd": (execution.response or {}).get("cost_estimate_usd")
            if isinstance(execution.response, dict)
            else None,
            "error": execution.error,
            "evaluations": [
                {
                    "id": evaluation.id,
                    "evaluator_key": evaluation.evaluator_key,
                    "evaluator_name": evaluation.evaluator_name,
                    "score": evaluation.score,
                    "passed": evaluation.passed,
                    "threshold": evaluation.threshold,
                    "verdict": evaluation.verdict,
                    "rationale": evaluation.rationale[:400],
                }
                for evaluation in evaluations
            ],
        }
        existing = row["cells"].get(target_key)
        if existing is None or (
            score is not None and (existing.get("score") is None or score < existing["score"])
        ):
            row["cells"][target_key] = cell
    matrix = sorted(
        matrix_map.values(),
        key=lambda item: (str(item.get("test_id")), str(item.get("case_key"))),
    )

    def _metric(column: dict[str, Any], key: str) -> float | None:
        value = column.get(key)
        return float(value) if isinstance(value, (int, float)) else None

    metrics = [
        "quality_score",
        "pass_rate",
        "avg_latency_ms",
        "p50_latency_ms",
        "p95_latency_ms",
        "estimated_cost_usd",
        "total_tokens",
        "gate_passed",
    ]
    leaders: dict[str, dict[str, Any]] = {}
    for metric in metrics:
        if metric in {
            "avg_latency_ms",
            "p50_latency_ms",
            "p95_latency_ms",
            "estimated_cost_usd",
            "total_tokens",
        }:
            candidates = [
                (column, _metric(column, metric))
                for column in columns
                if _metric(column, metric) is not None
            ]
            if not candidates:
                continue
            best_column, best_value = min(
                candidates, key=lambda item: (item[1], str(item[0]["target_label"]))
            )
            leaders[metric] = {
                "target_key": best_column["target_key"],
                "target_label": best_column["target_label"],
                "value": best_value,
                "direction": "lower",
            }
        elif metric == "gate_passed":
            passed_columns = [column for column in columns if column.get("gate_passed")]
            if passed_columns:
                leaders[metric] = {
                    "target_key": passed_columns[0]["target_key"],
                    "target_label": passed_columns[0]["target_label"],
                    "value": True,
                    "direction": "gate",
                    "count": len(passed_columns),
                }
        else:
            candidates = [
                (column, _metric(column, metric))
                for column in columns
                if _metric(column, metric) is not None
            ]
            if not candidates:
                continue
            best_column, best_value = max(
                candidates, key=lambda item: (item[1], str(item[0]["target_label"]))
            )
            leaders[metric] = {
                "target_key": best_column["target_key"],
                "target_label": best_column["target_label"],
                "value": best_value,
                "direction": "higher",
            }

    baseline_experiment = experiments[0]
    baseline_summary = dict(baseline_experiment.summary or {})
    deltas: list[dict[str, Any]] = []
    if baseline_summary:
        for experiment in experiments[1:]:
            summary = dict(experiment.summary or {})
            for metric in (
                "quality_score",
                "pass_rate",
                "avg_latency_ms",
                "p95_latency_ms",
                "estimated_cost_usd",
            ):
                base_value = baseline_summary.get(metric)
                candidate_value = summary.get(metric)
                if isinstance(base_value, (int, float)) and isinstance(
                    candidate_value, (int, float)
                ):
                    deltas.append(
                        {
                            "experiment_id": experiment.id,
                            "experiment_name": experiment.name,
                            "metric": metric,
                            "baseline": float(base_value),
                            "candidate": float(candidate_value),
                            "delta": round(float(candidate_value) - float(base_value), 4),
                        }
                    )
    return {
        "experiments": enriched,
        "columns": columns,
        "matrix": matrix,
        "leaders": leaders,
        "warnings": warnings,
        "controlled": len(warnings) == 0,
        "baseline_deltas": deltas,
        "generated_at": __import__("datetime").datetime.now(__import__("datetime").UTC).isoformat(),
    }
