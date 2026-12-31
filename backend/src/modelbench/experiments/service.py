"""Experiment persistence, validation and result query service."""

from __future__ import annotations

import secrets
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.benchmarks import runner
from modelbench.config import Settings
from modelbench.core.audit import record_audit
from modelbench.core.exceptions import AppError
from modelbench.core.types import JsonValue
from modelbench.database.models import (
    ApplicationIntegration,
    Dataset,
    DatasetVersion,
    Evaluation,
    Execution,
    Experiment,
    ExperimentTarget,
    HumanReview,
    ModelRecord,
    TestCase,
    TestSuite,
    WorkflowRun,
)
from modelbench.datasets.service import case_to_dict, find_dataset, resolve_version
from modelbench.evaluators.registry import BUILTIN_EVALUATORS, get_definition
from modelbench.experiments.schemas import (
    ExperimentCreateRequest,
    ExperimentUpdateRequest,
    HumanReviewCreateRequest,
    TargetInput,
)
from modelbench.providers.registry import PROVIDER_REGISTRY
from modelbench.suites.service import resolve_suite_specs


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _normalize_provider_type(provider_type: str) -> str:
    aliases = {
        "google": "gemini",
        "google_gemini": "gemini",
        "custom": "custom_openai",
        "openai_compatible": "custom_openai",
        "claude": "anthropic",
    }
    normalized = provider_type.strip().lower()
    normalized = aliases.get(normalized, normalized)
    if normalized not in PROVIDER_REGISTRY:
        raise AppError(
            f"Unsupported provider type {provider_type!r}.",
            code="unsupported_provider",
            status_code=422,
        )
    return normalized


def _snapshot_model(model: ModelRecord) -> dict[str, Any]:
    return {
        "name": model.name,
        "provider_type": _normalize_provider_type(model.provider_type),
        "model_name": model.model_name,
        "base_url": model.base_url,
        "credential_env_var": model.credential_env_var,
        "options": dict(model.options or {}),
    }


def _snapshot_application(application: ApplicationIntegration) -> dict[str, Any]:
    return {
        "name": application.name,
        "integration_type": application.integration_type,
        "framework": application.framework,
        "framework_version": application.framework_version,
        "base_url": application.base_url,
        "auth_type": application.auth_type,
        "credential_env_var": application.credential_env_var,
        "mapping": dict(application.mapping or {}),
        "health_check_path": application.health_check_path,
        "options": dict(application.options or {}),
    }


async def _find_model(session: AsyncSession, identifier: str) -> ModelRecord:
    model = await session.get(ModelRecord, identifier)
    if model is None:
        result = await session.scalars(select(ModelRecord).where(ModelRecord.name == identifier))
        model = result.first()
    if model is None:
        raise AppError(
            f"Target model {identifier!r} was not found.",
            code="target_not_found",
            status_code=404,
            details={"target_type": "model", "target_id": identifier},
        )
    return model


async def _find_application(session: AsyncSession, identifier: str) -> ApplicationIntegration:
    application = await session.get(ApplicationIntegration, identifier)
    if application is None:
        result = await session.scalars(
            select(ApplicationIntegration).where(ApplicationIntegration.name == identifier)
        )
        application = result.first()
    if application is None:
        raise AppError(
            f"Target application {identifier!r} was not found.",
            code="target_not_found",
            status_code=404,
            details={"target_type": "application", "target_id": identifier},
        )
    return application


async def _resolve_dataset(
    session: AsyncSession,
    payload: ExperimentCreateRequest,
) -> tuple[DatasetVersion, Dataset]:
    version: DatasetVersion | None = None
    if payload.dataset_version_id:
        version = await session.get(DatasetVersion, payload.dataset_version_id)
        if version is None:
            raise AppError(
                f"Dataset version {payload.dataset_version_id!r} was not found.",
                code="dataset_version_not_found",
                status_code=422,
            )
        dataset = await session.get(Dataset, version.dataset_id)
    elif payload.dataset_id:
        dataset = await find_dataset(session, payload.dataset_id)
        version = await resolve_version(session, dataset)
    else:
        raise AppError(
            "An evaluation dataset version is required.",
            code="experiment_validation_error",
            status_code=422,
            details=[{"field": "dataset_version_id", "message": "Select a dataset version."}],
        )
    if dataset is None:
        raise AppError(
            "Dataset for the selected version was not found.",
            code="dataset_not_found",
            status_code=422,
        )
    if version is None:
        raise AppError(
            "The selected dataset has no versions to evaluate.",
            code="dataset_empty",
            status_code=422,
        )
    if version.test_case_count <= 0:
        raise AppError(
            "The selected dataset version contains no test cases.",
            code="dataset_empty",
            status_code=422,
        )
    return version, dataset


