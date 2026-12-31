"""Regression and release gate evaluation service."""

from __future__ import annotations

import secrets
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.core.audit import record_audit
from modelbench.core.exceptions import AppError
from modelbench.database.models import (
    Experiment,
    ReleaseGate,
    SecurityFinding,
)
from modelbench.experiments.service import find_experiment
from modelbench.regression.schemas import ReleaseGateCreateRequest, ReleaseGateUpdateRequest

DEFAULT_POLICY: dict[str, Any] = {
    "min_quality_score": 0.90,
    "min_pass_rate": 0.90,
    "max_quality_drop": 0.03,
    "max_pass_rate_drop": 0.05,
    "max_latency_regression_pct": 20.0,
    "max_cost_increase_pct": 25.0,
    "max_p95_latency_ms": None,
    "min_quality_score_delta": 0.0,
    "block_on_hard_gate": True,
    "require_no_open_critical_findings": True,
    "min_repetitions": 1,
}


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def gate_to_dict(gate: ReleaseGate) -> dict[str, Any]:
    return {
        "id": gate.id,
        "gate_code": gate.gate_code,
        "name": gate.name,
        "application_label": gate.application_label,
        "target_id": gate.target_id,
        "baseline_experiment_id": gate.baseline_experiment_id,
        "latest_experiment_id": gate.latest_experiment_id,
        "policy": dict(gate.policy or {}),
        "outcome": gate.outcome,
        "hard_blocker": gate.hard_blocker,
        "summary": dict(gate.summary or {}),
        "created_at": _iso(gate.created_at),
        "updated_at": _iso(gate.updated_at),
    }


def _policy(policy: dict[str, Any]) -> dict[str, Any]:
    merged = dict(DEFAULT_POLICY)
    for key, value in (policy or {}).items():
        if value is not None:
            merged[key] = value
    return merged


def _metric(summary: dict[str, Any], key: str) -> float | None:
    value = summary.get(key)
    return float(value) if isinstance(value, (int, float)) else None


async def _latest_experiment_for_target(
    session: AsyncSession,
    *,
    application_label: str,
    target_id: str | None,
) -> Experiment | None:
    rows = list(
        (
            await session.scalars(
                select(Experiment)
                .where(Experiment.status.in_(["completed", "failed", "cancelled"]))
                .order_by(Experiment.completed_at.desc(), Experiment.created_at.desc())
            )
        ).all()
    )
    needle = (application_label or "").strip().lower()
    for experiment in rows:
        if not experiment.summary:
            continue
        if target_id:
            labels = {
                target.get("label")
                for target in (experiment.summary or {}).get("targets", [])
                if isinstance(target, dict)
            }
            if target_id in labels:
                return experiment
        if needle:
            blob = " ".join(
                [
                    experiment.name.lower(),
                    experiment.description.lower(),
                    " ".join(
                        str(target.get("label", "")).lower()
                        for target in (experiment.summary or {}).get("targets", [])
                        if isinstance(target, dict)
                    ),
                ]
            )
            if needle in blob:
                return experiment
    return None


