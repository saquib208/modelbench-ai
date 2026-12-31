"""Experiment API schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from modelbench.suites.schemas import EvaluatorSpec, HardGateSpec


class TargetInput(BaseModel):
    """Reference to a model or application target."""

    model_config = ConfigDict(extra="forbid")

    target_type: Literal["model", "application"] = "model"
    target_id: str = Field(min_length=1, max_length=64)
    label: str | None = Field(default=None, max_length=200)
    config: dict[str, Any] = Field(default_factory=dict)


class ExperimentConfigInput(BaseModel):
    """Runtime controls frozen into the experiment config snapshot."""

    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=1, le=200_000)
    concurrency: int = Field(default=4, ge=1, le=32)
    timeout_seconds: float | None = Field(default=None, gt=0.0, le=600.0)
    repetitions: int = Field(default=1, ge=1, le=10)
    pass_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    pricing: dict[str, Any] | None = None
    judge: dict[str, Any] | None = None
    include_context: bool = True
    preset_name: str | None = Field(default=None, max_length=120)
    tags: list[str] = Field(default_factory=list)


class ExperimentCreateRequest(BaseModel):
    """Create a benchmark experiment with a frozen configuration snapshot."""

    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    experiment_type: str = Field(default="benchmark", max_length=64)
    dataset_version_id: str | None = None
    dataset_id: str | None = None
    target_ids: list[str] = Field(default_factory=list)
    application_ids: list[str] = Field(default_factory=list)
    targets: list[TargetInput] = Field(default_factory=list)
    suite_ids: list[str] = Field(default_factory=list)
    evaluators: list[EvaluatorSpec] = Field(default_factory=list)
    hard_gates: list[HardGateSpec] = Field(default_factory=list)
    baseline_experiment_id: str | None = None
    config: ExperimentConfigInput = Field(default_factory=ExperimentConfigInput)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Experiment name must not be blank.")
        return cleaned


class ExperimentUpdateRequest(BaseModel):
    """Rename or describe a created experiment; config stays frozen once run."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None


class ExperimentRunRequest(BaseModel):
    """Run or resume an experiment."""

    generate_report: bool = False
    report_title: str | None = Field(default=None, max_length=200)
    background: bool = False


class HumanReviewCreateRequest(BaseModel):
    """Create a human review request from an evaluation."""

    reviewer: str | None = Field(default=None, max_length=120)
    priority: Literal["low", "medium", "high", "critical"] | None = None
    disagreement_note: str | None = Field(default=None, max_length=2000)


class HumanReviewUpdateRequest(BaseModel):
    """Adjudicate or reassign a human review item."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["accept_ai", "override_correct", "override_incorrect", "escalate"] | None = (
        None
    )
    status: Literal["pending", "in_review", "resolved", "escalated"] | None = None
    final_score: float | None = Field(default=None, ge=0.0, le=1.0)
    comment: str | None = Field(default=None, max_length=4000)
    reviewer: str | None = Field(default=None, max_length=120)
    priority: Literal["low", "medium", "high", "critical"] | None = None


class HumanReviewCreateManualRequest(BaseModel):
    """Create a manual review item when no evaluation exists yet."""

    case_label: str = Field(min_length=1, max_length=64)
    model_label: str = Field(min_length=1, max_length=120)
    evaluator_key: str = Field(min_length=1, max_length=64)
    ai_score: float = Field(ge=0.0, le=1.0)
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    prompt: str = ""
    expected_answer: str = ""
    model_output: str = ""
    judge_rationale: str = ""
    disagreement_note: str = ""