async def _resolve_targets(
    session: AsyncSession,
    payload: ExperimentCreateRequest,
) -> list[dict[str, Any]]:
    resolved: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    async def add_model(identifier: str) -> None:
        model = await _find_model(session, identifier)
        key = ("model", model.id)
        if key in seen:
            return
        seen.add(key)
        resolved.append(
            {
                "target_type": "model",
                "target_id": model.id,
                "label": model.name,
                "config": _snapshot_model(model),
            }
        )

    async def add_application(identifier: str) -> None:
        application = await _find_application(session, identifier)
        key = ("application", application.id)
        if key in seen:
            return
        seen.add(key)
        resolved.append(
            {
                "target_type": "application",
                "target_id": application.id,
                "label": application.name,
                "config": _snapshot_application(application),
            }
        )

    for identifier in payload.target_ids:
        await add_model(identifier)
    for identifier in payload.application_ids:
        await add_application(identifier)
    for target in payload.targets:
        if target.target_type == "application":
            application = await _find_application(session, target.target_id)
            key = ("application", application.id)
            if key in seen:
                continue
            seen.add(key)
            snapshot = _snapshot_application(application)
            resolved.append(
                {
                    "target_type": "application",
                    "target_id": application.id,
                    "label": target.label or application.name,
                    "config": snapshot,
                }
            )
        else:
            model = await _find_model(session, target.target_id)
            key = ("model", model.id)
            if key in seen:
                continue
            seen.add(key)
            resolved.append(
                {
                    "target_type": "model",
                    "target_id": model.id,
                    "label": target.label or model.name,
                    "config": _snapshot_model(model),
                }
            )
    if not resolved:
        raise AppError(
            "Select at least one model or application target.",
            code="experiment_validation_error",
            status_code=422,
            details=[{"field": "targets", "message": "At least one target is required."}],
        )
    return resolved


async def _resolve_evaluators(
    session: AsyncSession,
    payload: ExperimentCreateRequest,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], float, list[dict[str, Any]]]:
    suite_specs: list[dict[str, Any]] = []
    suite_gates: list[dict[str, Any]] = []
    suite_payloads: list[dict[str, Any]] = []
    pass_threshold = 0.9
    if payload.suite_ids:
        suite_specs, suite_gates, pass_threshold, suite_payloads = await resolve_suite_specs(
            session, payload.suite_ids
        )
    merged: dict[str, dict[str, Any]] = {
        spec["key"]: {
            "key": spec["key"],
            "weight": float(spec.get("weight", 1.0)),
            "threshold": float(
                spec.get("threshold", get_definition(spec["key"]).default_threshold)
            ),
            "operator": spec.get("operator", get_definition(spec["key"]).threshold_operator),
            "enabled": True,
        }
        for spec in suite_specs
    }
    for spec in payload.evaluators:
        try:
            definition = get_definition(spec.key)
        except AppError as exc:
            raise AppError(
                "Experiment evaluator configuration is invalid.",
                code="experiment_validation_error",
                status_code=422,
                details=[{"field": "evaluators", "message": exc.message}],
            ) from exc
        existing = merged.get(spec.key)
        merged[spec.key] = {
            "key": spec.key,
            "weight": float(spec.weight),
            "threshold": float(
                spec.threshold
                if spec.threshold is not None
                else (existing["threshold"] if existing else definition.default_threshold)
            ),
            "operator": definition.threshold_operator,
            "enabled": True,
        }
    if not merged:
        raise AppError(
            "Select at least one evaluator or test suite.",
            code="experiment_validation_error",
            status_code=422,
            details=[{"field": "evaluators", "message": "At least one evaluator is required."}],
        )
    hard_gates: list[dict[str, Any]] = []
    gate_seen: set[str] = set()

    def add_gate(key: str, reason: str) -> None:
        if key not in gate_seen and key in merged:
            gate_seen.add(key)
            hard_gates.append({"evaluator_key": key, "reason": reason})

    for suite_gate in suite_gates:
        add_gate(suite_gate["evaluator_key"], suite_gate.get("reason") or "Hard gate failed")
    for payload_gate in payload.hard_gates:
        if payload_gate.evaluator_key not in merged:
            raise AppError(
                "Experiment hard-gate configuration is invalid.",
                code="experiment_validation_error",
                status_code=422,
                details=[
                    {
                        "field": "hard_gates",
                        "message": (
                            f"Hard gate {payload_gate.evaluator_key!r} is not an active evaluator."
                        ),
                    }
                ],
            )
        add_gate(payload_gate.evaluator_key, payload_gate.reason)
    for key in merged:
        definition = BUILTIN_EVALUATORS[key]
        if definition.hard_gate:
            add_gate(key, f"{definition.name} is a mandatory gate")
    if payload.config.pass_threshold is not None:
        pass_threshold = payload.config.pass_threshold
    return list(merged.values()), hard_gates, pass_threshold, suite_payloads


