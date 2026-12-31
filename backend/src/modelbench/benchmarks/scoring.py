"""Weighted metric aggregation, hard gates and statistical helpers."""

from __future__ import annotations

import math
from typing import Any

from modelbench.evaluators.registry import BUILTIN_EVALUATORS

HARD_GATE_CATEGORIES = {"safety", "security", "privacy"}


def percentile(values: list[float], quantile: float) -> float | None:
    """Return an interpolated percentile without external dependencies."""

    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    position = (len(ordered) - 1) * quantile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return round(ordered[lower], 2)
    fraction = position - lower
    value = ordered[lower] + (ordered[upper] - ordered[lower]) * fraction
    return round(value, 2)


def _round(value: float | None, digits: int = 4) -> float | None:
    return round(value, digits) if value is not None else None


def _usage_from_execution(execution: dict[str, Any]) -> dict[str, int | None]:
    response = execution.get("response")
    if not isinstance(response, dict):
        return {"input_tokens": None, "output_tokens": None, "total_tokens": None}
    usage = response.get("usage")
    if not isinstance(usage, dict):
        return {"input_tokens": None, "output_tokens": None, "total_tokens": None}
    input_tokens = usage.get("input_tokens")
    output_tokens = usage.get("output_tokens")
    total_tokens = usage.get("total_tokens")
    return {
        "input_tokens": input_tokens if isinstance(input_tokens, int) else None,
        "output_tokens": output_tokens if isinstance(output_tokens, int) else None,
        "total_tokens": total_tokens if isinstance(total_tokens, int) else None,
    }


def _is_hard_gate(
    evaluation: dict[str, Any],
    hard_gate_keys: set[str],
) -> bool:
    if evaluation["evaluator_key"] in hard_gate_keys:
        return True
    for attribute in ("category", "case_category"):
        category = str(evaluation.get(attribute) or "").lower()
        if category in HARD_GATE_CATEGORIES:
            return True
    severity = str(evaluation.get("severity") or "").lower()
    return severity == "critical"


def _quality_contribution(evaluation: dict[str, Any]) -> float:
    raw_score = float(evaluation.get("score", 0.0))
    key = evaluation.get("evaluator_key")
    definition = BUILTIN_EVALUATORS.get(str(key))
    operator = definition.threshold_operator if definition is not None else "gte"
    if operator == "lte":
        return max(0.0, min(1.0, 1.0 - raw_score))
    return max(0.0, min(1.0, raw_score))


