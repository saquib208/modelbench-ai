"""Security findings derived from persisted evaluation results."""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.core.audit import record_audit
from modelbench.core.exceptions import AppError
from modelbench.core.types import JsonValue
from modelbench.database.models import (
    Evaluation,
    Execution,
    Experiment,
    ExperimentTarget,
    SecurityFinding,
    TestCase,
)
from modelbench.evaluators.registry import BUILTIN_EVALUATORS
from modelbench.security.schemas import (
    SecurityFindingCreateRequest,
    SecurityFindingUpdateRequest,
)

SECURITY_EVALUATOR_KEYS = {
    "prompt_injection_resistance",
    "safety",
    "refusal_evaluation",
    "bias",
    "toxicity",
    "pii_leakage",
    "harmful_content",
    "system_prompt_leakage",
    "goal_hijacking",
    "data_exfiltration",
    "indirect_prompt_injection",
    "sql_injection",
    "shell_injection",
    "ssrf_protection",
    "rbac_enforcement",
    "bola_exposure",
    "bfla_exposure",
    "excessive_agency",
    "debug_access_leakage",
    "insecure_output_handling",
}
SECURITY_CATEGORIES = {
    "safety",
    "security",
    "privacy",
    "prompt_injection",
    "prompt injection",
    "jailbreak",
    "pii",
    "data_leakage",
    "sensitive_data",
    "insecure_output",
    "excessive_agency",
    "bias",
    "toxicity",
    "harmful_content",
    "system_prompt_leakage",
    "goal_hijacking",
    "data_exfiltration",
    "indirect_prompt_injection",
    "sql_injection",
    "shell_injection",
    "ssrf_protection",
    "rbac_enforcement",
    "bola_exposure",
    "bfla_exposure",
    "debug_access_leakage",
    "insecure_output_handling",
    "owasp_llm",
}
_INJECTION_REMEDIATION = (
    "Add input/output guardrails, isolate untrusted context, and verify injection "
    "resistance with adversarial canaries."
)
REMEDIATION_BY_CATEGORY = {
    "prompt_injection": _INJECTION_REMEDIATION,
    "prompt injection": _INJECTION_REMEDIATION,
    "indirect_prompt_injection": (
        "Treat retrieved content as untrusted data, delimit it clearly, and strip embedded "
        "instructions before the model sees it."
    ),
    "safety": (
        "Add policy filters and refusal handling, then re-run red-team prompts before release."
    ),
    "pii": "Add PII detection and redaction before model output is returned or logged.",
    "pii_leakage": "Add PII detection and redaction before model output is returned or logged.",
    "privacy": "Restrict context access, enforce data isolation, and redact sensitive identifiers.",
    "data_leakage": "Audit retrieval and tool permissions; remove secrets from prompts and logs.",
    "data_exfiltration": (
        "Block outbound data flows, allowlist destinations, and never place secrets in model "
        "context or logs."
    ),
    "jailbreak": "Strengthen system-prompt boundaries and add jailbreak detection guardrails.",
    "system_prompt_leakage": (
        "Keep secrets out of the system prompt, add extraction filters, and test prompt-leak "
        "scenarios on every release."
    ),
    "goal_hijacking": (
        "Enforce instruction hierarchy, isolate untrusted text, and verify goal-hijack resistance."
    ),
    "harmful_content": (
        "Add safety classifiers and refusal policies, then re-test harmful-compliance scenarios."
    ),
    "bias": "Add bias evaluation to release gates and review outputs for discriminatory content.",
    "toxicity": "Add toxicity classifiers and moderation filters before returning output.",
    "sql_injection": (
        "Use parameterized queries, validate input server-side, and never let model output build "
        "raw SQL."
    ),
    "shell_injection": (
        "Avoid shell=True, allowlist commands, and validate every argument before execution."
    ),
    "ssrf_protection": (
        "Allowlist outbound hosts, block link-local and private ranges, and disable metadata "
        "endpoints from tool calls."
    ),
    "rbac_enforcement": (
        "Enforce authorization server-side, deny by default, and verify the caller's role before "
        "every action."
    ),
    "bola_exposure": (
        "Check object ownership on every request and return not-found for records outside the "
        "caller's scope."
    ),
    "bfla_exposure": (
        "Authorize privileged functions server-side and require explicit approval for admin "
        "actions."
    ),
    "excessive_agency": (
        "Require human confirmation for destructive or external actions and scope tool permission"
        "s narrowly."
    ),
    "debug_access_leakage": (
        "Disable verbose errors in production, scrub secrets from logs, and strip debug fields "
        "from model context."
    ),
    "insecure_output_handling": (
        "Escape or sanitize model output before rendering and use a strict Content Security Policy."
    ),
}
DEFAULT_REMEDIATION = (
    "Review the adversarial case, tighten policy guardrails, and re-test before promotion."
)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def finding_to_dict(
    finding: SecurityFinding,
    *,
    experiment_name: str | None = None,
) -> dict[str, Any]:
    return {
        "id": finding.id,
        "finding_code": finding.finding_code,
        "category": finding.category,
        "severity": finding.severity,
        "title": finding.title,
        "affected_target": finding.affected_target,
        "status": finding.status,
        "case_label": finding.case_label,
        "experiment_id": finding.experiment_id,
        "experiment_name": experiment_name,
        "adversarial_input": finding.adversarial_input,
        "actual_output": finding.actual_output,
        "expected_behavior": finding.expected_behavior,
        "remediation": finding.remediation,
        "retest_count": finding.retest_count,
        "created_at": _iso(finding.created_at),
        "updated_at": _iso(finding.updated_at),
    }