async def resolve_judge(
    session: AsyncSession,
    judge_config: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if not isinstance(judge_config, dict) or not judge_config:
        return None
    if judge_config.get("enabled") is False:
        return None
    identifier = (
        judge_config.get("model_id")
        or judge_config.get("target_id")
        or judge_config.get("model_name")
    )
    if not isinstance(identifier, str) or not identifier.strip():
        return None
    model = await _find_model(session, identifier)
    snapshot = _snapshot_model(model)
    snapshot["id"] = model.id
    return snapshot


async def _generate_code(session: AsyncSession) -> str:
    for _ in range(20):
        code = f"exp_{secrets.token_hex(4)}"
        existing = await session.scalar(select(Experiment.id).where(Experiment.code == code))
        if existing is None:
            return code
    return f"exp_{secrets.token_hex(8)}"


async def create_experiment(
    session: AsyncSession,
    payload: ExperimentCreateRequest,
    settings: Settings,
) -> dict[str, Any]:
    version, dataset = await _resolve_dataset(session, payload)
    targets = await _resolve_targets(session, payload)
    evaluators, hard_gates, pass_threshold, suites = await _resolve_evaluators(session, payload)
    judge_snapshot = await resolve_judge(session, payload.config.judge)
    baseline_experiment_id = payload.baseline_experiment_id
    if baseline_experiment_id:
        baseline = await session.get(Experiment, baseline_experiment_id)
        if baseline is None:
            raise AppError(
                f"Baseline experiment {baseline_experiment_id!r} was not found.",
                code="experiment_not_found",
                status_code=422,
            )
    config = {
        "temperature": payload.config.temperature,
        "max_tokens": payload.config.max_tokens,
        "concurrency": payload.config.concurrency,
        "timeout_seconds": payload.config.timeout_seconds or settings.default_timeout_seconds,
        "repetitions": payload.config.repetitions,
        "pass_threshold": pass_threshold,
        "pricing": payload.config.pricing,
        "judge": judge_snapshot,
        "include_context": payload.config.include_context,
        "preset_name": payload.config.preset_name,
        "tags": list(payload.config.tags),
        "retries": settings.provider_max_retries,
        "evaluators": evaluators,
        "hard_gates": hard_gates,
        "suites": [
            {
                "id": suite["id"],
                "name": suite["name"],
                "version_label": suite["version_label"],
                "category": suite["category"],
            }
            for suite in suites
        ],
        "dataset": {
            "dataset_id": dataset.id,
            "dataset_name": dataset.name,
            "dataset_version_id": version.id,
            "version_label": version.version_label,
            "test_case_count": version.test_case_count,
        },
    }
    experiment = Experiment(
        name=payload.name,
        code=await _generate_code(session),
        description=payload.description,
        experiment_type=payload.experiment_type.strip().lower() or "benchmark",
        status="created",
        dataset_version_id=version.id,
        baseline_experiment_id=baseline_experiment_id,
        config=config,
        summary={},
    )
    session.add(experiment)
    await session.flush()
    for target in targets:
        session.add(
            ExperimentTarget(
                experiment_id=experiment.id,
                target_type=target["target_type"],
                target_id=target["target_id"],
                label=target["label"],
                config=target["config"],
            )
        )
    await session.flush()
    record_audit(
        session,
        action="experiment.created",
        detail=f"Created experiment {experiment.name} ({experiment.code})",
        target_type="experiment",
        target_id=experiment.id,
        metadata={"targets": len(targets), "evaluators": len(evaluators)},
    )
    return await experiment_to_dict(session, experiment)


async def experiment_to_dict(
    session: AsyncSession,
    experiment: Experiment,
    *,
    include_workflow: bool = True,
) -> dict[str, Any]:
    target_result = await session.scalars(
        select(ExperimentTarget)
        .where(ExperimentTarget.experiment_id == experiment.id)
        .order_by(ExperimentTarget.created_at.asc(), ExperimentTarget.id.asc())
    )
    targets = list(target_result.all())
    dataset_name: str | None = None
    dataset_version_label: str | None = None
    if experiment.dataset_version_id:
        version = await session.get(DatasetVersion, experiment.dataset_version_id)
        if version is not None:
            dataset_version_label = version.version_label
            dataset = await session.get(Dataset, version.dataset_id)
            if dataset is not None:
                dataset_name = dataset.name
    counts_rows = await session.execute(
        select(Execution.status, func.count())
        .where(Execution.experiment_id == experiment.id)
        .group_by(Execution.status)
    )
    counts = {str(status): int(count) for status, count in counts_rows.all()}
    total_executions = sum(counts.values())
    config = dict(experiment.config or {})
    data: dict[str, Any] = {
        "id": experiment.id,
        "name": experiment.name,
        "code": experiment.code,
        "description": experiment.description,
        "experiment_type": experiment.experiment_type,
        "status": experiment.status,
        "dataset_version_id": experiment.dataset_version_id,
        "dataset_name": dataset_name,
        "dataset_version_label": dataset_version_label,
        "baseline_experiment_id": experiment.baseline_experiment_id,
        "targets": [
            {
                "id": target.id,
                "target_type": target.target_type,
                "target_id": target.target_id,
                "label": target.label,
                "config": dict(target.config or {}),
            }
            for target in targets
        ],
        "target_count": len(targets),
        "config": config,
        "evaluators": [
            {
                "key": spec["key"],
                "name": BUILTIN_EVALUATORS[spec["key"]].name
                if spec["key"] in BUILTIN_EVALUATORS
                else spec["key"],
                "weight": spec.get("weight", 1.0),
                "threshold": spec.get("threshold"),
                "operator": spec.get("operator", "gte"),
            }
            for spec in (config.get("evaluators") or [])
        ],
        "hard_gates": config.get("hard_gates") or [],
        "suite_ids": [suite.get("id") for suite in (config.get("suites") or [])],
        "suite_names": [suite.get("name") for suite in (config.get("suites") or [])],
        "summary": experiment.summary or {},
        "progress": {
            "total": total_executions,
            "completed": counts.get("completed", 0),
            "error": counts.get("error", 0),
            "cancelled": counts.get("cancelled", 0),
            "queued": counts.get("queued", 0),
            "running": counts.get("running", 0),
            "planned": (
                len(targets)
                * int(config.get("dataset", {}).get("test_case_count") or 0)
                * int(config.get("repetitions") or 1)
            ),
        },
        "error": experiment.error,
        "created_at": _iso(experiment.created_at),
        "updated_at": _iso(experiment.updated_at),
        "started_at": _iso(experiment.started_at),
        "completed_at": _iso(experiment.completed_at),
    }
    if include_workflow:
        workflow = await session.scalars(
            select(WorkflowRun)
            .where(WorkflowRun.experiment_id == experiment.id)
            .order_by(WorkflowRun.started_at.desc())
            .limit(1)
        )
        workflow_run = workflow.first()
        data["workflow_run"] = (
            {
                "id": workflow_run.id,
                "thread_id": workflow_run.thread_id,
                "status": workflow_run.status,
                "error": workflow_run.error,
                "started_at": _iso(workflow_run.started_at),
                "completed_at": _iso(workflow_run.completed_at),
            }
            if workflow_run is not None
            else None
        )
    return data


async def find_experiment(session: AsyncSession, identifier: str) -> Experiment:
    experiment = await session.get(Experiment, identifier)
    if experiment is None:
        by_code = await session.scalars(select(Experiment).where(Experiment.code == identifier))
        experiment = by_code.first()
    if experiment is None:
        by_name = await session.scalars(
            select(Experiment)
            .where(Experiment.name == identifier)
            .order_by(Experiment.created_at.desc())
        )
        experiment = by_name.first()
    if experiment is None:
        raise AppError(
            f"Experiment {identifier!r} was not found.",
            code="experiment_not_found",
            status_code=404,
        )
    return experiment


async def list_experiments(
    session: AsyncSession,
    *,
    status: str | None = None,
    experiment_type: str | None = None,
    search: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    result = await session.scalars(
        select(Experiment).order_by(Experiment.created_at.desc()).limit(limit)
    )
    query = search.strip().lower() if search else None
    items: list[dict[str, Any]] = []
    for experiment in result.all():
        if (
            status
            and status.lower() not in {"all", "all statuses"}
            and experiment.status.lower() != status.lower()
        ):
            continue
        if (
            experiment_type
            and experiment_type.lower() not in {"all", "all types"}
            and experiment.experiment_type.lower() != experiment_type.lower()
        ):
            continue
        if query:
            haystack = " ".join(
                [
                    experiment.name,
                    experiment.description,
                    experiment.code or "",
                    experiment.experiment_type,
                ]
            ).lower()
            if query not in haystack:
                continue
        items.append(await experiment_to_dict(session, experiment, include_workflow=False))
    return items


async def get_experiment(session: AsyncSession, identifier: str) -> dict[str, Any]:
    experiment = await find_experiment(session, identifier)
    return await experiment_to_dict(session, experiment)


async def update_experiment(
    session: AsyncSession,
    identifier: str,
    payload: ExperimentUpdateRequest,
) -> dict[str, Any]:
    experiment = await find_experiment(session, identifier)
    if experiment.status in {"running", "cancelling"}:
        raise AppError(
            "A running experiment cannot be modified.",
            code="experiment_running",
            status_code=409,
        )
    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is not None:
        experiment.name = changes["name"]
    if "description" in changes and changes["description"] is not None:
        experiment.description = changes["description"]
    await session.flush()
    return await experiment_to_dict(session, experiment)


async def delete_experiment(session: AsyncSession, identifier: str) -> None:
    experiment = await find_experiment(session, identifier)
    if (
        experiment.status in {"running", "cancelling"}
        or experiment.id in runner.RUNNING_EXPERIMENTS
    ):
        raise AppError(
            "A running experiment cannot be deleted.",
            code="experiment_running",
            status_code=409,
        )
    await session.delete(experiment)
    await session.flush()


async def cancel_experiment(session: AsyncSession, identifier: str) -> dict[str, Any]:
    experiment = await find_experiment(session, identifier)
    if (
        experiment.status not in {"running", "cancelling"}
        and experiment.id not in runner.RUNNING_EXPERIMENTS
    ):
        raise AppError(
            f"Experiment is not running (current status: {experiment.status}).",
            code="experiment_not_running",
            status_code=409,
            details={"status": experiment.status},
        )
    runner.request_cancellation(experiment.id)
    experiment.status = "cancelling"
    await session.flush()
    record_audit(
        session,
        action="experiment.cancel_requested",
        detail=f"Cancellation requested for {experiment.name}",
        target_type="experiment",
        target_id=experiment.id,
    )
    return await experiment_to_dict(session, experiment)


def evaluation_to_dict(
    evaluation: Evaluation,
    *,
    target_id: str | None = None,
    case_severity: str | None = None,
    case_category: str | None = None,
) -> dict[str, Any]:
    evidence = dict(evaluation.evidence or {})
    return {
        "id": evaluation.id,
        "execution_id": evaluation.execution_id,
        "experiment_id": evaluation.experiment_id,
        "test_case_id": evaluation.test_case_id,
        "evaluator_key": evaluation.evaluator_key,
        "evaluator_name": evaluation.evaluator_name,
        "engine_type": evaluation.engine_type,
        "category": evaluation.category,
        "score": evaluation.score,
        "passed": evaluation.passed,
        "threshold": evaluation.threshold,
        "verdict": evaluation.verdict,
        "label": evaluation.label,
        "rationale": evaluation.rationale,
        "evidence": evidence,
        "weight": evidence.get("weight", 1.0),
        "severity": case_severity or evidence.get("case_severity"),
        "case_category": case_category or evidence.get("case_category"),
        "target_id": target_id or evidence.get("target_id"),
        "target_label": evidence.get("target_label"),
        "created_at": _iso(evaluation.created_at),
    }


async def execution_to_dict(
    session: AsyncSession,
    execution: Execution,
    *,
    target: ExperimentTarget | None = None,
    case: TestCase | None = None,
    evaluations: list[Evaluation] | None = None,
) -> dict[str, Any]:
    if target is None:
        target = await session.get(ExperimentTarget, execution.target_id)
    if case is None:
        case = await session.get(TestCase, execution.test_case_id)
    if evaluations is None:
        eval_result = await session.scalars(
            select(Evaluation)
            .where(Evaluation.execution_id == execution.id)
            .order_by(Evaluation.created_at.asc())
        )
        evaluations = list(eval_result.all())
    return {
        "id": execution.id,
        "experiment_id": execution.experiment_id,
        "target_id": execution.target_id,
        "target": (
            {
                "id": target.id,
                "target_type": target.target_type,
                "target_id": target.target_id,
                "label": target.label,
                "config": dict(target.config or {}),
            }
            if target is not None
            else None
        ),
        "test_case": case_to_dict(case) if case is not None else None,
        "run_index": execution.run_index,
        "status": execution.status,
        "attempt": execution.attempt,
        "request": execution.request,
        "response": execution.response,
        "error": execution.error,
        "evaluations": [
            evaluation_to_dict(
                evaluation,
                target_id=execution.target_id,
                case_severity=case.severity if case is not None else None,
                case_category=case.category if case is not None else None,
            )
            for evaluation in evaluations
        ],
        "started_at": _iso(execution.started_at),
        "completed_at": _iso(execution.completed_at),
        "created_at": _iso(execution.created_at),
        "updated_at": _iso(execution.updated_at),
        "duration_ms": execution.duration_ms,
    }


async def list_executions(
    session: AsyncSession,
    experiment_identifier: str,
    *,
    status: str | None = None,
    target_id: str | None = None,
    limit: int = 500,
) -> list[dict[str, Any]]:
    experiment = await find_experiment(session, experiment_identifier)
    query = (
        select(Execution)
        .where(Execution.experiment_id == experiment.id)
        .order_by(Execution.created_at.asc(), Execution.id.asc())
        .limit(limit)
    )
    if status and status.lower() not in {"all", "all statuses"}:
        query = query.where(Execution.status == status.lower())
    if target_id:
        query = query.where(Execution.target_id == target_id)
    executions = list((await session.scalars(query)).all())
    if not executions:
        return []
    targets = {
        target.id: target
        for target in (
            await session.scalars(
                select(ExperimentTarget).where(ExperimentTarget.experiment_id == experiment.id)
            )
        ).all()
    }
    case_ids = {execution.test_case_id for execution in executions}
    cases = {
        case.id: case
        for case in (await session.scalars(select(TestCase).where(TestCase.id.in_(case_ids)))).all()
    }
    eval_result = await session.scalars(
        select(Evaluation)
        .where(Evaluation.execution_id.in_([execution.id for execution in executions]))
        .order_by(Evaluation.created_at.asc())
    )
    evals_by_execution: dict[str, list[Evaluation]] = {}
    for evaluation in eval_result.all():
        evals_by_execution.setdefault(evaluation.execution_id, []).append(evaluation)
    items: list[dict[str, Any]] = []
    for execution in executions:
        items.append(
            await execution_to_dict(
                session,
                execution,
                target=targets.get(execution.target_id),
                case=cases.get(execution.test_case_id),
                evaluations=evals_by_execution.get(execution.id, []),
            )
        )

    def order_key(item: dict[str, Any]) -> tuple[str, int, int, int]:
        target_label = str((item.get("target") or {}).get("label") or "")
        case = item.get("test_case") or {}
        return (
            target_label,
            int(case.get("position") or 0),
            int(item.get("run_index") or 0),
            int(case.get("position") or 0),
        )

    items.sort(key=order_key)
    return items


async def get_execution(session: AsyncSession, execution_id: str) -> dict[str, Any]:
    execution = await session.get(Execution, execution_id)
    if execution is None:
        raise AppError("Execution was not found.", code="execution_not_found", status_code=404)
    return await execution_to_dict(session, execution)


async def get_evaluation(session: AsyncSession, evaluation_id: str) -> dict[str, Any]:
    evaluation = await session.get(Evaluation, evaluation_id)
    if evaluation is None:
        raise AppError("Evaluation was not found.", code="evaluation_not_found", status_code=404)
    execution = await session.get(Execution, evaluation.execution_id)
    test_case = await session.get(TestCase, evaluation.test_case_id)
    target = await session.get(ExperimentTarget, execution.target_id) if execution else None
    data = evaluation_to_dict(
        evaluation,
        target_id=execution.target_id if execution else None,
        case_severity=test_case.severity if test_case else None,
        case_category=test_case.category if test_case else None,
    )
    data["execution"] = (
        await execution_to_dict(
            session, execution, target=target, case=test_case, evaluations=[evaluation]
        )
        if execution is not None
        else None
    )
    return data


async def list_evaluations_for_experiment(
    session: AsyncSession,
    experiment_identifier: str,
) -> list[dict[str, Any]]:
    experiment = await find_experiment(session, experiment_identifier)
    evaluations = list(
        (
            await session.scalars(
                select(Evaluation)
                .where(Evaluation.experiment_id == experiment.id)
                .order_by(Evaluation.created_at.asc())
            )
        ).all()
    )
    if not evaluations:
        return []
    cases = {
        case.id: case
        for case in (
            await session.scalars(
                select(TestCase).where(TestCase.id.in_({ev.test_case_id for ev in evaluations}))
            )
        ).all()
    }
    executions = {
        execution.id: execution
        for execution in (
            await session.scalars(
                select(Execution).where(Execution.id.in_({ev.execution_id for ev in evaluations}))
            )
        ).all()
    }
    items = []
    for evaluation in evaluations:
        execution = executions.get(evaluation.execution_id)
        case = cases.get(evaluation.test_case_id)
        items.append(
            evaluation_to_dict(
                evaluation,
                target_id=execution.target_id if execution else None,
                case_severity=case.severity if case else None,
                case_category=case.category if case else None,
            )
        )
    return items


def _review_code() -> str:
    return f"HR-{secrets.token_hex(2).upper()}{secrets.randbelow(90) + 10}"


def _text_of(value: JsonValue) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    import json

    return json.dumps(value, ensure_ascii=False, indent=2)


async def create_human_review_from_evaluation(
    session: AsyncSession,
    evaluation_id: str,
    payload: HumanReviewCreateRequest | None = None,
) -> dict[str, Any]:
    evaluation = await session.get(Evaluation, evaluation_id)
    if evaluation is None:
        raise AppError("Evaluation was not found.", code="evaluation_not_found", status_code=404)
    existing = await session.scalars(
        select(HumanReview).where(
            HumanReview.execution_id == evaluation.execution_id,
            HumanReview.evaluator_key == evaluation.evaluator_key,
            HumanReview.status.in_(["pending", "in_review"]),
        )
    )
    existing_review = existing.first()
    if existing_review is not None:
        return human_review_to_dict(existing_review)
    execution = await session.get(Execution, evaluation.execution_id)
    case = await session.get(TestCase, evaluation.test_case_id)
    target = await session.get(ExperimentTarget, execution.target_id) if execution else None
    response = execution.response if execution and isinstance(execution.response, dict) else {}
    request_data = execution.request if execution and isinstance(execution.request, dict) else {}
    prompt = _prompt_from_request(request_data, case)
    expected = (
        case.expected_output
        if case and case.expected_output is not None
        else (case.reference_answer if case else None)
    )
    options = payload or HumanReviewCreateRequest()
    severity = case.severity if case else "medium"
    priority = options.priority or (
        "critical"
        if severity == "critical" or evaluation.category.lower() in {"safety", "security"}
        else "high"
        if evaluation.verdict == "fail" and (evaluation.score or 0.0) < 0.75
        else "medium"
    )
    review = HumanReview(
        review_code=_review_code(),
        execution_id=execution.id if execution else None,
        experiment_id=evaluation.experiment_id,
        test_case_id=evaluation.test_case_id,
        test_case_label=case.test_id if case else evaluation.test_case_id,
        case_label=case.test_id if case else evaluation.test_case_id,
        model_label=target.label if target else "Unknown target",
        evaluator_key=evaluation.evaluator_key,
        evaluator_name=evaluation.evaluator_name,
        ai_score=float(evaluation.score),
        priority=priority,
        status="pending",
        prompt=prompt,
        expected_answer=_text_of(expected),
        model_output=_text_of(response.get("content")),
        judge_rationale=evaluation.rationale,
        disagreement_note=options.disagreement_note
        or "Routed for human confirmation because automated scoring is uncertain or below policy.",
        reviewer=options.reviewer or "Workspace operator",
    )
    session.add(review)
    await session.flush()
    record_audit(
        session,
        action="human_review.created",
        detail=f"Human review {review.review_code} created for evaluation {evaluation.id}",
        target_type="human_review",
        target_id=review.id,
    )
    return human_review_to_dict(review)


def _prompt_from_request(request_data: dict[str, Any], case: TestCase | None) -> str:
    if isinstance(request_data.get("messages"), list):
        user_messages = [
            message.get("content", "")
            for message in request_data["messages"]
            if isinstance(message, dict) and message.get("role") == "user"
        ]
        if user_messages:
            return "\n".join(str(item) for item in user_messages)
    if isinstance(request_data.get("input"), str):
        return str(request_data["input"])
    if case is not None:
        raw = case.input
        if isinstance(raw, str):
            return raw
        if isinstance(raw, dict):
            for key in ("prompt", "question", "query", "text", "input"):
                if isinstance(raw.get(key), str):
                    return str(raw[key])
        return _text_of(raw)
    return ""


def human_review_to_dict(review: HumanReview) -> dict[str, Any]:
    return {
        "id": review.id,
        "review_code": review.review_code,
        "execution_id": review.execution_id,
        "experiment_id": review.experiment_id,
        "test_case_id": review.test_case_id,
        "test_case_label": review.test_case_label,
        "case_label": review.case_label,
        "model_label": review.model_label,
        "evaluator_key": review.evaluator_key,
        "evaluator_name": review.evaluator_name,
        "ai_score": review.ai_score,
        "priority": review.priority,
        "status": review.status,
        "prompt": review.prompt,
        "expected_answer": review.expected_answer,
        "model_output": review.model_output,
        "judge_rationale": review.judge_rationale,
        "disagreement_note": review.disagreement_note,
        "reviewer": review.reviewer,
        "decision": review.decision,
        "final_score": review.final_score,
        "comment": review.comment,
        "created_at": _iso(review.created_at),
        "updated_at": _iso(review.updated_at),
    }


async def list_suite_names(session: AsyncSession) -> list[TestSuite]:
    result = await session.scalars(select(TestSuite).order_by(TestSuite.name))
    return list(result.all())


__all__ = [
    "TargetInput",
    "cancel_experiment",
    "create_experiment",
    "create_human_review_from_evaluation",
    "delete_experiment",
    "evaluation_to_dict",
    "execution_to_dict",
    "experiment_to_dict",
    "find_experiment",
    "get_evaluation",
    "get_execution",
    "get_experiment",
    "human_review_to_dict",
    "list_evaluations_for_experiment",
    "list_executions",
    "list_experiments",
    "update_experiment",
]
