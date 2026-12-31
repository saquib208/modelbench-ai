"""Report generation from persisted benchmark data."""

from __future__ import annotations

import json
import secrets
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.core.audit import record_audit
from modelbench.core.exceptions import AppError
from modelbench.database.models import (
    Dataset,
    DatasetVersion,
    Evaluation,
    Execution,
    Experiment,
    ExperimentTarget,
    HumanReview,
    ReleaseGate,
    Report,
    SecurityFinding,
    TestCase,
)
from modelbench.datasets.service import _input_text
from modelbench.experiments.service import experiment_to_dict, find_experiment


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _now() -> datetime:
    return datetime.now(UTC)


async def _unique_code(session: AsyncSession) -> str:
    for _ in range(20):
        code = f"RPT-{secrets.token_hex(3).upper()}"
        existing = await session.scalar(select(Report.id).where(Report.code == code))
        if existing is None:
            return code
    return f"RPT-{secrets.token_hex(6).upper()}"


def report_to_dict(report: Report, *, include_sections: bool = True) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": report.id,
        "code": report.code,
        "title": report.title,
        "report_type": report.report_type,
        "status": report.status,
        "experiment_id": report.experiment_id,
        "summary": dict(report.summary or {}),
        "created_by": report.created_by,
        "created_at": _iso(report.created_at),
        "updated_at": _iso(report.updated_at),
        "section_count": len(report.sections or []),
    }
    if include_sections:
        data["sections"] = list(report.sections or [])
    return data


async def find_report(session: AsyncSession, identifier: str) -> Report:
    report = await session.get(Report, identifier)
    if report is None:
        by_code = await session.scalars(select(Report).where(Report.code == identifier))
        report = by_code.first()
    if report is None:
        raise AppError(
            f"Report {identifier!r} was not found.",
            code="report_not_found",
            status_code=404,
        )
    return report