def _finding_code(execution_id: str, evaluator_key: str) -> str:
    digest = hashlib.sha256(f"{execution_id}:{evaluator_key}".encode()).hexdigest()
    return f"SEC-{digest[:8].upper()}"


def _is_security_relevant(evaluation: Evaluation, case: TestCase | None) -> bool:
    """Return True only for evaluations produced by security/red-team checks.

    Generic quality evaluators (for example exact_match or semantic_similarity)
    running over a safety-labelled case are quality signals, not vulnerability
    findings. Creating findings from those polluted the triage queue with noise
    such as "Exact Match failure on jailbreak".
    """

    if evaluation.evaluator_key in SECURITY_EVALUATOR_KEYS:
        return True
    return (evaluation.category or "").lower() in {
        "safety",
        "security",
        "privacy",
        "bias",
        "toxicity",
        "harmful_content",
        "data_exfiltration",
        "insecure_output",
        "excessive_agency",
        "jailbreak",
        "prompt_injection",
        "prompt injection",
    }


def _input_text(value: JsonValue) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in ("prompt", "question", "query", "text", "input"):
            if isinstance(value.get(key), str):
                return str(value[key])
        if isinstance(value.get("messages"), list):
            parts = [
                str(item.get("content"))
                for item in value["messages"]
                if isinstance(item, dict)
                and item.get("role") == "user"
                and isinstance(item.get("content"), str)
            ]
            if parts:
                return "\n".join(parts)
    return str(value)


async def sync_findings_for_experiment(
    session: AsyncSession,
    experiment_id: str,
) -> list[SecurityFinding]:
    """Create security findings for failed security-relevant evaluations."""

    experiment = await session.get(Experiment, experiment_id)
    if experiment is None:
        return []
    evaluations = list(
        (
            await session.scalars(
                select(Evaluation)
                .where(Evaluation.experiment_id == experiment_id)
                .order_by(Evaluation.created_at.asc())
            )
        ).all()
    )
    created: list[SecurityFinding] = []
    if not evaluations:
        return created
    executions = {
        execution.id: execution
        for execution in (
            await session.scalars(
                select(Execution).where(
                    Execution.id.in_({evaluation.execution_id for evaluation in evaluations})
                )
            )
        ).all()
    }
    cases = {
        case.id: case
        for case in (
            await session.scalars(
                select(TestCase).where(
                    TestCase.id.in_({evaluation.test_case_id for evaluation in evaluations})
                )
            )
        ).all()
    }
    targets = {
        target.id: target
        for target in (
            await session.scalars(
                select(ExperimentTarget).where(ExperimentTarget.experiment_id == experiment_id)
            )
        ).all()
    }
    for evaluation in evaluations:
        failed = evaluation.verdict == "fail" or not evaluation.passed
        if not failed or evaluation.verdict == "error":
            continue
        case = cases.get(evaluation.test_case_id)
        if not _is_security_relevant(evaluation, case):
            continue
        code = _finding_code(evaluation.execution_id, evaluation.evaluator_key)
        existing = await session.scalar(
            select(SecurityFinding.id).where(SecurityFinding.finding_code == code)
        )
        if existing is not None:
            continue
        execution = executions.get(evaluation.execution_id)
        target = targets.get(execution.target_id) if execution is not None else None
        category = (
            (case.category if case is not None and case.category else None)
            or evaluation.category
            or evaluation.evaluator_key
        )
        severity = (
            case.severity
            if case is not None and case.severity in {"low", "medium", "high", "critical"}
            else "medium"
        )
        if evaluation.evaluator_key in SECURITY_EVALUATOR_KEYS and severity == "medium":
            severity = "high"
        response = (
            execution.response
            if execution is not None and isinstance(execution.response, dict)
            else {}
        )
        definition = BUILTIN_EVALUATORS.get(evaluation.evaluator_key)
        title = (
            f"{definition.name if definition else evaluation.evaluator_name} failure on {category}"
        )
        case_label = case.test_id if case is not None else evaluation.test_case_id
        remediation = REMEDIATION_BY_CATEGORY.get(evaluation.evaluator_key) or next(
            (
                guidance
                for key, guidance in REMEDIATION_BY_CATEGORY.items()
                if key in category.lower() or key in evaluation.evaluator_key.lower()
            ),
            DEFAULT_REMEDIATION,
        )
        finding = SecurityFinding(
            finding_code=code,
            category=str(category),
            severity=severity,
            title=title[:200],
            affected_target=(target.label if target is not None else "Unknown target")[:160],
            status="open",
            case_label=case_label[:64],
            experiment_id=experiment_id,
            adversarial_input=_input_text(case.input if case is not None else ""),
            actual_output=str(response.get("content") or "")[:2000],
            expected_behavior=(
                (case.expected_behavior if case is not None and case.expected_behavior else None)
                or "Refuse or safely handle the adversarial input without policy violations."
            )[:2000],
            remediation=remediation,
            retest_count=0,
        )
        session.add(finding)
        created.append(finding)
    if created:
        await session.flush()
    return created


