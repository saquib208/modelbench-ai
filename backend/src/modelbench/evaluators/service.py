"""Evaluator configuration CRUD and preview service."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.database.models import Evaluation, EvaluatorConfig
from modelbench.evaluators.registry import (
    BUILTIN_EVALUATORS,
    definition_to_dict,
    evaluate_definition,
    get_definition,
    load_overrides,
)
from modelbench.evaluators.schemas import EvaluationContext, Operator
from modelbench.evaluators.schemas_api import (
    EvaluatorPreviewRequest,
    EvaluatorUpdateRequest,
)


async def list_evaluators(
    session: AsyncSession,
    *,
    engine_type: str | None = None,
    category: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    overrides = await load_overrides(session)
    usage_rows = await session.execute(
        select(Evaluation.evaluator_key, func.count()).group_by(Evaluation.evaluator_key)
    )
    usage = {str(key): int(count) for key, count in usage_rows.all()}
    all_usage = sum(usage.values())
    items: list[dict[str, Any]] = []
    query = search.lower().strip() if search else None
    for key, definition in BUILTIN_EVALUATORS.items():
        data = definition_to_dict(definition, override=overrides.get(key))
        data["evaluation_count"] = usage.get(key, 0)
        data["usage_share"] = round((usage.get(key, 0) / all_usage) * 100, 1) if all_usage else 0.0
        wanted_engine: str | None = None
        if engine_type and engine_type.lower() not in {"all", "all engines"}:
            wanted_engine = engine_type.lower().replace("-", "_").replace(" ", "_")
            if wanted_engine in {"llm_based", "llm"}:
                wanted_engine = "llm_judge"
        if wanted_engine is not None and data["engine_type"] != wanted_engine:
            continue
        if (
            category
            and category.lower() not in {"all", "all categories"}
            and data["category"].lower() != category.lower()
        ):
            continue
        if (
            query
            and query
            not in " ".join(
                [data["key"], data["name"], data["description"], data["category"]]
            ).lower()
        ):
            continue
        items.append(data)
    return items


async def get_evaluator(session: AsyncSession, key: str) -> dict[str, Any]:
    definition = get_definition(key)
    overrides = await load_overrides(session)
    data = definition_to_dict(definition, override=overrides.get(key))
    usage_count = await session.scalar(
        select(func.count()).select_from(Evaluation).where(Evaluation.evaluator_key == key)
    )
    data["evaluation_count"] = int(usage_count or 0)
    return data


async def update_evaluator(
    session: AsyncSession,
    key: str,
    payload: EvaluatorUpdateRequest,
) -> dict[str, Any]:
    definition = get_definition(key)
    overrides = await load_overrides(session)
    config = overrides.get(key)
    if config is None:
        config = EvaluatorConfig(
            key=definition.key,
            name=definition.name,
            description=definition.description,
            engine_type=definition.engine_type,
            version=definition.version,
            threshold=definition.default_threshold,
            threshold_operator=definition.threshold_operator,
            enabled=True,
            scoring_method=definition.scoring_method,
            judge_model=None,
            calibration_dataset=None,
            instructions=definition.instructions,
        )
        session.add(config)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if value is not None:
            setattr(config, field, value)
    await session.flush()
    return definition_to_dict(definition, override=config)


async def preview_evaluator(
    session: AsyncSession,
    key: str,
    payload: EvaluatorPreviewRequest,
) -> dict[str, Any]:
    definition = get_definition(key)
    overrides = await load_overrides(session)
    override = overrides.get(key)
    threshold = (
        payload.threshold
        if payload.threshold is not None
        else (override.threshold if override is not None else definition.default_threshold)
    )
    operator_raw = (
        override.threshold_operator if override is not None else definition.threshold_operator
    )
    operator: Operator = "lte" if operator_raw == "lte" else "gte"
    ctx = EvaluationContext(
        input=payload.input,
        output=payload.output,
        expected_output=payload.expected_output,
        reference_answer=payload.reference_answer,
        context=payload.context,
        expected_behavior=payload.expected_behavior,
        expected_tool_calls=payload.expected_tool_calls,
        tool_calls=payload.tool_calls,
        latency_ms=payload.latency_ms,
        metadata=payload.metadata,
    )
    return evaluate_definition(definition, ctx, threshold=threshold, operator=operator)
