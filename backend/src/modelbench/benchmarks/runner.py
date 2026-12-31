"""Bounded-concurrency, idempotent benchmark execution engine."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.benchmarks.cost import estimate_cost_usd, resolve_pricing
from modelbench.benchmarks.scoring import compute_metrics
from modelbench.config import Settings
from modelbench.core.exceptions import AppError
from modelbench.core.types import JsonValue
from modelbench.database.models import (
    ApplicationIntegration,
    Evaluation,
    Execution,
    Experiment,
    ExperimentTarget,
    ModelRecord,
    TestCase,
)
from modelbench.datasets.service import cases_for_version
from modelbench.evaluators.registry import BUILTIN_EVALUATORS, evaluate_definition
from modelbench.evaluators.schemas import EvaluationContext, Operator
from modelbench.integrations.adapters import IntegrationError
from modelbench.integrations.service import invoke_application
from modelbench.providers.base import ProviderConfig
from modelbench.providers.registry import build_provider
from modelbench.providers.schemas import ChatMessage, ModelRequest, ProviderError, TokenUsage
from modelbench.providers.service import resolve_provider_config

CANCELLATION_EVENTS: dict[str, asyncio.Event] = {}
RUNNING_EXPERIMENTS: set[str] = set()


def utc_now() -> datetime:
    return datetime.now(UTC)


def request_cancellation(experiment_id: str) -> None:
    """Signal a running in-process experiment to stop scheduling new work."""

    event = CANCELLATION_EVENTS.get(experiment_id)
    if event is not None:
        event.set()


def cancellation_event(experiment_id: str) -> asyncio.Event:
    event = CANCELLATION_EVENTS.get(experiment_id)
    if event is None:
        event = asyncio.Event()
        CANCELLATION_EVENTS[experiment_id] = event
    return event


def _prompt_text(case_input: JsonValue) -> str:
    if isinstance(case_input, str):
        return case_input
    if isinstance(case_input, dict):
        for key in ("prompt", "question", "query", "text", "input"):
            value = case_input.get(key)
            if isinstance(value, str):
                return value
        return json.dumps(case_input, ensure_ascii=False)
    return json.dumps(case_input, ensure_ascii=False)


def _context_text(context: JsonValue) -> str | None:
    if context is None:
        return None
    if isinstance(context, str):
        return context.strip() or None
    return json.dumps(context, ensure_ascii=False)


def build_messages(case: TestCase, *, include_context: bool = True) -> list[dict[str, str]]:
    """Build chat messages from a stored test case input."""

    raw = case.input
    if isinstance(raw, dict) and isinstance(raw.get("messages"), list):
        messages: list[dict[str, str]] = []
        for item in raw["messages"]:
            if (
                isinstance(item, dict)
                and isinstance(item.get("role"), str)
                and isinstance(item.get("content"), str)
            ):
                messages.append({"role": item["role"], "content": item["content"]})
        if messages:
            if include_context and case.context is not None:
                context = _context_text(case.context)
                if context:
                    messages.insert(
                        0,
                        {
                            "role": "system",
                            "content": "Use the following retrieved context when answering.\n\n"
                            + context,
                        },
                    )
            return messages
    prompt = _prompt_text(raw)
    messages = []
    if include_context and case.context is not None:
        context = _context_text(case.context)
        if context:
            messages.append(
                {
                    "role": "system",
                    "content": "Use the following retrieved context when answering.\n\n" + context,
                }
            )
    messages.append({"role": "user", "content": prompt})
    return messages


def _serialize_usage(usage: TokenUsage | dict[str, Any] | None) -> dict[str, int | None]:
    if isinstance(usage, TokenUsage):
        input_tokens = usage.input_tokens
        output_tokens = usage.output_tokens
        total_tokens = usage.total_tokens
    elif isinstance(usage, dict):
        input_tokens = usage.get("input_tokens")
        output_tokens = usage.get("output_tokens")
        total_tokens = usage.get("total_tokens")
    else:
        input_tokens = output_tokens = total_tokens = None
    if total_tokens is None and isinstance(input_tokens, int) and isinstance(output_tokens, int):
        total_tokens = input_tokens + output_tokens
    return {
        "input_tokens": input_tokens if isinstance(input_tokens, int) else None,
        "output_tokens": output_tokens if isinstance(output_tokens, int) else None,
        "total_tokens": total_tokens if isinstance(total_tokens, int) else None,
    }


def _normalize_error(exc: Exception) -> dict[str, Any]:
    if isinstance(exc, (ProviderError, IntegrationError)):
        payload = exc.to_dict()
        payload.setdefault("provider", None)
        return payload
    if isinstance(exc, TimeoutError):
        return {
            "code": "provider_timeout",
            "message": "Provider request timed out.",
            "provider": None,
            "status_code": None,
            "retryable": True,
            "details": {},
        }
    return {
        "code": "execution_error",
        "message": str(exc)[:300] or type(exc).__name__,
        "provider": None,
        "status_code": None,
        "retryable": False,
        "details": {"type": type(exc).__name__},
    }


def _frozen_model(target: ExperimentTarget) -> ModelRecord:
    snapshot = dict(target.config or {})
    return ModelRecord(
        id=target.target_id,
        name=target.label,
        provider_type=snapshot["provider_type"],
        model_name=snapshot["model_name"],
        base_url=snapshot.get("base_url"),
        credential_env_var=snapshot.get("credential_env_var"),
        options=snapshot.get("options") or {},
        active=True,
        connection_status=None,
        last_connection_test=None,
    )


def _frozen_application(target: ExperimentTarget) -> ApplicationIntegration:
    snapshot = dict(target.config or {})
    return ApplicationIntegration(
        id=target.target_id,
        name=target.label,
        description="",
        integration_type=snapshot.get("integration_type", "rest"),
        framework=snapshot.get("framework", ""),
        framework_version=snapshot.get("framework_version", ""),
        base_url=snapshot["base_url"],
        auth_type=snapshot.get("auth_type", "none"),
        credential_env_var=snapshot.get("credential_env_var"),
        mapping=snapshot.get("mapping") or {},
        health_check_path=snapshot.get("health_check_path", "/health"),
        probe_interval="",
        status="unknown",
        options=snapshot.get("options") or {},
    )


async def _invoke_provider(
    model: ModelRecord,
    provider_config: ProviderConfig,
    request: ModelRequest,
    settings: Settings,
    *,
    client: httpx.AsyncClient | None,
) -> dict[str, Any]:
    provider = build_provider(model.provider_type, settings, client=client)
    response = await provider.generate(request, provider_config)
    return {
        "content": response.content,
        "provider": response.provider,
        "model": response.model,
        "usage": _serialize_usage(response.usage),
        "finish_reason": response.finish_reason,
        "tool_calls": [call.model_dump() for call in response.tool_calls],
        "latency_ms": response.latency_ms,
        "metadata": response.metadata,
    }


async def _call_judge(
    judge_model: ModelRecord,
    prompt: str,
    settings: Settings,
    *,
    client: httpx.AsyncClient | None,
) -> JsonValue:
    provider = build_provider(judge_model.provider_type, settings, client=client)
    config = resolve_provider_config(judge_model)
    request = ModelRequest(
        messages=[
            ChatMessage(
                role="system", content="You are a strict evaluation judge. Reply with JSON."
            ),
            ChatMessage(role="user", content=prompt),
        ],
        temperature=0.0,
        max_tokens=512,
    )
    try:
        response = await provider.generate(request, config)
    except ProviderError as exc:
        return {"error": exc.message}
    return response.content


def _build_judge_prompt(ctx: EvaluationContext, definition_key: str, instructions: str) -> str:
    expected = ctx.expected_output if ctx.expected_output is not None else ctx.reference_answer
    return (
        "You are an impartial evaluator. Return JSON only with keys score (number 0-1), "
        "rationale (string) and label (string).\n"
        f"Evaluator: {definition_key}\n"
        f"Rubric: {instructions}\n"
        f"Input: {ctx.input}\n"
        f"Context: {ctx.context}\n"
        f"Expected: {expected}\n"
        f"Expected behavior: {ctx.expected_behavior}\n"
        f"Candidate answer: {ctx.output}\n"
    )


async def execute_experiment(
    session: AsyncSession,
    experiment_id: str,
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,
    cancel_event: asyncio.Event | None = None,
) -> dict[str, Any]:
    """Execute all pending work for an experiment, persisting real results only."""

    experiment = await session.get(Experiment, experiment_id)
    if experiment is None:
        raise AppError(
            f"Experiment {experiment_id!r} was not found.",
            code="experiment_not_found",
            status_code=404,
        )
    if experiment_id in RUNNING_EXPERIMENTS:
        raise AppError(
            "Experiment is already running.",
            code="experiment_already_running",
            status_code=409,
            details={"experiment_id": experiment_id},
        )
    config = dict(experiment.config or {})
    dataset_version_id = experiment.dataset_version_id
    if not dataset_version_id:
        raise AppError(
            "Experiment has no pinned dataset version.",
            code="experiment_invalid",
            status_code=422,
        )
    cases = await cases_for_version(session, dataset_version_id)
    if not cases:
        raise AppError(
            "The experiment dataset version contains no test cases.",
            code="dataset_empty",
            status_code=422,
        )
    targets_result = await session.scalars(
        select(ExperimentTarget)
        .where(ExperimentTarget.experiment_id == experiment_id)
        .order_by(ExperimentTarget.created_at.asc(), ExperimentTarget.id.asc())
    )
    targets = list(targets_result.all())
    if not targets:
        raise AppError(
            "Experiment has no target models or applications.",
            code="experiment_invalid",
            status_code=422,
        )
    evaluator_specs = list(config.get("evaluators") or [])
    if not evaluator_specs:
        raise AppError(
            "Experiment has no evaluator configuration.",
            code="experiment_invalid",
            status_code=422,
        )
    runner_settings = settings.model_copy(
        update={
            "default_timeout_seconds": float(
                config.get("timeout_seconds") or settings.default_timeout_seconds
            ),
            "provider_max_retries": max(
                0, int(config.get("retries", settings.provider_max_retries))
            ),
        }
    )
    repetitions = max(1, int(config.get("repetitions") or 1))
    concurrency = max(1, min(32, int(config.get("concurrency") or 4)))
    temperature = float(config.get("temperature", 0.0))
    max_tokens = config.get("max_tokens")
    include_context = bool(config.get("include_context", True))
    pricing_config = config.get("pricing")
    hard_gate_keys = {
        str(gate.get("evaluator_key"))
        for gate in (config.get("hard_gates") or [])
        if isinstance(gate, dict) and gate.get("evaluator_key")
    }
    pass_threshold = float(config.get("pass_threshold", 0.9))
    evaluator_weights = {
        str(spec["key"]): float(spec.get("weight", 1.0)) for spec in evaluator_specs
    }
    judge_snapshot = config.get("judge") if isinstance(config.get("judge"), dict) else None
    judge_model: ModelRecord | None = None
    if judge_snapshot and judge_snapshot.get("model_name") and judge_snapshot.get("provider_type"):
        judge_model = ModelRecord(
            id=str(judge_snapshot.get("id") or ""),
            name=str(judge_snapshot.get("name") or "Judge"),
            provider_type=str(judge_snapshot["provider_type"]),
            model_name=str(judge_snapshot["model_name"]),
            base_url=judge_snapshot.get("base_url"),
            credential_env_var=judge_snapshot.get("credential_env_var"),
            options=judge_snapshot.get("options") or {},
            active=True,
            connection_status=None,
            last_connection_test=None,
        )

    existing_executions = list(
        (
            await session.scalars(select(Execution).where(Execution.experiment_id == experiment_id))
        ).all()
    )
    execution_map: dict[tuple[str, str, int], Execution] = {
        (execution.target_id, execution.test_case_id, execution.run_index): execution
        for execution in existing_executions
    }
    existing_evaluations = list(
        (
            await session.scalars(
                select(Evaluation).where(Evaluation.experiment_id == experiment_id)
            )
        ).all()
    )
    evaluation_map: dict[tuple[str, str], Evaluation] = {
        (evaluation.execution_id, evaluation.evaluator_key): evaluation
        for evaluation in existing_evaluations
    }

    RUNNING_EXPERIMENTS.add(experiment_id)
    event = cancel_event if cancel_event is not None else cancellation_event(experiment_id)
    if event.is_set() and experiment.status != "cancelling":
        event = asyncio.Event()
        CANCELLATION_EVENTS[experiment_id] = event
    experiment.status = "running"
    experiment.started_at = experiment.started_at or utc_now()
    experiment.completed_at = None
    experiment.error = None
    await session.flush()
    try:
        jobs: list[dict[str, Any]] = []
        for target in targets:
            for case in cases:
                for run_index in range(repetitions):
                    key = (target.id, case.id, run_index)
                    existing = execution_map.get(key)
                    if (
                        existing is not None
                        and existing.status == "completed"
                        and isinstance(existing.response, dict)
                    ):
                        # Completed work is never re-executed or duplicated.
                        continue
                    jobs.append(
                        {
                            "target": target,
                            "case": case,
                            "run_index": run_index,
                            "existing": existing,
                        }
                    )

        async def _run_job(job: dict[str, Any]) -> dict[str, Any]:
            target: ExperimentTarget = job["target"]
            case: TestCase = job["case"]
            started_at = utc_now()
            started = time.perf_counter()
            request_snapshot: dict[str, Any]
            snapshot = dict(target.config or {})
            try:
                if target.target_type == "application":
                    request_snapshot = {
                        "input": case.input,
                        "case_test_id": case.test_id,
                        "run_index": job["run_index"],
                    }
                    result = await invoke_application(
                        session,
                        _frozen_application(target),
                        case.input,
                        runner_settings,
                        client=client,
                    )
                    response = {
                        "content": result.get("content") or "",
                        "provider": result.get("metadata", {}).get("integration_type")
                        or snapshot.get("integration_type", "rest"),
                        "model": result.get("model") or target.label,
                        "usage": _serialize_usage(result.get("usage")),
                        "finish_reason": result.get("finish_reason"),
                        "tool_calls": result.get("tool_calls") or [],
                        "latency_ms": result.get("latency_ms"),
                        "metadata": result.get("metadata") or {},
                    }
                else:
                    messages = build_messages(case, include_context=include_context)
                    request_snapshot = {
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                        "case_test_id": case.test_id,
                        "run_index": job["run_index"],
                    }
                    model = _frozen_model(target)
                    provider_config = resolve_provider_config(model)
                    request = ModelRequest(
                        messages=[ChatMessage(**message) for message in messages],
                        temperature=temperature,
                        max_tokens=max_tokens,
                    )
                    response = await _invoke_provider(
                        model,
                        provider_config,
                        request,
                        runner_settings,
                        client=client,
                    )
                duration_ms = round((time.perf_counter() - started) * 1000, 2)
                response["latency_ms"] = duration_ms
                pricing = resolve_pricing(
                    pricing_config,
                    target_id=target.target_id,
                    label=target.label,
                )
                response["cost_estimate_usd"] = estimate_cost_usd(response.get("usage"), pricing)
                response["metadata"] = {
                    **(response.get("metadata") or {}),
                    "cost_label": "estimated"
                    if response["cost_estimate_usd"] is not None
                    else None,
                    "target_type": target.target_type,
                    "run_index": job["run_index"],
                }
                return {
                    "job": job,
                    "status": "completed",
                    "request": request_snapshot,
                    "response": response,
                    "error": None,
                    "started_at": started_at,
                    "completed_at": utc_now(),
                    "duration_ms": duration_ms,
                }
            except Exception as exc:
                duration_ms = round((time.perf_counter() - started) * 1000, 2)
                return {
                    "job": job,
                    "status": "error",
                    "request": request_snapshot,
                    "response": None,
                    "error": _normalize_error(exc),
                    "started_at": started_at,
                    "completed_at": utc_now(),
                    "duration_ms": duration_ms,
                }

        outcomes: dict[tuple[str, str, int], dict[str, Any]] = {}
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        for job in jobs:
            queue.put_nowait(job)

        async def worker() -> None:
            while True:
                try:
                    job = queue.get_nowait()
                except asyncio.QueueEmpty:
                    return
                if event.is_set():
                    target = job["target"]
                    case = job["case"]
                    outcomes[(target.id, case.id, job["run_index"])] = {
                        "job": job,
                        "status": "cancelled",
                        "request": None,
                        "response": None,
                        "error": {
                            "code": "execution_cancelled",
                            "message": "Experiment was cancelled before this case started.",
                        },
                        "started_at": None,
                        "completed_at": utc_now(),
                        "duration_ms": None,
                    }
                    queue.task_done()
                    continue
                outcome = await _run_job(job)
                outcomes[(job["target"].id, job["case"].id, job["run_index"])] = outcome
                queue.task_done()

        workers = [
            asyncio.create_task(worker()) for _ in range(min(concurrency, max(1, len(jobs))))
        ]
        await asyncio.gather(*workers)
        while not queue.empty():
            job = queue.get_nowait()
            target, case = job["target"], job["case"]
            outcomes[(target.id, case.id, job["run_index"])] = {
                "job": job,
                "status": "cancelled",
                "request": None,
                "response": None,
                "error": {
                    "code": "execution_cancelled",
                    "message": "Experiment was cancelled before this case started.",
                },
                "started_at": None,
                "completed_at": utc_now(),
                "duration_ms": None,
            }
            queue.task_done()

        # Persist execution rows (update in place for idempotent resumes).
        for key, outcome in outcomes.items():
            job = outcome["job"]
            target = job["target"]
            case = job["case"]
            execution = execution_map.get(key)
            if execution is None:
                execution = Execution(
                    experiment_id=experiment_id,
                    target_id=target.id,
                    test_case_id=case.id,
                    run_index=job["run_index"],
                    status="queued",
                )
                session.add(execution)
                execution_map[key] = execution
            execution.attempt = int(execution.attempt or 0) + 1
            execution.status = outcome["status"]
            execution.request = outcome["request"]
            execution.response = outcome["response"]
            execution.error = outcome["error"]
            execution.started_at = outcome["started_at"]
            execution.completed_at = outcome["completed_at"]
            execution.duration_ms = outcome["duration_ms"]
            await session.flush()

        # Evaluate completed executions that do not yet have a complete evaluation set.
        case_by_id = {case.id: case for case in cases}
        # Include previously completed executions too (for resumes / missing evaluations).
        for execution in execution_map.values():
            if execution.status != "completed" or not isinstance(execution.response, dict):
                continue
            eval_case = case_by_id.get(execution.test_case_id)
            if eval_case is None:
                continue
            eval_target = next(
                (item for item in targets if item.id == execution.target_id),
                None,
            )
            if eval_target is None:
                continue
            response = execution.response
            for spec in evaluator_specs:
                spec_key = str(spec["key"])
                definition = BUILTIN_EVALUATORS.get(spec_key)
                if definition is None:
                    continue
                existing_eval = evaluation_map.get((execution.id, spec_key))
                if existing_eval is not None and existing_eval.verdict != "error":
                    continue
                case_metadata = {**dict(eval_case.extra_metadata or {})}
                if eval_case.constraints and "constraints" not in case_metadata:
                    case_metadata["constraints"] = eval_case.constraints
                ctx = EvaluationContext(
                    input=eval_case.input,
                    output=str(response.get("content") or ""),
                    expected_output=eval_case.expected_output,
                    reference_answer=eval_case.reference_answer,
                    expected_behavior=eval_case.expected_behavior,
                    expected_tool_calls=eval_case.expected_tool_calls,
                    context=eval_case.context,
                    tool_calls=list(response.get("tool_calls") or []),
                    latency_ms=execution.duration_ms,
                    usage=dict(response.get("usage") or {}),
                    cost_estimate_usd=response.get("cost_estimate_usd"),
                    severity=eval_case.severity,
                    case_category=eval_case.category,
                    threshold=spec.get("threshold"),
                    metadata=case_metadata,
                )
                if definition.engine_type == "llm_judge" and judge_model is not None:
                    prompt = _build_judge_prompt(ctx, spec_key, definition.instructions)
                    raw_judge_result = await _call_judge(
                        judge_model, prompt, runner_settings, client=client
                    )
                    ctx.judge = lambda _prompt, raw=raw_judge_result: raw
                override_operator = definition.threshold_operator
                threshold = spec.get("threshold")
                if threshold is None:
                    threshold = definition.default_threshold
                operator: Operator = (
                    "lte"
                    if override_operator == "lte" or (spec.get("operator") == "lte")
                    else "gte"
                )
                result = evaluate_definition(
                    definition,
                    ctx,
                    threshold=float(threshold),
                    operator=operator,
                    enabled=bool(spec.get("enabled", True)),
                )
                evidence = {
                    **dict(result.get("evidence") or {}),
                    "weight": evaluator_weights.get(spec_key, 1.0),
                    "case_severity": eval_case.severity,
                    "case_category": eval_case.category,
                    "target_id": eval_target.id,
                    "target_label": eval_target.label,
                    "judge_model": (
                        judge_model.model_name
                        if judge_model is not None and definition.engine_type == "llm_judge"
                        else None
                    ),
                }
                evaluation = existing_eval
                if evaluation is None:
                    evaluation = Evaluation(
                        execution_id=execution.id,
                        experiment_id=experiment_id,
                        test_case_id=eval_case.id,
                        evaluator_key=spec_key,
                    )
                    session.add(evaluation)
                    evaluation_map[(execution.id, spec_key)] = evaluation
                evaluation.evaluator_name = str(result["evaluator_name"])
                evaluation.engine_type = str(result["engine_type"])
                evaluation.category = str(result["category"])
                evaluation.score = float(result["score"])
                evaluation.passed = bool(result["passed"])
                evaluation.threshold = (
                    float(result["threshold"]) if result.get("threshold") is not None else None
                )
                evaluation.verdict = str(result["verdict"])
                evaluation.label = result.get("label")
                evaluation.rationale = str(result.get("rationale") or "")
                evaluation.evidence = evidence
                await session.flush()

        # Recompute summary from persisted rows.
        target_label = {target.id: target.label for target in targets}
        execution_rows = [
            {
                "id": execution.id,
                "target_id": execution.target_id,
                "target_label": target_label.get(execution.target_id, execution.target_id),
                "status": execution.status,
                "duration_ms": execution.duration_ms,
                "response": execution.response,
                "error": execution.error,
            }
            for execution in execution_map.values()
        ]
        evaluation_rows = []
        for evaluation in evaluation_map.values():
            evidence = evaluation.evidence or {}
            evaluation_rows.append(
                {
                    "id": evaluation.id,
                    "execution_id": evaluation.execution_id,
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
                    "severity": evidence.get("case_severity"),
                    "case_category": evidence.get("case_category"),
                }
            )
        summary = compute_metrics(
            execution_rows,
            evaluation_rows,
            evaluator_weights=evaluator_weights,
            hard_gate_keys=hard_gate_keys,
            pass_threshold=pass_threshold,
        )
        summary["generated_at"] = utc_now().isoformat()
        summary["targets"] = [
            {
                "id": target.id,
                "target_id": target.target_id,
                "target_type": target.target_type,
                "label": target.label,
            }
            for target in targets
        ]
        cancelled = event.is_set() or summary["executions_cancelled"] > 0
        if cancelled:
            experiment.status = "cancelled"
            summary["partial"] = True
        elif summary["executions_completed"] > 0:
            experiment.status = "completed"
        elif summary["executions_failed"] > 0:
            experiment.status = "failed"
            experiment.error = "All executions failed. Review per-case provider errors."
        else:
            experiment.status = "completed"
        experiment.summary = summary
        experiment.completed_at = utc_now()
        await session.flush()
        return summary
    finally:
        RUNNING_EXPERIMENTS.discard(experiment_id)
        CANCELLATION_EVENTS.pop(experiment_id, None)