def compute_metrics(
    executions: list[dict[str, Any]],
    evaluations: list[dict[str, Any]],
    *,
    evaluator_weights: dict[str, float] | None = None,
    hard_gate_keys: set[str] | None = None,
    pass_threshold: float = 0.9,
    include_target_breakdown: bool = True,
) -> dict[str, Any]:
    """Aggregate execution outcomes and evaluator results.

    ``executions`` are plain dictionaries with keys ``target_id``/``target_label``,
    ``status``, ``duration_ms``, ``response`` and ``error``. ``evaluations`` are
    plain dictionaries matching the persisted evaluation columns plus optional
    ``target_id`` and ``severity``.
    """

    weights = evaluator_weights or {}
    gate_keys = {key.lower() for key in (hard_gate_keys or set())}
    valid_evals = [ev for ev in evaluations if ev.get("verdict") != "error"]
    error_evals = [ev for ev in evaluations if ev.get("verdict") == "error"]
    failed_evals = [ev for ev in valid_evals if ev.get("verdict") == "fail" or not ev.get("passed")]
    failed_ids = {id(ev) for ev in failed_evals}
    passed_evals = [ev for ev in valid_evals if id(ev) not in failed_ids]

    weighted_numerator = 0.0
    weighted_denominator = 0.0
    for evaluation in valid_evals:
        key = str(evaluation.get("evaluator_key"))
        weight = float(weights.get(key, 1.0))
        weighted_numerator += _quality_contribution(evaluation) * weight
        weighted_denominator += weight
    quality_score = weighted_numerator / weighted_denominator if weighted_denominator > 0 else None

    hard_gate_failures: list[dict[str, Any]] = []
    for evaluation in failed_evals:
        if _is_hard_gate(evaluation, gate_keys):
            hard_gate_failures.append(
                {
                    "evaluation_id": evaluation.get("id"),
                    "execution_id": evaluation.get("execution_id"),
                    "evaluator_key": evaluation.get("evaluator_key"),
                    "evaluator_name": evaluation.get("evaluator_name"),
                    "score": evaluation.get("score"),
                    "threshold": evaluation.get("threshold"),
                    "label": evaluation.get("label"),
                    "rationale": evaluation.get("rationale"),
                    "severity": evaluation.get("severity"),
                    "category": evaluation.get("category"),
                }
            )
    gate_passed = not hard_gate_failures

    completed_statuses = {"completed"}
    completed_executions = [ex for ex in executions if ex.get("status") in completed_statuses]
    error_executions = [ex for ex in executions if ex.get("status") == "error"]
    cancelled_executions = [ex for ex in executions if ex.get("status") == "cancelled"]
    attempted = len(completed_executions) + len(error_executions)

    pass_rate = len(passed_evals) / len(valid_evals) if valid_evals else None

    latencies = [
        float(ex["duration_ms"])
        for ex in executions
        if ex.get("duration_ms") is not None and ex.get("status") in {"completed", "error"}
    ]
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else None

    usage_reported = 0
    input_total = 0
    output_total = 0
    total_total = 0
    for execution in completed_executions:
        usage = _usage_from_execution(execution)
        if usage["input_tokens"] is not None and usage["output_tokens"] is not None:
            usage_reported += 1
            input_total += usage["input_tokens"]
            output_total += usage["output_tokens"]
            total_total += (
                usage["total_tokens"]
                if usage["total_tokens"] is not None
                else usage["input_tokens"] + usage["output_tokens"]
            )
    usage_coverage = usage_reported / len(completed_executions) if completed_executions else 0.0
    full_usage = bool(completed_executions) and usage_reported == len(completed_executions)
    total_tokens = total_total if full_usage else None
    input_tokens = input_total if full_usage else None
    output_tokens = output_total if full_usage else None

    costs: list[float] = []
    cost_available = bool(completed_executions)
    for execution in completed_executions:
        response = execution.get("response")
        cost = response.get("cost_estimate_usd") if isinstance(response, dict) else None
        if isinstance(cost, (int, float)):
            costs.append(float(cost))
        else:
            cost_available = False
    estimated_cost = round(sum(costs), 8) if cost_available and costs else None

    if valid_evals:
        if not gate_passed:
            outcome = "failed"
        elif quality_score is not None and quality_score >= pass_threshold:
            outcome = "passed"
        else:
            outcome = "failed"
    else:
        outcome = "incomplete"

    summary: dict[str, Any] = {
        "quality_score": _round(quality_score),
        "quality_score_pct": _round(quality_score * 100 if quality_score is not None else None, 1),
        "pass_rate": _round(pass_rate),
        "pass_rate_pct": _round(pass_rate * 100 if pass_rate is not None else None, 1),
        "evaluations_total": len(evaluations),
        "evaluations_valid": len(valid_evals),
        "evaluations_passed": len(passed_evals),
        "evaluations_failed": len(failed_evals),
        "evaluator_errors": len(error_evals),
        "executions_total": len(executions),
        "executions_completed": len(completed_executions),
        "executions_failed": len(error_executions),
        "executions_cancelled": len(cancelled_executions),
        "executions_attempted": attempted,
        "gate_passed": gate_passed,
        "hard_gate_failures": hard_gate_failures,
        "pass_threshold": pass_threshold,
        "outcome": outcome,
        "avg_latency_ms": avg_latency,
        "p50_latency_ms": percentile(latencies, 0.5),
        "p95_latency_ms": percentile(latencies, 0.95),
        "usage_coverage": round(usage_coverage, 4),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "estimated_cost_usd": estimated_cost,
        "cost_label": "estimated" if estimated_cost is not None else None,
        "cost_note": (
            "Estimated from provider-reported token usage and configured pricing."
            if estimated_cost is not None
            else (
                "No cost estimate: provider usage or pricing is incomplete."
                if completed_executions
                else None
            )
        ),
        "partial": bool(cancelled_executions)
        or (len(completed_executions) + len(error_executions) < len(executions)),
    }
    summary["by_evaluator"] = _evaluator_breakdown(valid_evals, error_evals, weights)
    if include_target_breakdown:
        summary["by_target"] = _target_breakdown(
            executions,
            valid_evals,
            error_evals,
            evaluator_weights=weights,
            hard_gate_keys=gate_keys,
            pass_threshold=pass_threshold,
        )
    return summary