def _text_of(value: Any) -> str | None:
    """Extract readable text from an execution response field."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in ("content", "output", "text", "message"):
            extracted = _text_of(value.get(key))
            if extracted:
                return extracted
        return json.dumps(value, ensure_ascii=False, indent=2)
    return str(value)


def _case_expected(case: dict[str, Any] | None) -> str | None:
    if not case:
        return None
    parts = [
        ("Expected", _text_of(case.get("expected_output"))),
        ("Reference", _text_of(case.get("reference_answer"))),
        ("Behavior", _text_of(case.get("expected_behavior"))),
    ]
    lines = [f"{label}: {value}" for label, value in parts if value]
    return "\n".join(lines) or None


def _response_entries(
    executions: list[Execution],
    cases: dict[str, TestCase],
    targets: dict[str, ExperimentTarget],
    evaluations_by_execution: dict[str, list[Evaluation]],
    limit: int = 100,
) -> tuple[list[dict[str, Any]], int]:
    """Build concrete prompt/response evidence entries, failures first."""
    entries: list[dict[str, Any]] = []
    for execution in executions:
        case = cases.get(execution.test_case_id)
        target = targets.get(execution.target_id)
        evals = evaluations_by_execution.get(execution.id, [])
        failed = [
            ev for ev in evals if ev.verdict != "error" and (ev.verdict == "fail" or not ev.passed)
        ]
        not_applicable = [ev for ev in evals if ev.verdict == "error"]
        verdict = (
            "fail"
            if failed
            else "pass"
            if evals and all(ev.passed for ev in evals)
            else "not applicable"
            if not_applicable
            else "no evaluations"
        )
        response = _text_of(execution.response)
        usage = (execution.response or {}).get("usage") or {}
        entries.append(
            {
                "execution_id": execution.id,
                "case": case.test_id if case is not None else execution.test_case_id,
                "target": target.label if target else execution.target_id,
                "status": execution.status,
                "verdict": verdict,
                "prompt": _input_text(case.input) if case is not None else None,
                "response": response,
                "expected": _case_expected(
                    {
                        "expected_output": case.expected_output,
                        "reference_answer": case.reference_answer,
                        "expected_behavior": case.expected_behavior,
                    }
                    if case is not None
                    else None
                ),
                "evaluator_feedback": [
                    {
                        "evaluator": ev.evaluator_name or ev.evaluator_key,
                        "verdict": ev.verdict,
                        "score": ev.score,
                        "threshold": ev.threshold,
                        "rationale": ev.rationale,
                    }
                    for ev in evals
                ],
                "latency_ms": execution.duration_ms,
                "tokens": usage.get("total_tokens"),
                "cost_usd": (execution.response or {}).get("cost_estimate_usd"),
                "error": _text_of(execution.error),
            }
        )
    entries.sort(key=lambda item: (str(item["case"]), str(item["target"])))
    entries.sort(key=lambda item: item["verdict"] == "fail", reverse=True)
    return entries[:limit], max(0, len(entries) - limit)


async def _experiment_sections(
    session: AsyncSession,
    experiment: Experiment,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    detail = await experiment_to_dict(session, experiment, include_workflow=False)
    summary = dict(detail.get("summary") or {})
    executions = list(
        (
            await session.scalars(select(Execution).where(Execution.experiment_id == experiment.id))
        ).all()
    )
    evaluations = list(
        (
            await session.scalars(
                select(Evaluation).where(Evaluation.experiment_id == experiment.id)
            )
        ).all()
    )
    failures = [
        evaluation
        for evaluation in evaluations
        if evaluation.verdict != "error" and (evaluation.verdict == "fail" or not evaluation.passed)
    ]
    not_applicable: dict[str, dict[str, Any]] = {}
    for evaluation in evaluations:
        if evaluation.verdict != "error":
            continue
        entry = not_applicable.setdefault(
            evaluation.evaluator_name,
            {
                "name": evaluation.evaluator_name,
                "count": 0,
                "reasons": [],
            },
        )
        entry["count"] += 1
        reason = (evaluation.rationale or "").strip()
        if reason and reason not in entry["reasons"]:
            entry["reasons"].append(reason)
    case_ids = {ev.test_case_id for ev in evaluations} | {
        execution.test_case_id for execution in executions
    }
    cases = (
        {
            case.id: case
            for case in (
                await session.scalars(select(TestCase).where(TestCase.id.in_(case_ids)))
            ).all()
        }
        if case_ids
        else {}
    )
    targets = {
        target.id: target
        for target in (
            await session.scalars(
                select(ExperimentTarget).where(ExperimentTarget.experiment_id == experiment.id)
            )
        ).all()
    }
    evaluations_by_execution: dict[str, list[Evaluation]] = {}
    for evaluation in evaluations:
        evaluations_by_execution.setdefault(evaluation.execution_id, []).append(evaluation)
    response_entries, omitted_responses = _response_entries(
        executions, cases, targets, evaluations_by_execution
    )
    executions_by_id = {execution.id: execution for execution in executions}
    parsed_config = dict(experiment.config or {})
    dataset_section = dict(parsed_config.get("dataset") or {})
    if experiment.dataset_version_id:
        version = await session.get(DatasetVersion, experiment.dataset_version_id)
        if version is not None:
            dataset = await session.get(Dataset, version.dataset_id)
            dataset_section.update(
                {
                    "dataset_id": version.dataset_id,
                    "dataset_name": dataset.name if dataset else None,
                    "dataset_version_id": version.id,
                    "version_label": version.version_label,
                    "content_hash": version.content_hash,
                    "test_case_count": version.test_case_count,
                    "immutable": version.immutable,
                }
            )
    failure_examples = [
        {
            "evaluation_id": evaluation.id,
            "case_label": cases[evaluation.test_case_id].test_id
            if evaluation.test_case_id in cases
            else evaluation.test_case_id,
            "target_label": (
                targets[executions_by_id[evaluation.execution_id].target_id].label
                if evaluation.execution_id in executions_by_id
                and executions_by_id[evaluation.execution_id].target_id in targets
                else None
            ),
            "prompt": _input_text(cases[evaluation.test_case_id].input)
            if evaluation.test_case_id in cases
            else None,
            "response": _text_of(executions_by_id[evaluation.execution_id].response)
            if evaluation.execution_id in executions_by_id
            else None,
            "evaluator_name": evaluation.evaluator_name,
            "category": evaluation.category,
            "score": evaluation.score,
            "threshold": evaluation.threshold,
            "verdict": evaluation.verdict,
            "rationale": (evaluation.rationale or "")[:500],
        }
        for evaluation in failures[:20]
    ]
    sections: list[dict[str, Any]] = [
        {
            "id": "summary",
            "title": "Experiment Summary",
            "kind": "key_value",
            "items": [
                {"label": "Experiment", "value": detail["name"]},
                {"label": "Code", "value": detail.get("code")},
                {"label": "Type", "value": detail["experiment_type"]},
                {"label": "Status", "value": detail["status"]},
                {"label": "Outcome", "value": summary.get("outcome", "incomplete")},
                {
                    "label": "Quality Score",
                    "value": summary.get("quality_score"),
                },
                {
                    "label": "Pass Rate",
                    "value": summary.get("pass_rate"),
                },
                {
                    "label": "Gate Passed",
                    "value": summary.get("gate_passed"),
                },
                {
                    "label": "Executions",
                    "value": f"{summary.get('executions_completed', 0)} completed, "
                    f"{summary.get('executions_failed', 0)} failed, "
                    f"{summary.get('executions_cancelled', 0)} cancelled",
                },
                {
                    "label": "Evaluator Errors (Not Applicable)",
                    "value": summary.get("evaluator_errors", len(not_applicable)),
                },
                {
                    "label": "Started",
                    "value": detail.get("started_at"),
                },
                {
                    "label": "Completed",
                    "value": detail.get("completed_at"),
                },
            ],
        },
        {
            "id": "targets",
            "title": "Models and Applications",
            "kind": "table",
            "columns": ["Label", "Type", "Target"],
            "rows": [
                [target["label"], target["target_type"], target["target_id"]]
                for target in detail.get("targets") or []
            ],
        },
        {
            "id": "dataset",
            "title": "Dataset Version",
            "kind": "key_value",
            "items": [
                {"label": "Dataset", "value": dataset_section.get("dataset_name")},
                {"label": "Version", "value": dataset_section.get("version_label")},
                {"label": "Content Hash", "value": dataset_section.get("content_hash")},
                {"label": "Test Cases", "value": dataset_section.get("test_case_count")},
            ],
        },
        {
            "id": "evaluators",
            "title": "Evaluator Configuration",
            "kind": "table",
            "columns": ["Evaluator", "Weight", "Threshold", "Operator"],
            "rows": [
                [
                    evaluator["name"],
                    evaluator["weight"],
                    evaluator["threshold"],
                    evaluator["operator"],
                ]
                for evaluator in detail.get("evaluators") or []
            ],
        },
        {
            "id": "metrics",
            "title": "Metrics and Thresholds",
            "kind": "table",
            "columns": [
                "Evaluator",
                "Avg Score",
                "Threshold",
                "Passed",
                "Failed",
                "Not Applicable",
                "Weight",
            ],
            "rows": [
                [
                    item["evaluator_name"],
                    item["avg_score"],
                    item["threshold"],
                    item["passed"],
                    item["failed"],
                    item["errors"],
                    item["weight"],
                ]
                for item in summary.get("by_evaluator") or []
            ],
        },
        *(
            [
                {
                    "id": "not_applicable",
                    "title": "Not Applicable / Evaluator Errors",
                    "kind": "table",
                    "columns": ["Evaluator", "Cases Affected", "Reason"],
                    "rows": [
                        [
                            entry["name"],
                            entry["count"],
                            " ".join(entry["reasons"])[:500]
                            or "Evaluator could not score this case.",
                        ]
                        for entry in not_applicable.values()
                    ],
                }
            ]
            if not_applicable
            else []
        ),
        {
            "id": "target_breakdown",
            "title": "Per-Target Results",
            "kind": "table",
            "columns": [
                "Target",
                "Quality",
                "Pass Rate",
                "Avg Latency ms",
                "P95 ms",
                "Estimated Cost",
            ],
            "rows": [
                [
                    item.get("target_label"),
                    item.get("quality_score"),
                    item.get("pass_rate"),
                    item.get("avg_latency_ms"),
                    item.get("p95_latency_ms"),
                    item.get("estimated_cost_usd"),
                ]
                for item in summary.get("by_target") or []
            ],
        },
        {
            "id": "hard_gates",
            "title": "Hard Gate Failures",
            "kind": "table",
            "columns": ["Evaluator", "Score", "Threshold", "Severity", "Rationale"],
            "rows": [
                [
                    item.get("evaluator_name"),
                    item.get("score"),
                    item.get("threshold"),
                    item.get("severity"),
                    str(item.get("rationale") or "")[:240],
                ]
                for item in summary.get("hard_gate_failures") or []
            ],
        },
        {
            "id": "failures",
            "title": "Failure Examples",
            "kind": "table",
            "columns": [
                "Case",
                "Target",
                "Evaluator",
                "Category",
                "Score",
                "Threshold",
                "Prompt",
                "Model Response",
                "Rationale",
            ],
            "rows": [
                [
                    item.get("case_label"),
                    item.get("target_label"),
                    item.get("evaluator_name"),
                    item.get("category"),
                    item.get("score"),
                    item.get("threshold"),
                    str(item.get("prompt") or "")[:600],
                    str(item.get("response") or "")[:1200],
                    item.get("rationale"),
                ]
                for item in failure_examples
            ],
        },
        {
            "id": "responses",
            "title": "Model Responses",
            "kind": "responses",
            "description": (
                "Exact prompts, model outputs, expected answers and evaluator "
                "feedback for each execution. Failures are listed first."
            ),
            "entries": response_entries,
            "total": len(executions),
        },
        {
            "id": "caveats",
            "title": "Statistical Caveats & Environment",
            "kind": "bullets",
            "items": [
                (
                    "Scores are derived from the configured evaluators; LLM judge "
                    "results are estimates, not ground truth."
                ),
                (
                    "Quality score excludes evaluator errors (missing reference answer, "
                    "context, schema or judge); those cases are listed under "
                    "Not Applicable / Evaluator Errors, not as model failures."
                ),
                (
                    "Cost values are estimates based on provider-reported token usage "
                    "and configured pricing."
                ),
                "Missing provider usage is reported as null rather than fabricated.",
                (
                    f"Executions recorded: {len(executions)}; "
                    f"evaluations recorded: {len(evaluations)}; "
                    f"response evidence included: {len(response_entries)}."
                ),
                *(
                    [
                        (
                            f"Only the first {len(response_entries)} of {len(executions)} "
                            "executions are embedded in this report; open Executions for "
                            "the complete run."
                        )
                    ]
                    if omitted_responses
                    else []
                ),
                (
                    "Environment configuration is frozen in the experiment snapshot; "
                    "review target snapshots for differences."
                ),
            ],
        },
    ]
    summary_compact = {
        "experiment_id": experiment.id,
        "experiment_name": experiment.name,
        "status": experiment.status,
        "outcome": summary.get("outcome", "incomplete"),
        "quality_score": summary.get("quality_score"),
        "pass_rate": summary.get("pass_rate"),
        "gate_passed": summary.get("gate_passed"),
        "executions_completed": summary.get("executions_completed", 0),
        "executions_failed": summary.get("executions_failed", 0),
        "evaluations_total": summary.get("evaluations_total", 0),
        "failure_count": len(failures),
    }
    return summary_compact, sections


async def generate_experiment_report(
    session: AsyncSession,
    experiment_identifier: str,
    *,
    title: str | None = None,
    report_type: str | None = None,
    created_by: str = "Workspace operator",
) -> dict[str, Any]:
    experiment = await find_experiment(session, experiment_identifier)
    if experiment.status in {"created", "queued", "running", "cancelling"}:
        raise AppError(
            "A report can only be generated after an experiment has completed or been cancelled.",
            code="experiment_incomplete",
            status_code=409,
            details={"status": experiment.status},
        )
    summary, sections = await _experiment_sections(session, experiment)
    report = Report(
        code=await _unique_code(session),
        title=title or f"{experiment.name} — Benchmark Report",
        report_type=report_type or "experiment",
        status="ready",
        experiment_id=experiment.id,
        summary=summary,
        sections=sections,
        created_by=created_by,
    )
    session.add(report)
    await session.flush()
    record_audit(
        session,
        action="report.generated",
        detail=f"Generated {report.report_type} report {report.title}",
        target_type="report",
        target_id=report.id,
    )
    return report_to_dict(report)


async def generate_portfolio_report(
    session: AsyncSession,
    *,
    report_type: str = "executive",
    title: str | None = None,
    created_by: str = "Workspace operator",
) -> dict[str, Any]:
    """Generate an executive, security, release-readiness or audit report."""

    experiments = list(
        (
            await session.scalars(
                select(Experiment).order_by(Experiment.created_at.desc()).limit(50)
            )
        ).all()
    )
    completed = [
        experiment
        for experiment in experiments
        if experiment.status in {"completed", "failed", "cancelled"} and experiment.summary
    ]
    latest = completed[0] if completed else None
    quality_scores: list[float] = []
    for experiment in completed:
        quality_value = (experiment.summary or {}).get("quality_score")
        if isinstance(quality_value, (int, float)):
            quality_scores.append(float(quality_value))
    gates_passed = sum(
        1 for experiment in completed if (experiment.summary or {}).get("gate_passed")
    )
    findings = list(
        (
            await session.scalars(
                select(SecurityFinding).order_by(SecurityFinding.created_at.desc())
            )
        ).all()
    )
    reviews = list(
        (
            await session.scalars(
                select(HumanReview).order_by(HumanReview.created_at.desc()).limit(100)
            )
        ).all()
    )
    gates = list(
        (
            await session.scalars(
                select(ReleaseGate).order_by(ReleaseGate.created_at.desc()).limit(50)
            )
        ).all()
    )
    default_titles = {
        "executive": "Executive Quality Report",
        "security": "Security & Red Team Report",
        "release": "Release Readiness Report",
        "audit": "Workspace Audit Report",
        "quality": "AI Quality Report",
    }
    resolved_type = report_type or "executive"
    sections: list[dict[str, Any]] = [
        {
            "id": "overview",
            "title": "Portfolio Summary",
            "kind": "key_value",
            "items": [
                {"label": "Experiments considered", "value": len(completed)},
                {"label": "Experiments with passing gates", "value": gates_passed},
                {
                    "label": "Average quality score",
                    "value": round(sum(quality_scores) / len(quality_scores), 4)
                    if quality_scores
                    else None,
                },
                {
                    "label": "Open security findings",
                    "value": sum(1 for f in findings if f.status != "resolved"),
                },
                {
                    "label": "Pending human reviews",
                    "value": sum(1 for r in reviews if r.status == "pending"),
                },
                {"label": "Release gates", "value": len(gates)},
            ],
        },
        {
            "id": "experiments",
            "title": "Experiment Results",
            "kind": "table",
            "columns": ["Experiment", "Status", "Outcome", "Quality", "Pass Rate", "Gate"],
            "rows": [
                [
                    experiment.name,
                    experiment.status,
                    (experiment.summary or {}).get("outcome"),
                    (experiment.summary or {}).get("quality_score"),
                    (experiment.summary or {}).get("pass_rate"),
                    (experiment.summary or {}).get("gate_passed"),
                ]
                for experiment in completed[:20]
            ],
        },
        {
            "id": "security",
            "title": "Security Findings",
            "kind": "table",
            "columns": ["Code", "Title", "Severity", "Status", "Affected Target"],
            "rows": [
                [f.finding_code, f.title, f.severity, f.status, f.affected_target]
                for f in findings[:25]
            ],
        },
        {
            "id": "human_reviews",
            "title": "Human Review Queue",
            "kind": "table",
            "columns": ["Code", "Model", "Evaluator", "AI Score", "Status", "Decision"],
            "rows": [
                [r.review_code, r.model_label, r.evaluator_name, r.ai_score, r.status, r.decision]
                for r in reviews[:25]
            ],
        },
        {
            "id": "caveats",
            "title": "Statistical Caveats",
            "kind": "bullets",
            "items": [
                (
                    "All metrics are derived from persisted benchmark executions "
                    "and evaluator results."
                ),
                ("Cost figures are estimates from provider token usage and configured pricing."),
                "Human review decisions remain separate from automated scores.",
                (
                    "Comparisons are only controlled when dataset, evaluator and "
                    "target configurations match."
                ),
            ],
        },
    ]
    summary = {
        "report_type": resolved_type,
        "experiment_count": len(completed),
        "latest_experiment": latest.name if latest else None,
        "latest_quality_score": (latest.summary or {}).get("quality_score") if latest else None,
        "open_findings": sum(1 for f in findings if f.status != "resolved"),
        "pending_reviews": sum(1 for r in reviews if r.status == "pending"),
    }
    report = Report(
        code=await _unique_code(session),
        title=title or default_titles.get(resolved_type, "ModelBench AI Report"),
        report_type=resolved_type,
        status="ready",
        experiment_id=latest.id if latest else None,
        summary=summary,
        sections=sections,
        created_by=created_by,
    )
    session.add(report)
    await session.flush()
    record_audit(
        session,
        action="report.generated",
        detail=f"Generated {report.report_type} report {report.title}",
        target_type="report",
        target_id=report.id,
    )
    return report_to_dict(report)


async def list_reports(
    session: AsyncSession,
    *,
    report_type: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    reports = list((await session.scalars(select(Report).order_by(Report.created_at.desc()))).all())
    query = search.strip().lower() if search else None
    items: list[dict[str, Any]] = []
    for report in reports:
        if (
            report_type
            and report_type.lower() not in {"all", "all types"}
            and report.report_type.lower() != report_type.lower()
        ):
            continue
        if query:
            haystack = " ".join(
                [report.title, report.code, report.report_type, report.created_by]
            ).lower()
            if query not in haystack:
                continue
        items.append(report_to_dict(report, include_sections=False))
    return items


async def get_report(session: AsyncSession, identifier: str) -> dict[str, Any]:
    report = await find_report(session, identifier)
    return report_to_dict(report)


async def delete_report(session: AsyncSession, identifier: str) -> None:
    report = await find_report(session, identifier)
    await session.delete(report)
    await session.flush()
