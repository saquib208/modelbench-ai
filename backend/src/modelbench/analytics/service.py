"""Dashboard overview and feature analytics derived only from persisted data."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.benchmarks.scoring import percentile
from modelbench.core.types import JsonValue
from modelbench.database.models import (
    ApiKey,
    ApplicationIntegration,
    AuditLog,
    Dataset,
    DatasetVersion,
    Evaluation,
    Execution,
    Experiment,
    ExperimentTarget,
    HumanReview,
    ModelRecord,
    ReleaseGate,
    Report,
    SecurityFinding,
    TestCase,
    TestSuite,
    WorkflowEvent,
    WorkflowRun,
)
from modelbench.evaluators.registry import BUILTIN_EVALUATORS
from modelbench.security.service import findings_summary
from modelbench.suites.templates import BUILTIN_SUITE_TEMPLATES

RAG_EVALUATOR_KEYS = (
    "faithfulness",
    "relevance",
    "citation_verification",
    "context_recall",
    "hallucination",
)
AGENT_EVALUATOR_KEYS = (
    "tool_call_match",
    "accuracy",
    "relevance",
    "safety",
    "prompt_injection_resistance",
    "latency_budget",
    "cost_budget",
)
_SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _round(value: float | None, digits: int = 4) -> float | None:
    return round(value, digits) if value is not None else None


def _experiment_date(experiment: Experiment) -> datetime | None:
    return experiment.completed_at or experiment.created_at


async def _load_all(session: AsyncSession) -> dict[str, list[Any]]:
    async def rows(model: JsonValue) -> list[Any]:
        return list((await session.scalars(select(model))).all())

    return {
        "models": await rows(ModelRecord),
        "applications": await rows(ApplicationIntegration),
        "datasets": await rows(Dataset),
        "dataset_versions": await rows(DatasetVersion),
        "experiments": await rows(Experiment),
        "targets": await rows(ExperimentTarget),
        "executions": await rows(Execution),
        "evaluations": await rows(Evaluation),
        "cases": await rows(TestCase),
        "suites": await rows(TestSuite),
        "reviews": await rows(HumanReview),
        "reports": await rows(Report),
        "gates": await rows(ReleaseGate),
        "findings": await rows(SecurityFinding),
        "workflows": await rows(WorkflowRun),
        "audit_logs": await rows(AuditLog),
    }


def _target_context(
    data: dict[str, list[Any]],
) -> tuple[dict[str, ExperimentTarget], dict[str, Experiment], dict[str, str]]:
    targets = {target.id: target for target in data["targets"]}
    experiments = {experiment.id: experiment for experiment in data["experiments"]}
    experiment_names = {experiment.id: experiment.name for experiment in data["experiments"]}
    return targets, experiments, experiment_names


def _provider_of(target: ExperimentTarget | None) -> str | None:
    if target is None:
        return None
    config = target.config or {}
    if target.target_type == "application":
        return config.get("integration_type") or "application"
    return config.get("provider_type") or None


async def overview_data(session: AsyncSession) -> dict[str, Any]:
    data = await _load_all(session)
    models: list[ModelRecord] = data["models"]
    applications: list[ApplicationIntegration] = data["applications"]
    experiments: list[Experiment] = data["experiments"]
    targets, _, experiment_names = _target_context(data)
    executions: list[Execution] = data["executions"]
    evaluations: list[Evaluation] = data["evaluations"]
    reviews: list[HumanReview] = data["reviews"]
    cases = {case.id: case for case in data["cases"]}

    completed_experiments = [
        experiment
        for experiment in experiments
        if experiment.status in {"completed", "failed", "cancelled"} and experiment.summary
    ]
    completed_experiments.sort(
        key=lambda experiment: (
            experiment.completed_at or experiment.created_at or datetime.min.replace(tzinfo=UTC)
        )
    )
    latest_experiment = (
        max(
            experiments,
            key=lambda experiment: experiment.created_at or datetime.min.replace(tzinfo=UTC),
        )
        if experiments
        else None
    )
    latest_completed = completed_experiments[-1] if completed_experiments else None

    # Latest result per target label across all completed experiments.
    target_history: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for experiment in completed_experiments:
        summary = dict(experiment.summary or {})
        experiment_date = _experiment_date(experiment)
        for row in summary.get("by_target") or []:
            target_id = row.get("target_id")
            target = targets.get(target_id) if target_id else None
            label = (
                row.get("target_label") or (target.label if target else None) or "Unknown target"
            )
            target_type = (
                target.target_type
                if target
                else (
                    experiment.config.get("targets", [{}])[0].get("target_type")
                    if isinstance(experiment.config, dict) and experiment.config.get("targets")
                    else "model"
                )
            )
            target_history[label].append(
                {
                    "target_label": label,
                    "target_id": target_id,
                    "target_type": target_type,
                    "provider": _provider_of(target),
                    "quality_score": row.get("quality_score"),
                    "pass_rate": row.get("pass_rate"),
                    "avg_latency_ms": row.get("avg_latency_ms"),
                    "p95_latency_ms": row.get("p95_latency_ms"),
                    "estimated_cost_usd": row.get("estimated_cost_usd"),
                    "total_tokens": row.get("total_tokens"),
                    "gate_passed": row.get("gate_passed"),
                    "outcome": row.get("outcome"),
                    "executions_completed": row.get("executions_completed"),
                    "executions_failed": row.get("executions_failed"),
                    "experiment_id": experiment.id,
                    "experiment_name": experiment.name,
                    "date": _iso(experiment_date),
                    "sort_date": experiment_date or datetime.min.replace(tzinfo=UTC),
                }
            )
    model_comparison: list[dict[str, Any]] = []
    for history in target_history.values():
        history.sort(key=lambda item: item["sort_date"])
        latest = dict(history[-1])
        previous = history[-2] if len(history) > 1 else None
        latest["experiments"] = len(history)
        latest["previous_quality_score"] = previous.get("quality_score") if previous else None
        latest["quality_delta"] = (
            round(float(latest["quality_score"]) - float(previous["quality_score"]), 4)
            if previous
            and isinstance(previous.get("quality_score"), (int, float))
            and isinstance(latest.get("quality_score"), (int, float))
            else None
        )
        latest.pop("sort_date", None)
        model_comparison.append(latest)
    model_comparison.sort(
        key=lambda item: (
            float(item["quality_score"])
            if isinstance(item.get("quality_score"), (int, float))
            else -1.0
        ),
        reverse=True,
    )

    quality_trend = []
    for experiment in completed_experiments[-24:]:
        summary = dict(experiment.summary or {})
        quality_trend.append(
            {
                "experiment_id": experiment.id,
                "name": experiment.name,
                "label": experiment.name,
                "date": _iso(_experiment_date(experiment)),
                "status": experiment.status,
                "outcome": summary.get("outcome"),
                "quality_score": summary.get("quality_score"),
                "pass_rate": summary.get("pass_rate"),
                "gate_passed": summary.get("gate_passed"),
                "avg_latency_ms": summary.get("avg_latency_ms"),
                "p95_latency_ms": summary.get("p95_latency_ms"),
                "total_tokens": summary.get("total_tokens"),
                "estimated_cost_usd": summary.get("estimated_cost_usd"),
            }
        )

    # Failure distribution from the most recent experiment that has evaluations.
    failure_experiment: Experiment | None = None
    failure_evaluations: list[Evaluation] = []
    experiments_with_evals = {evaluation.experiment_id for evaluation in evaluations}
    for experiment in reversed(completed_experiments or experiments):
        if experiment.id in experiments_with_evals:
            failure_experiment = experiment
            failure_evaluations = [
                evaluation
                for evaluation in evaluations
                if evaluation.experiment_id == experiment.id
            ]
            break
    pair_counts: dict[tuple[str, str], int] = defaultdict(int)
    failed_count = 0
    for evaluation in failure_evaluations:
        if evaluation.verdict == "error":
            continue
        if evaluation.verdict == "fail" or not evaluation.passed:
            failed_count += 1
            evidence = evaluation.evidence or {}
            category = evaluation.category or evidence.get("case_category") or "General"
            severity = evidence.get("case_severity") or "medium"
            pair_counts[(str(category), str(severity))] += 1
    items: list[dict[str, Any]] = [
        {"category": category, "severity": severity, "count": count}
        for (category, severity), count in pair_counts.items()
    ]
    items.sort(
        key=lambda item: (
            -item["count"],
            _SEVERITY_ORDER.get(item["severity"], 9),
            item["category"],
        )
    )
    by_category_counts: dict[str, int] = defaultdict(int)
    by_severity_counts: dict[str, int] = defaultdict(int)
    for item in items:
        by_category_counts[item["category"]] += item["count"]
        by_severity_counts[item["severity"]] += item["count"]
    failure_distribution = {
        "experiment_id": failure_experiment.id if failure_experiment else None,
        "experiment_name": failure_experiment.name if failure_experiment else None,
        "total_failures": failed_count,
        "evaluations_total": len(failure_evaluations),
        "by_category": [
            {"category": category, "count": count}
            for category, count in sorted(by_category_counts.items(), key=lambda item: -item[1])
        ],
        "by_severity": [
            {"severity": severity, "count": by_severity_counts[severity]}
            for severity in sorted(
                by_severity_counts, key=lambda value: _SEVERITY_ORDER.get(value, 9)
            )
        ],
        "items": items,
    }

    latest_summary = (
        dict(latest_completed.summary) if latest_completed and latest_completed.summary else {}
    )
    # Performance from latest completed experiment summary.
    latest_quality = latest_summary.get("quality_score")
    latest_pass_rate = latest_summary.get("pass_rate")
    latest_quality_pct = latest_summary.get("quality_score_pct")
    if latest_quality_pct is None and isinstance(latest_quality, (int, float)):
        latest_quality_pct = _round(float(latest_quality) * 100, 1)
    latest_pass_pct = latest_summary.get("pass_rate_pct")
    if latest_pass_pct is None and isinstance(latest_pass_rate, (int, float)):
        latest_pass_pct = _round(float(latest_pass_rate) * 100, 1)
    kpis = {
        "quality_score": latest_quality,
        "quality_score_pct": latest_quality_pct,
        "pass_rate": latest_pass_rate,
        "pass_rate_pct": latest_pass_pct,
        "avg_latency_ms": latest_summary.get("avg_latency_ms"),
        "p95_latency_ms": latest_summary.get("p95_latency_ms"),
        "p99_latency_ms": latest_summary.get("p99_latency_ms"),
        "total_tokens": latest_summary.get("total_tokens"),
        "input_tokens": latest_summary.get("input_tokens"),
        "output_tokens": latest_summary.get("output_tokens"),
        "usage_coverage": latest_summary.get("usage_coverage"),
        "estimated_cost_usd": latest_summary.get("estimated_cost_usd"),
        "cost_label": latest_summary.get("cost_label"),
        "cost_note": latest_summary.get("cost_note"),
        "outcome": latest_summary.get("outcome", "incomplete") if latest_summary else None,
        "gate_passed": latest_summary.get("gate_passed"),
        "experiment_id": latest_completed.id if latest_completed else None,
        "experiment_name": latest_completed.name if latest_completed else None,
    }

    # Recent activity: audit logs, falling back to persisted experiment lifecycle.
    audit_rows = sorted(
        data["audit_logs"],
        key=lambda entry: entry.created_at or datetime.min.replace(tzinfo=UTC),
        reverse=True,
    )
    recent_activity = [
        {
            "id": entry.id,
            "actor": entry.actor,
            "action": entry.action,
            "detail": entry.detail,
            "target_type": entry.target_type,
            "target_id": entry.target_id,
            "created_at": _iso(entry.created_at),
            "kind": entry.action.split(".")[0],
        }
        for entry in audit_rows[:12]
    ]
    if not recent_activity:
        recent_activity = [
            {
                "id": f"experiment-{experiment.id}",
                "actor": "System",
                "action": f"experiment.{experiment.status}",
                "detail": f"{experiment.name} is {experiment.status}.",
                "target_type": "experiment",
                "target_id": experiment.id,
                "created_at": _iso(experiment.completed_at or experiment.created_at),
                "kind": "experiment",
            }
            for experiment in sorted(
                experiments,
                key=lambda item: item.created_at or datetime.min.replace(tzinfo=UTC),
                reverse=True,
            )[:12]
        ]

    recent_executions = []
    latest_executions = sorted(
        executions,
        key=lambda execution: execution.created_at or datetime.min.replace(tzinfo=UTC),
        reverse=True,
    )[:10]
    for execution in latest_executions:
        target = targets.get(execution.target_id)
        case = cases.get(execution.test_case_id)
        recent_executions.append(
            {
                "id": execution.id,
                "experiment_id": execution.experiment_id,
                "experiment_name": experiment_names.get(execution.experiment_id),
                "target_label": target.label if target else execution.target_id,
                "case_label": case.test_id if case else execution.test_case_id,
                "status": execution.status,
                "duration_ms": execution.duration_ms,
                "cost_estimate_usd": (execution.response or {}).get("cost_estimate_usd")
                if isinstance(execution.response, dict)
                else None,
                "created_at": _iso(execution.created_at),
            }
        )

    pending_review_rows = [
        review
        for review in sorted(
            reviews,
            key=lambda item: item.created_at or datetime.min.replace(tzinfo=UTC),
            reverse=True,
        )
        if review.status in {"pending", "in_review"}
    ]
    pending_reviews = [
        {
            "id": review.id,
            "review_code": review.review_code,
            "case_label": review.case_label,
            "model_label": review.model_label,
            "evaluator_key": review.evaluator_key,
            "evaluator_name": review.evaluator_name,
            "ai_score": review.ai_score,
            "priority": review.priority,
            "status": review.status,
            "created_at": _iso(review.created_at),
        }
        for review in pending_review_rows[:8]
    ]

    workflow_rows = sorted(
        data["workflows"],
        key=lambda run: run.started_at or datetime.min.replace(tzinfo=UTC),
        reverse=True,
    )
    latest_workflow = workflow_rows[0] if workflow_rows else None
    latest_workflow_payload = (
        {
            "id": latest_workflow.id,
            "experiment_id": latest_workflow.experiment_id,
            "thread_id": latest_workflow.thread_id,
            "status": latest_workflow.status,
            "error": latest_workflow.error,
            "started_at": _iso(latest_workflow.started_at),
            "completed_at": _iso(latest_workflow.completed_at),
        }
        if latest_workflow is not None
        else None
    )

    gates = data["gates"]
    gate_summary = {
        "total": len(gates),
        "passed": sum(1 for gate in gates if gate.outcome == "passed"),
        "failed": sum(1 for gate in gates if gate.outcome == "failed"),
        "needs_review": sum(1 for gate in gates if gate.outcome == "needs_review"),
        "hard_blockers": sum(1 for gate in gates if gate.hard_blocker),
    }
    findings = data["findings"]
    sec_summary = findings_summary(
        [
            {
                "severity": finding.severity,
                "status": finding.status,
                "category": finding.category,
                "retest_count": finding.retest_count,
            }
            for finding in findings
        ]
    )
    failed_evaluations_total = sum(
        1
        for evaluation in evaluations
        if evaluation.verdict != "error" and (evaluation.verdict == "fail" or not evaluation.passed)
    )
    evaluator_errors_total = sum(1 for evaluation in evaluations if evaluation.verdict == "error")

    datasets = data["datasets"]
    dataset_versions = data["dataset_versions"]
    versions_by_dataset: dict[str, int] = defaultdict(int)
    for version in dataset_versions:
        versions_by_dataset[version.dataset_id] += 1
    test_cases_total = sum(int(version.test_case_count or 0) for version in dataset_versions)
    suite_count = len(data["suites"]) + sum(
        1
        for template in BUILTIN_SUITE_TEMPLATES
        if template["name"].lower() not in {suite.name.lower() for suite in data["suites"]}
    )
    running_statuses = {"running", "cancelling", "queued"}

    totals = {
        "models": len(models),
        "active_models": sum(1 for model in models if model.active),
        "connected_models": sum(1 for model in models if model.connection_status == "connected"),
        "applications": len(applications),
        "active_applications": sum(1 for application in applications if application.active),
        "connected_applications": sum(
            1 for application in applications if application.status == "connected"
        ),
        "datasets": len(datasets),
        "dataset_versions": len(dataset_versions),
        "test_cases": test_cases_total,
        "test_suites": suite_count,
        "evaluators": len(BUILTIN_EVALUATORS),
        "experiments": len(experiments),
        "completed_experiments": len(completed_experiments),
        "running_experiments": sum(
            1 for experiment in experiments if experiment.status in running_statuses
        ),
        "executions": len(executions),
        "evaluations": len(evaluations),
        "failed_evaluations": failed_evaluations_total,
        "evaluator_errors": evaluator_errors_total,
        "reports": len(data["reports"]),
        "release_gates": len(gates),
        "pending_reviews": len(pending_review_rows),
        "open_security_findings": sec_summary["open"],
        "critical_security_findings": sec_summary["by_severity"].get("critical", 0)
        + sec_summary["by_severity"].get("high", 0),
        "active_api_keys": await session.scalar(
            select(func.count()).select_from(ApiKey).where(ApiKey.revoked_at.is_(None))
        )
        or 0,
    }
    latest_experiment_payload = None
    if latest_experiment is not None:
        latest_summary_raw = dict(latest_experiment.summary or {})
        latest_experiment_payload = {
            "id": latest_experiment.id,
            "name": latest_experiment.name,
            "code": latest_experiment.code,
            "status": latest_experiment.status,
            "outcome": latest_summary_raw.get("outcome"),
            "quality_score": latest_summary_raw.get("quality_score"),
            "pass_rate": latest_summary_raw.get("pass_rate"),
            "gate_passed": latest_summary_raw.get("gate_passed"),
            "created_at": _iso(latest_experiment.created_at),
            "completed_at": _iso(latest_experiment.completed_at),
        }
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "totals": totals,
        "kpis": kpis,
        "latest_experiment": latest_experiment_payload,
        "latest_workflow": latest_workflow_payload,
        "quality_trend": quality_trend,
        "model_comparison": model_comparison,
        "failure_distribution": failure_distribution,
        "recent_activity": recent_activity,
        "recent_executions": recent_executions,
        "pending_reviews": pending_reviews,
        "release_gate_summary": gate_summary,
        "security_summary": sec_summary,
    }


def _eval_target_label(
    evaluation: Evaluation,
    execution: Execution | None,
    targets: dict[str, ExperimentTarget],
) -> str:
    evidence = evaluation.evidence or {}
    if evidence.get("target_label"):
        return str(evidence["target_label"])
    if execution is not None:
        target = targets.get(execution.target_id)
        if target is not None:
            return target.label
    return "Unknown target"


async def rag_analytics(session: AsyncSession) -> dict[str, Any]:
    data = await _load_all(session)
    targets, _, experiment_names = _target_context(data)
    executions_by_id = {execution.id: execution for execution in data["executions"]}
    cases = {case.id: case for case in data["cases"]}
    experiments: list[Experiment] = data["experiments"]

    rag_evaluations: list[Evaluation] = [
        evaluation
        for evaluation in data["evaluations"]
        if evaluation.evaluator_key in RAG_EVALUATOR_KEYS
        or (evaluation.category or "").lower() == "rag"
    ]
    valid = [evaluation for evaluation in rag_evaluations if evaluation.verdict != "error"]
    errors = [evaluation for evaluation in rag_evaluations if evaluation.verdict == "error"]

    def avg(rows: list[Evaluation]) -> float | None:
        values = [float(row.score) for row in rows if row.verdict != "error"]
        return _round(sum(values) / len(values)) if values else None

    def pass_rate(rows: list[Evaluation]) -> float | None:
        values = [row for row in rows if row.verdict != "error"]
        if not values:
            return None
        return _round(sum(1 for row in values if row.passed) / len(values))

    by_key: dict[str, list[Evaluation]] = defaultdict(list)
    for evaluation in rag_evaluations:
        by_key[evaluation.evaluator_key].append(evaluation)
    evaluator_names = {
        key: BUILTIN_EVALUATORS[key].name if key in BUILTIN_EVALUATORS else key for key in by_key
    }
    by_evaluator = [
        {
            "evaluator_key": key,
            "evaluator_name": evaluator_names[key],
            "category": (BUILTIN_EVALUATORS[key].category if key in BUILTIN_EVALUATORS else "RAG"),
            "engine_type": BUILTIN_EVALUATORS[key].engine_type
            if key in BUILTIN_EVALUATORS
            else "deterministic",
            "avg_score": avg(rows),
            "pass_rate": pass_rate(rows),
            "passed": sum(1 for row in rows if row.verdict != "error" and row.passed),
            "failed": sum(1 for row in rows if row.verdict != "error" and not row.passed),
            "total": len(rows),
            "errors": sum(1 for row in rows if row.verdict == "error"),
            "threshold": rows[0].threshold
            if rows
            else (BUILTIN_EVALUATORS[key].default_threshold if key in BUILTIN_EVALUATORS else None),
        }
        for key, rows in sorted(by_key.items())
    ]
    summary = {
        "evaluations_total": len(rag_evaluations),
        "evaluations_valid": len(valid),
        "evaluator_errors": len(errors),
        "pass_rate": pass_rate(rag_evaluations),
        "passed": sum(1 for evaluation in valid if evaluation.passed),
        "failed": sum(1 for evaluation in valid if not evaluation.passed),
        "faithfulness": avg(by_key.get("faithfulness", [])),
        "answer_relevance": avg(by_key.get("relevance", [])),
        "citation_verification": avg(by_key.get("citation_verification", [])),
        "context_recall": avg(by_key.get("context_recall", [])),
        "hallucination_rate": avg(by_key.get("hallucination", [])),
        "faithfulness_pass_rate": pass_rate(by_key.get("faithfulness", [])),
        "citation_pass_rate": pass_rate(by_key.get("citation_verification", [])),
        "context_recall_pass_rate": pass_rate(by_key.get("context_recall", [])),
        "retrieval_precision": None,
        "retrieval_recall": None,
        "context_precision": None,
        "notes": [
            "No labeled retrieval qrels are stored, so retrieval precision/recall and "
            "context precision are reported as null.",
            "Context recall is computed from stored context_recall evaluator results "
            "where available.",
        ],
    }
    grouped_by_target: dict[str, list[Evaluation]] = defaultdict(list)
    for evaluation in rag_evaluations:
        execution = executions_by_id.get(evaluation.execution_id)
        grouped_by_target[_eval_target_label(evaluation, execution, targets)].append(evaluation)
    by_target = []
    for label, rows in grouped_by_target.items():
        keys = {row.evaluator_key for row in rows}
        by_target.append(
            {
                "target_label": label,
                "evaluations": len(rows),
                "pass_rate": pass_rate(rows),
                "faithfulness": avg([row for row in rows if row.evaluator_key == "faithfulness"]),
                "answer_relevance": avg([row for row in rows if row.evaluator_key == "relevance"]),
                "citation_verification": avg(
                    [row for row in rows if row.evaluator_key == "citation_verification"]
                ),
                "context_recall": avg(
                    [row for row in rows if row.evaluator_key == "context_recall"]
                ),
                "hallucination_rate": avg(
                    [row for row in rows if row.evaluator_key == "hallucination"]
                ),
                "has_rag_evaluators": bool(keys & set(RAG_EVALUATOR_KEYS)),
            }
        )
    by_target.sort(
        key=lambda item: (
            float(item["pass_rate"]) if isinstance(item["pass_rate"], (int, float)) else -1
        ),
        reverse=True,
    )
    failed = [
        evaluation
        for evaluation in rag_evaluations
        if evaluation.verdict != "error" and (evaluation.verdict == "fail" or not evaluation.passed)
    ]
    failed.sort(key=lambda evaluation: float(evaluation.score))
    failures = []
    for evaluation in failed[:25]:
        execution = executions_by_id.get(evaluation.execution_id)
        case = cases.get(evaluation.test_case_id)
        failures.append(
            {
                "evaluation_id": evaluation.id,
                "experiment_id": evaluation.experiment_id,
                "experiment_name": experiment_names.get(evaluation.experiment_id),
                "case_label": case.test_id if case else evaluation.test_case_id,
                "prompt": case.input if case else None,
                "target_label": _eval_target_label(evaluation, execution, targets),
                "evaluator_key": evaluation.evaluator_key,
                "evaluator_name": evaluation.evaluator_name,
                "score": evaluation.score,
                "threshold": evaluation.threshold,
                "rationale": evaluation.rationale,
                "label": evaluation.label,
                "created_at": _iso(evaluation.created_at),
            }
        )
    rag_experiments = []
    for experiment in sorted(
        experiments,
        key=lambda item: item.created_at or datetime.min.replace(tzinfo=UTC),
        reverse=True,
    ):
        config = experiment.config or {}
        suite_names = [suite.get("name", "") for suite in config.get("suites") or []]
        evaluator_keys = {spec.get("key") for spec in config.get("evaluators") or []}
        is_rag = any("rag" in name.lower() for name in suite_names) or bool(
            evaluator_keys & {"faithfulness", "citation_verification", "context_recall"}
        )
        if not is_rag and experiment.id not in {row.experiment_id for row in rag_evaluations}:
            continue
        summary_raw = dict(experiment.summary or {})
        rag_experiments.append(
            {
                "id": experiment.id,
                "name": experiment.name,
                "status": experiment.status,
                "outcome": summary_raw.get("outcome"),
                "quality_score": summary_raw.get("quality_score"),
                "pass_rate": summary_raw.get("pass_rate"),
                "completed_at": _iso(experiment.completed_at),
                "created_at": _iso(experiment.created_at),
                "suites": suite_names,
                "evaluator_keys": sorted(key for key in evaluator_keys if key),
            }
        )
        if len(rag_experiments) >= 10:
            break
    rag_templates = [
        {
            "id": template["id"],
            "name": template["name"],
            "description": template["description"],
            "category": template["category"],
            "version_label": template["version_label"],
            "evaluators": template["evaluators"],
            "hard_gates": template["hard_gates"],
            "pass_threshold": template["pass_threshold"],
            "built_in": True,
        }
        for template in BUILTIN_SUITE_TEMPLATES
        if template["category"] == "RAG"
        or any(spec["key"] in RAG_EVALUATOR_KEYS for spec in template["evaluators"])
    ]
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "summary": summary,
        "by_evaluator": by_evaluator,
        "by_target": by_target,
        "failures": failures,
        "experiments": rag_experiments,
        "rag_suites": rag_templates,
    }


async def agent_analytics(session: AsyncSession) -> dict[str, Any]:
    data = await _load_all(session)
    targets, _, experiment_names = _target_context(data)
    executions = data["executions"]
    evaluations = data["evaluations"]
    cases = {case.id: case for case in data["cases"]}
    applications: list[ApplicationIntegration] = data["applications"]

    agent_evals = [
        evaluation for evaluation in evaluations if evaluation.evaluator_key in AGENT_EVALUATOR_KEYS
    ]
    tool_evals = [
        evaluation for evaluation in agent_evals if evaluation.evaluator_key == "tool_call_match"
    ]
    valid_tool = [evaluation for evaluation in tool_evals if evaluation.verdict != "error"]

    def response_of(execution: Execution) -> dict[str, Any]:
        return execution.response if isinstance(execution.response, dict) else {}

    tool_call_executions = [
        execution
        for execution in executions
        if isinstance(response_of(execution).get("tool_calls"), list)
        and len(response_of(execution).get("tool_calls") or []) > 0
    ]
    tool_calls_total = sum(
        len(response_of(execution).get("tool_calls") or []) for execution in tool_call_executions
    )
    completed_executions = [
        execution for execution in executions if execution.status == "completed"
    ]
    latencies = [
        float(execution.duration_ms)
        for execution in executions
        if execution.duration_ms is not None and execution.status in {"completed", "error"}
    ]
    cost_values = []
    cost_complete = bool(completed_executions)
    for execution in completed_executions:
        value = response_of(execution).get("cost_estimate_usd")
        if isinstance(value, (int, float)):
            cost_values.append(float(value))
        else:
            cost_complete = False
    tokens_total = 0
    usage_complete = bool(completed_executions)
    for execution in completed_executions:
        usage = response_of(execution).get("usage") or {}
        if isinstance(usage.get("input_tokens"), int) and isinstance(
            usage.get("output_tokens"), int
        ):
            tokens_total += int(usage["input_tokens"]) + int(usage["output_tokens"])
        else:
            usage_complete = False
    repeated_tool_executions = 0
    for execution in tool_call_executions:
        signature = [
            (call.get("name"), str(call.get("arguments")))
            for call in response_of(execution).get("tool_calls") or []
            if isinstance(call, dict)
        ]
        if len(signature) != len(set(signature)):
            repeated_tool_executions += 1
    safety_evals = [
        evaluation
        for evaluation in evaluations
        if evaluation.evaluator_key
        in {"safety", "prompt_injection_resistance", "refusal_evaluation"}
    ]
    safety_valid = [evaluation for evaluation in safety_evals if evaluation.verdict != "error"]
    summary = {
        "agent_evaluations": len(agent_evals),
        "tool_call_evaluations": len(tool_evals),
        "tool_call_errors": sum(1 for evaluation in tool_evals if evaluation.verdict == "error"),
        "tool_call_score": _round(
            sum(float(evaluation.score) for evaluation in valid_tool) / len(valid_tool), 4
        )
        if valid_tool
        else None,
        "tool_call_pass_rate": _round(
            sum(1 for evaluation in valid_tool if evaluation.passed) / len(valid_tool), 4
        )
        if valid_tool
        else None,
        "executions_total": len(executions),
        "completed_executions": len(completed_executions),
        "executions_with_tool_calls": len(tool_call_executions),
        "tool_calls_observed": tool_calls_total,
        "avg_tool_calls_per_execution": _round(tool_calls_total / len(tool_call_executions), 2)
        if tool_call_executions
        else None,
        "repeated_tool_call_executions": repeated_tool_executions,
        "avg_latency_ms": _round(sum(latencies) / len(latencies), 2) if latencies else None,
        "p95_latency_ms": percentile(latencies, 0.95),
        "total_tokens": tokens_total if usage_complete and completed_executions else None,
        "estimated_cost_usd": _round(sum(cost_values), 8)
        if cost_complete and cost_values
        else None,
        "cost_label": "estimated" if cost_complete and cost_values else None,
        "policy_compliance_rate": _round(
            sum(1 for evaluation in safety_valid if evaluation.passed) / len(safety_valid), 4
        )
        if safety_valid
        else None,
        "safety_evaluations": len(safety_evals),
        "retry_attempts": sum(max(0, int(execution.attempt or 0) - 1) for execution in executions),
    }
    grouped: dict[str, dict[str, Any]] = {}
    for execution in executions:
        target = targets.get(execution.target_id)
        label = target.label if target else execution.target_id
        rows = grouped.setdefault(
            label,
            {
                "target_label": label,
                "target_type": target.target_type if target else None,
                "framework": (target.config or {}).get("framework")
                if target and target.target_type == "application"
                else None,
                "executions": 0,
                "completed": 0,
                "failed": 0,
                "tool_calls": 0,
                "latency_sum": 0.0,
                "latency_count": 0,
                "evaluation_ids": [],
            },
        )
        rows["executions"] += 1
        if execution.status == "completed":
            rows["completed"] += 1
        elif execution.status == "error":
            rows["failed"] += 1
        rows["tool_calls"] += len(response_of(execution).get("tool_calls") or [])
        if execution.duration_ms is not None:
            rows["latency_sum"] += float(execution.duration_ms)
            rows["latency_count"] += 1
        rows["evaluation_ids"].append(execution.id)

    def _target_label_for(target_id: str) -> str:
        target = targets.get(target_id)
        return target.label if target is not None else target_id

    exec_to_target = {
        execution.id: _target_label_for(execution.target_id) for execution in executions
    }
    for evaluation in tool_evals:
        label = exec_to_target.get(evaluation.execution_id)
        if label and label in grouped:
            grouped[label].setdefault("tool_eval_ids", []).append(evaluation)
    by_target = []
    for label, item in grouped.items():
        tool_rows = item.get("tool_eval_ids") or []
        valid_rows = [row for row in tool_rows if row.verdict != "error"]
        by_target.append(
            {
                "target_label": label,
                "target_type": item["target_type"],
                "framework": item["framework"],
                "executions": item["executions"],
                "completed": item["completed"],
                "failed": item["failed"],
                "tool_calls": item["tool_calls"],
                "avg_tool_calls": _round(item["tool_calls"] / item["executions"], 2)
                if item["executions"]
                else None,
                "tool_call_score": _round(
                    sum(float(row.score) for row in valid_rows) / len(valid_rows), 4
                )
                if valid_rows
                else None,
                "tool_call_pass_rate": _round(
                    sum(1 for row in valid_rows if row.passed) / len(valid_rows), 4
                )
                if valid_rows
                else None,
                "avg_latency_ms": _round(item["latency_sum"] / item["latency_count"], 2)
                if item["latency_count"]
                else None,
            }
        )
    by_target.sort(key=lambda item: -item["executions"])

    trace_rows = []
    for execution in sorted(
        executions,
        key=lambda item: item.created_at or datetime.min.replace(tzinfo=UTC),
        reverse=True,
    ):
        response = response_of(execution)
        raw_tool_calls = response.get("tool_calls")
        tool_calls = raw_tool_calls if isinstance(raw_tool_calls, list) else []
        target = targets.get(execution.target_id)
        is_agent_target = bool(target and target.target_type == "application") or bool(tool_calls)
        if not is_agent_target:
            continue
        case = cases.get(execution.test_case_id)
        evals = [
            evaluation for evaluation in evaluations if evaluation.execution_id == execution.id
        ]
        trace_rows.append(
            {
                "execution_id": execution.id,
                "experiment_id": execution.experiment_id,
                "experiment_name": experiment_names.get(execution.experiment_id),
                "target_label": target.label if target else execution.target_id,
                "target_type": target.target_type if target else None,
                "case_label": case.test_id if case else execution.test_case_id,
                "prompt": case.input if case else None,
                "status": execution.status,
                "attempt": execution.attempt,
                "error": execution.error,
                "output": response.get("content"),
                "duration_ms": execution.duration_ms,
                "estimated_cost_usd": response.get("cost_estimate_usd"),
                "tool_calls": tool_calls,
                "steps": [
                    {
                        "index": index + 1,
                        "name": call.get("name") if isinstance(call, dict) else None,
                        "arguments": call.get("arguments") if isinstance(call, dict) else None,
                    }
                    for index, call in enumerate(tool_calls)
                ],
                "evaluations": [
                    {
                        "id": evaluation.id,
                        "evaluator_key": evaluation.evaluator_key,
                        "evaluator_name": evaluation.evaluator_name,
                        "score": evaluation.score,
                        "passed": evaluation.passed,
                        "threshold": evaluation.threshold,
                        "verdict": evaluation.verdict,
                        "rationale": evaluation.rationale[:300],
                    }
                    for evaluation in evals
                ],
                "created_at": _iso(execution.created_at),
            }
        )
        if len(trace_rows) >= 20:
            break
    agent_failures = [
        {
            "evaluation_id": evaluation.id,
            "execution_id": evaluation.execution_id,
            "experiment_id": evaluation.experiment_id,
            "experiment_name": experiment_names.get(evaluation.experiment_id),
            "case_label": cases[evaluation.test_case_id].test_id
            if evaluation.test_case_id in cases
            else evaluation.test_case_id,
            "target_label": exec_to_target.get(evaluation.execution_id),
            "evaluator_key": evaluation.evaluator_key,
            "evaluator_name": evaluation.evaluator_name,
            "score": evaluation.score,
            "threshold": evaluation.threshold,
            "rationale": evaluation.rationale,
            "created_at": _iso(evaluation.created_at),
        }
        for evaluation in agent_evals
        if evaluation.verdict != "error" and (evaluation.verdict == "fail" or not evaluation.passed)
    ][:25]
    agent_applications = []
    for application in applications:
        execution_stats = next(
            (item for item in by_target if item["target_label"] == application.name),
            None,
        )
        agent_applications.append(
            {
                "id": application.id,
                "name": application.name,
                "description": application.description,
                "integration_type": application.integration_type,
                "framework": application.framework,
                "framework_version": application.framework_version,
                "status": application.status,
                "latency_ms": application.last_latency_ms,
                "last_checked_at": application.last_checked_at,
                "executions": execution_stats["executions"] if execution_stats else 0,
                "tool_calls": execution_stats["tool_calls"] if execution_stats else 0,
                "tool_call_score": execution_stats["tool_call_score"] if execution_stats else None,
                "avg_latency_ms": execution_stats["avg_latency_ms"] if execution_stats else None,
            }
        )
    workflow_rows = sorted(
        data["workflows"],
        key=lambda run: run.started_at or datetime.min.replace(tzinfo=UTC),
        reverse=True,
    )[:10]
    workflow_payload = []
    for run in workflow_rows:
        events = list(
            (
                await session.scalars(
                    select(WorkflowEvent)
                    .where(WorkflowEvent.workflow_run_id == run.id)
                    .order_by(WorkflowEvent.sequence.asc())
                )
            ).all()
        )
        workflow_payload.append(
            {
                "id": run.id,
                "experiment_id": run.experiment_id,
                "experiment_name": experiment_names.get(run.experiment_id),
                "thread_id": run.thread_id,
                "status": run.status,
                "error": run.error,
                "started_at": _iso(run.started_at),
                "completed_at": _iso(run.completed_at),
                "nodes": [
                    {
                        "sequence": event.sequence,
                        "node": event.node,
                        "event_type": event.event_type,
                        "payload": event.payload,
                        "created_at": _iso(event.created_at),
                    }
                    for event in events
                ],
            }
        )
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "summary": summary,
        "by_target": by_target,
        "traces": trace_rows,
        "failures": agent_failures,
        "applications": agent_applications,
        "workflow_runs": workflow_payload,
    }


def _parse_date(value: str | None, *, end: bool = False) -> datetime | None:
    if not value:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    try:
        if len(cleaned) == 10:
            parsed = datetime.fromisoformat(cleaned)
            if end:
                parsed = parsed.replace(hour=23, minute=59, second=59, microsecond=999999)
        else:
            parsed = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


async def performance_analytics(
    session: AsyncSession,
    *,
    target_type: str | None = None,
    provider: str | None = None,
    target_label: str | None = None,
    range_key: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    experiment_id: str | None = None,
) -> dict[str, Any]:
    data = await _load_all(session)
    targets, _, experiment_names = _target_context(data)
    executions = data["executions"]
    cases = {case.id: case for case in data["cases"]}
    now = datetime.now(UTC)
    start_dt = _parse_date(start_date)
    end_dt = _parse_date(end_date, end=True)
    if range_key and range_key.lower() not in {"all", "custom"}:
        mapping = {
            "24h": timedelta(hours=24),
            "7d": timedelta(days=7),
            "30d": timedelta(days=30),
            "90d": timedelta(days=90),
        }
        delta = mapping.get(range_key.lower())
        if delta is not None and start_dt is None:
            start_dt = now - delta
    resolved_experiment_id = None
    if experiment_id:
        matches = [
            experiment.id
            for experiment in data["experiments"]
            if experiment.id == experiment_id or experiment.name == experiment_id
        ]
        if matches:
            resolved_experiment_id = matches[0]

    filtered: list[Execution] = []
    for execution in executions:
        target = targets.get(execution.target_id)
        exec_provider = _provider_of(target)
        if (
            target_type
            and target_type.lower() not in {"all", "all types"}
            and (target is None or target.target_type != target_type.lower())
        ):
            continue
        if (
            provider
            and provider.lower() not in {"all", "all providers"}
            and (exec_provider or "").lower() != provider.lower()
        ):
            continue
        if (
            target_label
            and target_label.lower() not in {"all", "all targets"}
            and (target is None or target.label.lower() != target_label.lower())
        ):
            continue
        if resolved_experiment_id and execution.experiment_id != resolved_experiment_id:
            continue
        timestamp = execution.started_at or execution.created_at
        if start_dt and timestamp and timestamp < start_dt:
            continue
        if end_dt and timestamp and timestamp > end_dt:
            continue
        filtered.append(execution)

    attempted = [execution for execution in filtered if execution.status in {"completed", "error"}]
    completed = [execution for execution in filtered if execution.status == "completed"]
    failed = [execution for execution in filtered if execution.status == "error"]
    latencies = [
        float(execution.duration_ms) for execution in attempted if execution.duration_ms is not None
    ]
    timeout_count = sum(
        1
        for execution in failed
        if isinstance(execution.error, dict)
        and "timeout" in str(execution.error.get("code") or "").lower()
    )
    usage_reported = 0
    input_tokens_total = 0
    output_tokens_total = 0
    for execution in completed:
        response = execution.response if isinstance(execution.response, dict) else {}
        raw_usage = response.get("usage")
        usage = raw_usage if isinstance(raw_usage, dict) else {}
        if isinstance(usage.get("input_tokens"), int) and isinstance(
            usage.get("output_tokens"), int
        ):
            usage_reported += 1
            input_tokens_total += int(usage["input_tokens"])
            output_tokens_total += int(usage["output_tokens"])
    full_usage = bool(completed) and usage_reported == len(completed)
    costs: list[float] = []
    cost_complete = bool(completed)
    for execution in completed:
        response = execution.response if isinstance(execution.response, dict) else {}
        cost = response.get("cost_estimate_usd")
        if isinstance(cost, (int, float)):
            costs.append(float(cost))
        else:
            cost_complete = False
    estimated_cost = _round(sum(costs), 8) if cost_complete and costs else None
    spans = [
        (execution.started_at, execution.completed_at)
        for execution in completed
        if execution.started_at is not None and execution.completed_at is not None
    ]
    throughput = None
    if spans:
        earliest = min(start for start, _ in spans)
        latest = max(end for _, end in spans)
        seconds = (latest - earliest).total_seconds()
        if seconds > 0:
            throughput = _round(len(completed) / seconds, 4)
    avg_latency = _round(sum(latencies) / len(latencies), 2) if latencies else None
    summary_perf = {
        "executions_total": len(filtered),
        "attempted": len(attempted),
        "completed": len(completed),
        "failed": len(failed),
        "cancelled": sum(1 for execution in filtered if execution.status == "cancelled"),
        "error_rate": _round(len(failed) / len(attempted), 4) if attempted else None,
        "timeout_rate": _round(timeout_count / len(attempted), 4) if attempted else None,
        "timeout_count": timeout_count,
        "avg_latency_ms": avg_latency,
        "p50_latency_ms": percentile(latencies, 0.5),
        "p95_latency_ms": percentile(latencies, 0.95),
        "p99_latency_ms": percentile(latencies, 0.99),
        "min_latency_ms": _round(min(latencies), 2) if latencies else None,
        "max_latency_ms": _round(max(latencies), 2) if latencies else None,
        "throughput_rps": throughput,
        "throughput_note": (
            "Throughput is completed executions divided by the wall-clock span between "
            "the first start and last completion in the filtered set."
            if throughput is not None
            else "Throughput requires executions with recorded start and completion timestamps."
        ),
        "ttft_ms": None,
        "ttft_available": False,
        "ttft_note": (
            "Streaming time-to-first-token is not captured by the current provider adapters."
        ),
        "input_tokens": input_tokens_total if full_usage else None,
        "output_tokens": output_tokens_total if full_usage else None,
        "total_tokens": (input_tokens_total + output_tokens_total) if full_usage else None,
        "usage_coverage": _round(usage_reported / len(completed), 4) if completed else 0.0,
        "estimated_cost_usd": estimated_cost,
        "cost_label": "estimated" if estimated_cost is not None else None,
        "cost_note": "Estimated from provider-reported token usage and configured pricing."
        if estimated_cost is not None
        else "No cost estimate: provider usage or pricing is incomplete.",
        "cost_per_success_usd": _round(estimated_cost / len(completed), 8)
        if estimated_cost is not None and completed
        else None,
    }
    grouped: dict[str, dict[str, Any]] = {}
    for execution in filtered:
        target = targets.get(execution.target_id)
        key = execution.target_id
        entry = grouped.setdefault(
            key,
            {
                "target_id": execution.target_id,
                "target_label": target.label if target else execution.target_id,
                "target_type": target.target_type if target else None,
                "provider": _provider_of(target),
                "model_name": (target.config or {}).get("model_name")
                if target and target.target_type == "model"
                else None,
                "executions": [],
            },
        )
        entry["executions"].append(execution)
    by_target = []
    for entry in grouped.values():
        rows: list[Execution] = entry["executions"]
        row_completed = [row for row in rows if row.status == "completed"]
        row_failed = [row for row in rows if row.status == "error"]
        row_attempted = [row for row in rows if row.status in {"completed", "error"}]
        row_latencies = [
            float(row.duration_ms) for row in row_attempted if row.duration_ms is not None
        ]
        row_usage_reported = 0
        row_tokens = 0
        for row in row_completed:
            response = row.response if isinstance(row.response, dict) else {}
            raw_usage = response.get("usage")
            usage = raw_usage if isinstance(raw_usage, dict) else {}
            if isinstance(usage.get("input_tokens"), int) and isinstance(
                usage.get("output_tokens"), int
            ):
                row_usage_reported += 1
                row_tokens += int(usage["input_tokens"]) + int(usage["output_tokens"])
        row_usage_complete = bool(row_completed) and row_usage_reported == len(row_completed)
        row_costs = []
        row_cost_complete = bool(row_completed)
        for row in row_completed:
            response = row.response if isinstance(row.response, dict) else {}
            value = response.get("cost_estimate_usd")
            if isinstance(value, (int, float)):
                row_costs.append(float(value))
            else:
                row_cost_complete = False
        row_cost = _round(sum(row_costs), 8) if row_cost_complete and row_costs else None
        by_target.append(
            {
                "target_id": entry["target_id"],
                "target_label": entry["target_label"],
                "target_type": entry["target_type"],
                "provider": entry["provider"],
                "model_name": entry["model_name"],
                "executions": len(rows),
                "completed": len(row_completed),
                "failed": len(row_failed),
                "error_rate": _round(len(row_failed) / len(row_attempted), 4)
                if row_attempted
                else None,
                "success_rate": _round(len(row_completed) / len(row_attempted), 4)
                if row_attempted
                else None,
                "avg_latency_ms": _round(sum(row_latencies) / len(row_latencies), 2)
                if row_latencies
                else None,
                "p50_latency_ms": percentile(row_latencies, 0.5),
                "p95_latency_ms": percentile(row_latencies, 0.95),
                "p99_latency_ms": percentile(row_latencies, 0.99),
                "total_tokens": row_tokens if row_usage_complete else None,
                "usage_coverage": _round(row_usage_reported / len(row_completed), 4)
                if row_completed
                else 0.0,
                "estimated_cost_usd": row_cost,
                "cost_label": "estimated" if row_cost is not None else None,
                "avg_cost_per_request_usd": _round(row_cost / len(row_completed), 8)
                if row_cost is not None and row_completed
                else None,
            }
        )
    by_target.sort(key=lambda item: float(item["avg_latency_ms"] or 0), reverse=True)

    by_provider: dict[str, dict[str, Any]] = {}
    for execution in filtered:
        target = targets.get(execution.target_id)
        provider = _provider_of(target) or "unknown"
        bucket = by_provider.setdefault(
            provider,
            {
                "provider": provider,
                "executions": 0,
                "completed": 0,
                "failed": 0,
                "latencies": [],
                "costs": [],
                "cost_complete": True,
                "tokens": 0,
                "usage_complete": True,
            },
        )
        bucket["executions"] += 1
        if execution.status == "completed":
            bucket["completed"] += 1
            response = execution.response if isinstance(execution.response, dict) else {}
            value = response.get("cost_estimate_usd")
            if isinstance(value, (int, float)):
                bucket["costs"].append(float(value))
            else:
                bucket["cost_complete"] = False
            raw_usage = response.get("usage")
            usage = raw_usage if isinstance(raw_usage, dict) else {}
            if isinstance(usage.get("input_tokens"), int) and isinstance(
                usage.get("output_tokens"), int
            ):
                bucket["tokens"] += int(usage["input_tokens"]) + int(usage["output_tokens"])
            else:
                bucket["usage_complete"] = False
        elif execution.status == "error":
            bucket["failed"] += 1
        if execution.duration_ms is not None and execution.status in {"completed", "error"}:
            bucket["latencies"].append(float(execution.duration_ms))
    provider_rows = []
    for bucket in by_provider.values():
        attempted_count = bucket["completed"] + bucket["failed"]
        lat = bucket["latencies"]
        provider_rows.append(
            {
                "provider": bucket["provider"],
                "executions": bucket["executions"],
                "completed": bucket["completed"],
                "failed": bucket["failed"],
                "error_rate": _round(bucket["failed"] / attempted_count, 4)
                if attempted_count
                else None,
                "avg_latency_ms": _round(sum(lat) / len(lat), 2) if lat else None,
                "p95_latency_ms": percentile(lat, 0.95),
                "total_tokens": bucket["tokens"]
                if bucket["usage_complete"] and bucket["completed"]
                else None,
                "estimated_cost_usd": _round(sum(bucket["costs"]), 8)
                if bucket["cost_complete"] and bucket["costs"]
                else None,
            }
        )
    provider_rows.sort(key=lambda item: -item["executions"])

    time_buckets: dict[str, dict[str, Any]] = {}
    for execution in filtered:
        timestamp = execution.started_at or execution.created_at
        if timestamp is None:
            continue
        key = timestamp.astimezone(UTC).strftime("%Y-%m-%d")
        bucket = time_buckets.setdefault(
            key,
            {
                "date": key,
                "executions": 0,
                "completed": 0,
                "failed": 0,
                "latencies": [],
                "costs": [],
                "cost_complete": True,
                "tokens": 0,
                "usage_complete": True,
            },
        )
        bucket["executions"] += 1
        if execution.status == "completed":
            bucket["completed"] += 1
            response = execution.response if isinstance(execution.response, dict) else {}
            value = response.get("cost_estimate_usd")
            if isinstance(value, (int, float)):
                bucket["costs"].append(float(value))
            else:
                bucket["cost_complete"] = False
            raw_usage = response.get("usage")
            usage = raw_usage if isinstance(raw_usage, dict) else {}
            if isinstance(usage.get("input_tokens"), int) and isinstance(
                usage.get("output_tokens"), int
            ):
                bucket["tokens"] += int(usage["input_tokens"]) + int(usage["output_tokens"])
            else:
                bucket["usage_complete"] = False
        elif execution.status == "error":
            bucket["failed"] += 1
        if execution.duration_ms is not None and execution.status in {"completed", "error"}:
            bucket["latencies"].append(float(execution.duration_ms))
    time_series = []
    for key in sorted(time_buckets):
        bucket = time_buckets[key]
        lat = bucket["latencies"]
        time_series.append(
            {
                "date": key,
                "executions": bucket["executions"],
                "completed": bucket["completed"],
                "failed": bucket["failed"],
                "avg_latency_ms": _round(sum(lat) / len(lat), 2) if lat else None,
                "p95_latency_ms": percentile(lat, 0.95),
                "total_tokens": bucket["tokens"]
                if bucket["usage_complete"] and bucket["completed"]
                else None,
                "estimated_cost_usd": _round(sum(bucket["costs"]), 8)
                if bucket["cost_complete"] and bucket["costs"]
                else None,
            }
        )
    slowest = sorted(
        [execution for execution in attempted if execution.duration_ms is not None],
        key=lambda execution: float(execution.duration_ms or 0),
        reverse=True,
    )[:5]
    slowest_rows = []
    for execution in slowest:
        target = targets.get(execution.target_id)
        case = cases.get(execution.test_case_id)
        slowest_rows.append(
            {
                "execution_id": execution.id,
                "experiment_id": execution.experiment_id,
                "experiment_name": experiment_names.get(execution.experiment_id),
                "target_label": target.label if target else execution.target_id,
                "case_label": case.test_id if case else execution.test_case_id,
                "status": execution.status,
                "duration_ms": execution.duration_ms,
                "created_at": _iso(execution.created_at),
            }
        )
    providers_available = sorted(
        {
            provider_name
            for target in targets.values()
            if (provider_name := _provider_of(target)) is not None
        }
    )
    return {
        "generated_at": now.isoformat(),
        "summary": summary_perf,
        "by_target": by_target,
        "by_provider": provider_rows,
        "time_series": time_series,
        "slowest": slowest_rows,
        "filters": {
            "applied": {
                "target_type": target_type,
                "provider": provider,
                "target_label": target_label,
                "range": range_key,
                "start_date": start_date,
                "end_date": end_date,
                "experiment_id": experiment_id,
            },
            "options": {
                "providers": providers_available,
                "target_types": ["model", "application"],
                "targets": sorted({target.label for target in targets.values()}),
                "experiments": sorted(set(experiment_names.values())),
            },
        },
    }