def _evaluator_breakdown(
    valid_evals: list[dict[str, Any]],
    error_evals: list[dict[str, Any]],
    weights: dict[str, float],
) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for evaluation in valid_evals:
        grouped.setdefault(str(evaluation.get("evaluator_key")), []).append(evaluation)
    errors_by_key: dict[str, int] = {}
    for evaluation in error_evals:
        key = str(evaluation.get("evaluator_key"))
        errors_by_key[key] = errors_by_key.get(key, 0) + 1
    rows: list[dict[str, Any]] = []
    for key, evaluations in sorted(grouped.items()):
        scores = [float(ev["score"]) for ev in evaluations]
        passed = sum(1 for ev in evaluations if ev.get("passed"))
        definition = BUILTIN_EVALUATORS.get(key)
        rows.append(
            {
                "evaluator_key": key,
                "evaluator_name": evaluations[0].get("evaluator_name") or key,
                "category": evaluations[0].get("category"),
                "engine_type": evaluations[0].get("engine_type"),
                "weight": float(weights.get(key, 1.0)),
                "threshold": evaluations[0].get("threshold"),
                "threshold_operator": definition.threshold_operator if definition else "gte",
                "avg_score": round(sum(scores) / len(scores), 4),
                "min_score": round(min(scores), 4),
                "max_score": round(max(scores), 4),
                "passed": passed,
                "failed": len(evaluations) - passed,
                "total": len(evaluations),
                "errors": errors_by_key.get(key, 0),
                "pass_rate": round(passed / len(evaluations), 4),
            }
        )
    for key, count in sorted(errors_by_key.items()):
        if key in grouped:
            continue
        definition = BUILTIN_EVALUATORS.get(key)
        rows.append(
            {
                "evaluator_key": key,
                "evaluator_name": definition.name if definition else key,
                "category": definition.category if definition else None,
                "engine_type": definition.engine_type if definition else None,
                "weight": float(weights.get(key, 1.0)),
                "threshold": definition.default_threshold if definition else None,
                "threshold_operator": definition.threshold_operator if definition else "gte",
                "avg_score": None,
                "min_score": None,
                "max_score": None,
                "passed": 0,
                "failed": 0,
                "total": 0,
                "errors": count,
                "pass_rate": None,
            }
        )
    return rows


def _target_breakdown(
    executions: list[dict[str, Any]],
    valid_evals: list[dict[str, Any]],
    error_evals: list[dict[str, Any]],
    *,
    evaluator_weights: dict[str, float],
    hard_gate_keys: set[str],
    pass_threshold: float,
) -> list[dict[str, Any]]:
    execution_target = {ex["id"]: ex.get("target_id") for ex in executions if ex.get("id")}
    labels = {ex.get("target_id"): ex.get("target_label") for ex in executions}
    target_ids: list[str] = []
    for execution in executions:
        target_id = execution.get("target_id")
        if target_id is not None and target_id not in target_ids:
            target_ids.append(str(target_id))
    rows: list[dict[str, Any]] = []
    for target_id in target_ids:
        target_executions = [ex for ex in executions if ex.get("target_id") == target_id]
        target_evals = [
            ev for ev in valid_evals if execution_target.get(ev.get("execution_id")) == target_id
        ]
        target_errors = [
            ev for ev in error_evals if execution_target.get(ev.get("execution_id")) == target_id
        ]
        metrics = compute_metrics(
            target_executions,
            target_evals + target_errors,
            evaluator_weights=evaluator_weights,
            hard_gate_keys=hard_gate_keys,
            pass_threshold=pass_threshold,
            include_target_breakdown=False,
        )
        metrics["target_id"] = target_id
        metrics["target_label"] = labels.get(target_id) or target_id
        rows.append(metrics)
    return rows