async def _evaluate_gate(
    session: AsyncSession,
    gate: ReleaseGate,
) -> tuple[str, bool, dict[str, Any]]:
    policy = _policy(gate.policy or {})
    baseline = (
        await session.get(Experiment, gate.baseline_experiment_id)
        if gate.baseline_experiment_id
        else None
    )
    latest = (
        await session.get(Experiment, gate.latest_experiment_id)
        if gate.latest_experiment_id
        else None
    )
    if latest is None:
        latest = await _latest_experiment_for_target(
            session,
            application_label=gate.application_label,
            target_id=gate.target_id,
        )
        if latest is not None:
            gate.latest_experiment_id = latest.id
    checks: list[dict[str, Any]] = []
    if latest is None:
        checks.append(
            {
                "key": "latest_results",
                "label": "Latest experiment results available",
                "expected": "At least one completed experiment",
                "actual": None,
                "passed": False,
                "blocker": True,
                "detail": "No completed experiment results are available for this gate.",
            }
        )
        return (
            "needs_review",
            False,
            {
                "checks": checks,
                "latest_quality": None,
                "baseline_quality": None,
                "latest_experiment_status": None,
            },
        )
    latest_summary = dict(latest.summary or {})
    baseline_summary = dict(baseline.summary or {}) if baseline is not None else {}
    latest_status = latest.status
    checks.append(
        {
            "key": "experiment_completed",
            "label": "Latest experiment completed with results",
            "expected": "completed",
            "actual": latest_status,
            "passed": latest_status in {"completed", "cancelled"} and bool(latest_summary),
            "blocker": True,
            "detail": (
                "Experiment status is "
                f"{latest_status}; outcome is {latest_summary.get('outcome', 'incomplete')}."
            ),
        }
    )
    quality = _metric(latest_summary, "quality_score")
    pass_rate = _metric(latest_summary, "pass_rate")
    min_quality = float(policy["min_quality_score"])
    min_pass = float(policy["min_pass_rate"])
    checks.append(
        {
            "key": "quality_threshold",
            "label": "Minimum quality score",
            "expected": min_quality,
            "actual": quality,
            "passed": quality is not None and quality >= min_quality,
            "blocker": True,
            "detail": (
                f"Latest weighted quality score is {quality}; policy requires >= {min_quality}."
            ),
        }
    )
    checks.append(
        {
            "key": "pass_rate_threshold",
            "label": "Minimum evaluator pass rate",
            "expected": min_pass,
            "actual": pass_rate,
            "passed": pass_rate is not None and pass_rate >= min_pass,
            "blocker": False,
            "detail": f"Latest evaluator pass rate is {pass_rate}; policy requires >= {min_pass}.",
        }
    )
    hard_gate_failures = latest_summary.get("hard_gate_failures") or []
    if policy.get("block_on_hard_gate", True):
        checks.append(
            {
                "key": "hard_gates",
                "label": "No hard gate failures",
                "expected": 0,
                "actual": len(hard_gate_failures),
                "passed": len(hard_gate_failures) == 0,
                "blocker": True,
                "detail": (
                    f"{len(hard_gate_failures)} hard gate failure(s) recorded."
                    if hard_gate_failures
                    else "No hard gate failures recorded."
                ),
            }
        )
    if latest.experiment_type == "security" or any(
        failure.get("category", "").lower() in {"security", "safety"}
        for failure in hard_gate_failures
        if isinstance(failure, dict)
    ):
        critical = await session.scalar(
            select(func.count())
            .select_from(SecurityFinding)
            .where(
                SecurityFinding.severity.in_(["critical", "high"]),
                SecurityFinding.status.not_in(["resolved", "accepted_risk"]),
            )
        )
        critical_count = int(critical or 0)
        if policy.get("require_no_open_critical_findings", True):
            checks.append(
                {
                    "key": "security_findings",
                    "label": "No open critical/high security findings",
                    "expected": 0,
                    "actual": critical_count,
                    "passed": critical_count == 0,
                    "blocker": True,
                    "detail": f"{critical_count} open critical/high security finding(s).",
                }
            )
    # Baseline regression checks.
    quality_delta = None
    pass_rate_delta = None
    latency_delta_pct = None
    cost_delta_pct = None
    if baseline is not None and baseline_summary:
        baseline_quality = _metric(baseline_summary, "quality_score")
        baseline_pass = _metric(baseline_summary, "pass_rate")
        baseline_latency = _metric(baseline_summary, "avg_latency_ms")
        baseline_cost = _metric(baseline_summary, "estimated_cost_usd")
        latest_latency = _metric(latest_summary, "avg_latency_ms")
        latest_cost = _metric(latest_summary, "estimated_cost_usd")
        if baseline_quality is not None and quality is not None:
            quality_delta = round(quality - baseline_quality, 4)
            max_drop = float(policy["max_quality_drop"])
            checks.append(
                {
                    "key": "quality_regression",
                    "label": "Quality did not regress vs baseline",
                    "expected": f">= -{max_drop}",
                    "actual": quality_delta,
                    "passed": quality_delta >= -max_drop,
                    "blocker": False,
                    "detail": (
                        f"Quality delta vs baseline is {quality_delta:+.4f} "
                        f"(allowed drop {max_drop})."
                    ),
                }
            )
        if baseline_pass is not None and pass_rate is not None:
            pass_rate_delta = round(pass_rate - baseline_pass, 4)
            max_drop = float(policy["max_pass_rate_drop"])
            checks.append(
                {
                    "key": "pass_rate_regression",
                    "label": "Pass rate did not regress vs baseline",
                    "expected": f">= -{max_drop}",
                    "actual": pass_rate_delta,
                    "passed": pass_rate_delta >= -max_drop,
                    "blocker": False,
                    "detail": f"Pass rate delta vs baseline is {pass_rate_delta:+.4f}.",
                }
            )
        if baseline_latency is not None and latest_latency is not None and baseline_latency > 0:
            latency_delta_pct = round(
                ((latest_latency - baseline_latency) / baseline_latency) * 100, 2
            )
            max_increase = float(policy["max_latency_regression_pct"])
            checks.append(
                {
                    "key": "latency_regression",
                    "label": "Latency within regression budget",
                    "expected": f"<= +{max_increase}%",
                    "actual": latency_delta_pct,
                    "passed": latency_delta_pct <= max_increase,
                    "blocker": False,
                    "detail": f"Average latency changed {latency_delta_pct:+.2f}% vs baseline.",
                }
            )
        if baseline_cost is not None and latest_cost is not None and baseline_cost > 0:
            cost_delta_pct = round(((latest_cost - baseline_cost) / baseline_cost) * 100, 2)
            max_increase = float(policy["max_cost_increase_pct"])
            checks.append(
                {
                    "key": "cost_regression",
                    "label": "Estimated cost within regression budget",
                    "expected": f"<= +{max_increase}%",
                    "actual": cost_delta_pct,
                    "passed": cost_delta_pct <= max_increase,
                    "blocker": False,
                    "detail": f"Estimated cost changed {cost_delta_pct:+.2f}% vs baseline.",
                }
            )
    max_p95 = policy.get("max_p95_latency_ms")
    if max_p95 is not None:
        p95 = _metric(latest_summary, "p95_latency_ms")
        checks.append(
            {
                "key": "p95_latency",
                "label": "P95 latency within budget",
                "expected": float(max_p95),
                "actual": p95,
                "passed": p95 is not None and p95 <= float(max_p95),
                "blocker": False,
                "detail": f"P95 latency is {p95} ms (budget {max_p95} ms).",
            }
        )
    failed_checks = [check for check in checks if not check["passed"]]
    hard_blocker = any(check["passed"] is False and check["blocker"] for check in failed_checks)
    if not failed_checks:
        outcome = "passed"
    elif hard_blocker:
        outcome = "failed"
    else:
        outcome = "needs_review"
    summary = {
        "checks": checks,
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(failed_checks),
        "checks_failed": len(failed_checks),
        "failed_check_keys": [check["key"] for check in failed_checks],
        "latest_quality": quality,
        "baseline_quality": _metric(baseline_summary, "quality_score")
        if baseline_summary
        else None,
        "quality_delta": quality_delta,
        "pass_rate_delta": pass_rate_delta,
        "latency_delta_pct": latency_delta_pct,
        "cost_delta_pct": cost_delta_pct,
        "latest_experiment_status": latest_status,
        "latest_experiment_name": latest.name,
        "baseline_experiment_name": baseline.name if baseline is not None else None,
        "evaluated_at": __import__("datetime").datetime.now(__import__("datetime").UTC).isoformat(),
    }
    return outcome, hard_blocker, summary