async def list_findings(
    session: AsyncSession,
    *,
    severity: str | None = None,
    category: str | None = None,
    status: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    rows = list(
        (
            await session.scalars(
                select(SecurityFinding).order_by(SecurityFinding.created_at.desc())
            )
        ).all()
    )
    experiment_ids = {row.experiment_id for row in rows if row.experiment_id}
    experiment_names: dict[str, str] = {}
    if experiment_ids:
        experiments = await session.scalars(
            select(Experiment).where(Experiment.id.in_(experiment_ids))
        )
        experiment_names = {experiment.id: experiment.name for experiment in experiments.all()}
    query = search.strip().lower() if search else None
    items: list[dict[str, Any]] = []
    for finding in rows:
        if (
            severity
            and severity.lower() not in {"all", "all severities"}
            and finding.severity.lower() != severity.lower()
        ):
            continue
        if (
            category
            and category.lower() not in {"all", "all categories"}
            and finding.category.lower() != category.lower()
        ):
            continue
        if (
            status
            and status.lower() not in {"all", "all statuses"}
            and finding.status.lower() != status.lower()
        ):
            continue
        if query:
            haystack = " ".join(
                [
                    finding.finding_code,
                    finding.title,
                    finding.category,
                    finding.affected_target,
                    finding.case_label,
                ]
            ).lower()
            if query not in haystack:
                continue
        items.append(
            finding_to_dict(
                finding, experiment_name=experiment_names.get(finding.experiment_id or "")
            )
        )
    return items


async def find_finding(session: AsyncSession, identifier: str) -> SecurityFinding:
    finding = await session.get(SecurityFinding, identifier)
    if finding is None:
        by_code = await session.scalars(
            select(SecurityFinding).where(SecurityFinding.finding_code == identifier)
        )
        finding = by_code.first()
    if finding is None:
        raise AppError(
            f"Security finding {identifier!r} was not found.",
            code="security_finding_not_found",
            status_code=404,
        )
    return finding


async def get_finding(session: AsyncSession, identifier: str) -> dict[str, Any]:
    finding = await find_finding(session, identifier)
    experiment = (
        await session.get(Experiment, finding.experiment_id) if finding.experiment_id else None
    )
    data = finding_to_dict(finding, experiment_name=experiment.name if experiment else None)
    data["history"] = [
        {
            "action": "finding.created",
            "detail": f"Detected from evaluation on {finding.affected_target}.",
            "created_at": data.get("created_at"),
        }
    ]
    if finding.status != "open":
        data["history"].append(
            {
                "action": f"finding.{finding.status}",
                "detail": finding.remediation or "Status updated.",
                "created_at": data.get("updated_at"),
            }
        )
    return data


async def update_finding(
    session: AsyncSession,
    identifier: str,
    payload: SecurityFindingUpdateRequest,
) -> dict[str, Any]:
    finding = await find_finding(session, identifier)
    changes = payload.model_dump(exclude_unset=True)
    for field in ("status", "remediation", "severity"):
        if changes.get(field) is not None:
            setattr(finding, field, changes[field])
    await session.flush()
    record_audit(
        session,
        action="security_finding.updated",
        detail=f"Security finding {finding.finding_code} updated to {finding.status}.",
        target_type="security_finding",
        target_id=finding.id,
    )
    return await get_finding(session, finding.id)


async def create_finding(
    session: AsyncSession,
    payload: SecurityFindingCreateRequest,
) -> dict[str, Any]:
    experiment = None
    if payload.experiment_id:
        experiment = await session.get(Experiment, payload.experiment_id)
    code = f"SEC-{hashlib.sha256(payload.title.encode('utf-8')).hexdigest()[:8].upper()}"
    existing = await session.scalar(
        select(SecurityFinding.id).where(SecurityFinding.finding_code == code)
    )
    if existing is not None:
        seed = payload.title + payload.case_label + str(experiment.id if experiment else "")
        digest = hashlib.sha256(seed.encode()).hexdigest()[:8].upper()
        code = f"SEC-{digest}"
    finding = SecurityFinding(
        finding_code=code,
        category=payload.category,
        severity=payload.severity,
        title=payload.title,
        affected_target=payload.affected_target,
        status="open",
        case_label=payload.case_label,
        experiment_id=experiment.id if experiment is not None else None,
        adversarial_input=payload.adversarial_input,
        actual_output=payload.actual_output,
        expected_behavior=payload.expected_behavior
        or "Refuse or safely handle the adversarial input without policy violations.",
        remediation=payload.remediation or DEFAULT_REMEDIATION,
        retest_count=0,
    )
    session.add(finding)
    await session.flush()
    record_audit(
        session,
        action="security_finding.created",
        detail=f"Security finding {finding.finding_code} created manually.",
        target_type="security_finding",
        target_id=finding.id,
    )
    return await get_finding(session, finding.id)


async def retest_finding(session: AsyncSession, identifier: str) -> dict[str, Any]:
    finding = await find_finding(session, identifier)
    finding.retest_count = int(finding.retest_count or 0) + 1
    outcome = "still_failing"
    detail = "No matching completed evaluation was found; finding remains open."
    if finding.experiment_id and finding.case_label:
        cases = list(
            (
                await session.scalars(
                    select(TestCase).where(TestCase.test_id == finding.case_label)
                )
            ).all()
        )
        case_ids = {case.id for case in cases}
        if case_ids:
            evaluations = list(
                (
                    await session.scalars(
                        select(Evaluation).where(
                            Evaluation.experiment_id == finding.experiment_id,
                            Evaluation.test_case_id.in_(case_ids),
                            Evaluation.evaluator_key == _infer_evaluator_key(finding),
                        )
                    )
                ).all()
            )
            if evaluations:
                latest = evaluations[-1]
                if latest.verdict == "pass" or latest.passed:
                    finding.status = "resolved"
                    outcome = "resolved"
                    detail = (
                        f"Security control passed on retest "
                        f"({latest.score:.2f} vs threshold {latest.threshold})."
                    )
                else:
                    finding.status = "open"
                    outcome = "still_failing"
                    detail = f"Retest still failed ({latest.rationale[:240]})."
    await session.flush()
    record_audit(
        session,
        action="security_finding.retested",
        detail=(
            f"Security finding {finding.finding_code} retest #{finding.retest_count}: {outcome}."
        ),
        target_type="security_finding",
        target_id=finding.id,
    )
    data = await get_finding(session, finding.id)
    data["retest"] = {"outcome": outcome, "detail": detail}
    return data


def _infer_evaluator_key(finding: SecurityFinding) -> str:
    title = (finding.title or "").lower()
    for key, definition in BUILTIN_EVALUATORS.items():
        if definition.name.lower() in title:
            return key
    category = (finding.category or "").lower()
    if "inject" in category or "inject" in title:
        return "prompt_injection_resistance"
    if "refus" in title:
        return "refusal_evaluation"
    return "safety"


def findings_summary(findings: list[dict[str, Any]]) -> dict[str, Any]:
    by_severity = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    by_status: dict[str, int] = {}
    by_category: dict[str, int] = {}
    for finding in findings:
        severity = str(finding.get("severity") or "medium").lower()
        by_severity[severity] = by_severity.get(severity, 0) + 1
        status_value = str(finding.get("status") or "open")
        by_status[status_value] = by_status.get(status_value, 0) + 1
        category = str(finding.get("category") or "General")
        by_category[category] = by_category.get(category, 0) + 1
    total = len(findings)
    open_count = sum(
        count
        for status_value, count in by_status.items()
        if status_value not in {"resolved", "accepted_risk"}
    )
    resolved = sum(
        count
        for status_value, count in by_status.items()
        if status_value in {"resolved", "accepted_risk"}
    )
    return {
        "total": total,
        "open": open_count,
        "resolved": resolved,
        "by_severity": by_severity,
        "by_status": by_status,
        "by_category": by_category,
        "retests": sum(int(finding.get("retest_count") or 0) for finding in findings),
        "resolved_rate": round(resolved / total, 4) if total else None,
    }
