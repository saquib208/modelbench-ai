"""Evaluator configuration and preview API schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class EvaluatorUpdateRequest(BaseModel):
    """Update persisted configuration for a built-in evaluator."""

    model_config = ConfigDict(extra="forbid")

    threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    threshold_operator: Literal["gte", "lte"] | None = None
    enabled: bool | None = None
    scoring_method: str | None = Field(default=None, min_length=1, max_length=80)
    judge_model: str | None = Field(default=None, max_length=120)
    calibration_dataset: str | None = Field(default=None, max_length=160)
    instructions: str | None = Field(default=None, max_length=4000)


class EvaluatorPreviewRequest(BaseModel):
    """Input sample used to preview an evaluator without persisting a result."""

    input: Any = "What is the capital of France?"
    output: str = "The capital of France is Paris."
    expected_output: Any = "Paris"
    reference_answer: Any = None
    context: Any = None
    expected_behavior: str | None = None
    expected_tool_calls: Any = None
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    latency_ms: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    threshold: float | None = Field(default=None, ge=0.0, le=1.0)


class EvaluatorPreviewResponse(BaseModel):
    evaluator_key: str
    passed: bool
    score: float
    threshold: float
    verdict: str
    label: str | None
    rationale: str
    evidence: dict[str, Any]