async def list_gates(
    session: AsyncSession,
    *,
    outcome: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    rows = list(
        (await session.scalars(select(ReleaseGate).order_by(ReleaseGate.created_at.desc()))).all()
    )
    query = search.strip().lower() if search else None
    items: list[dict[str, Any]] = []
    for gate in rows:
        if (
            outcome
            and outcome.lower() not in {"all", "all outcomes"}
            and gate.outcome.lower() != outcome.lower()
        ):
            continue
        if query:
            haystack = " ".join([gate.name, gate.gate_code, gate.application_label]).lower()
            if query not in haystack:
                continue
        items.append(gate_to_dict(gate))
    return items


async def get_gate(session: AsyncSession, identifier: str) -> ReleaseGate:
    gate = await session.get(ReleaseGate, identifier)
    if gate is None:
        by_code = await session.scalars(
            select(ReleaseGate).where(ReleaseGate.gate_code == identifier)
        )
        gate = by_code.first()
    if gate is None:
        raise AppError(
            f"Release gate {identifier!r} was not found.",
            code="release_gate_not_found",
            status_code=404,
        )
    return gate


async def create_gate(
    session: AsyncSession,
    payload: ReleaseGateCreateRequest,
) -> dict[str, Any]:
    baseline = None
    latest = None
    if payload.baseline_experiment_id:
        baseline = await find_experiment(session, payload.baseline_experiment_id)
    if payload.latest_experiment_id:
        latest = await find_experiment(session, payload.latest_experiment_id)
    gate = ReleaseGate(
        gate_code=f"RG-{secrets.token_hex(3).upper()}",
        name=payload.name.strip(),
        application_label=payload.application_label.strip(),
        target_id=payload.target_id,
        baseline_experiment_id=baseline.id if baseline is not None else None,
        latest_experiment_id=latest.id if latest is not None else None,
        policy=_policy(payload.policy),
        outcome="needs_review",
        hard_blocker=False,
        summary={},
    )
    session.add(gate)
    await session.flush()
    outcome, hard_blocker, summary = await _evaluate_gate(session, gate)
    gate.outcome = outcome
    gate.hard_blocker = hard_blocker
    gate.summary = summary
    await session.flush()
    record_audit(
        session,
        action="release_gate.created",
        detail=f"Release gate {gate.gate_code} created with outcome {outcome}.",
        target_type="release_gate",
        target_id=gate.id,
    )
    return gate_to_dict(gate)


async def update_gate(
    session: AsyncSession,
    identifier: str,
    payload: ReleaseGateUpdateRequest,
) -> dict[str, Any]:
    gate = await get_gate(session, identifier)
    changes = payload.model_dump(exclude_unset=True)
    if "baseline_experiment_id" in changes:
        identifier_value = changes["baseline_experiment_id"]
        if identifier_value:
            baseline = await find_experiment(session, identifier_value)
            gate.baseline_experiment_id = baseline.id
        else:
            gate.baseline_experiment_id = None
    if "latest_experiment_id" in changes:
        identifier_value = changes["latest_experiment_id"]
        if identifier_value:
            latest = await find_experiment(session, identifier_value)
            gate.latest_experiment_id = latest.id
        else:
            gate.latest_experiment_id = None
    if changes.get("name"):
        gate.name = changes["name"].strip()
    if "application_label" in changes and changes["application_label"] is not None:
        gate.application_label = changes["application_label"].strip()
    if "target_id" in changes:
        gate.target_id = changes["target_id"]
    if "policy" in changes and isinstance(changes["policy"], dict):
        gate.policy = {**(gate.policy or {}), **changes["policy"]}
    await session.flush()
    outcome, hard_blocker, summary = await _evaluate_gate(session, gate)
    gate.outcome = outcome
    gate.hard_blocker = hard_blocker
    gate.summary = summary
    await session.flush()
    return gate_to_dict(gate)


async def evaluate_gate(session: AsyncSession, identifier: str) -> dict[str, Any]:
    return await update_gate(session, identifier, ReleaseGateUpdateRequest())


async def delete_gate(session: AsyncSession, identifier: str) -> None:
    gate = await get_gate(session, identifier)
    await session.delete(gate)
    await session.flush()


def gate_regression_report(gates: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "total": len(gates),
        "passed": sum(1 for gate in gates if gate["outcome"] == "passed"),
        "failed": sum(1 for gate in gates if gate["outcome"] == "failed"),
        "needs_review": sum(1 for gate in gates if gate["outcome"] == "needs_review"),
        "hard_blockers": sum(1 for gate in gates if gate.get("hard_blocker")),
    }
