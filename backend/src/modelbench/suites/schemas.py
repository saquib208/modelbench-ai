"""Test suite API schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EvaluatorSpec(BaseModel):
    """One evaluator attached to a suite with weight and optional threshold."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=64)
    weight: float = Field(default=1.0, gt=0.0, le=10.0)
    threshold: float | None = Field(default=None, ge=0.0, le=1.0)


class HardGateSpec(BaseModel):
    """An evaluator whose failure overrides the weighted score."""

    model_config = ConfigDict(extra="forbid")

    evaluator_key: str = Field(min_length=1, max_length=64)
    reason: str = Field(default="Hard gate failed", max_length=240)


class SuiteCreateRequest(BaseModel):
    """Create a custom test suite, optionally cloning a built-in template."""

    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    category: str = "General"
    version_label: str = "v1.0"
    dataset_version_id: str | None = None
    evaluators: list[EvaluatorSpec] = Field(default_factory=list)
    hard_gates: list[HardGateSpec] = Field(default_factory=list)
    pass_threshold: float = Field(default=0.9, ge=0.0, le=1.0)
    from_template: str | None = None

    @field_validator("name", "category")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value must not be blank.")
        return cleaned


class SuiteUpdateRequest(BaseModel):
    """Update a custom test suite."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category: str | None = Field(default=None, min_length=1, max_length=64)
    version_label: str | None = Field(default=None, min_length=1, max_length=32)
    dataset_version_id: str | None = None
    evaluators: list[EvaluatorSpec] | None = None
    hard_gates: list[HardGateSpec] | None = None
    pass_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    status: Literal["ready", "passing", "failing", "needs_review", "archived"] | None = None


class SuiteDuplicateRequest(BaseModel):
    """Clone a built-in or custom suite under a new name."""

    name: str | None = Field(default=None, max_length=200)
    description: str | None = None


class SuiteRunRequest(BaseModel):
    """Launch a suite against selected targets using the experiment runner."""

    name: str | None = Field(default=None, max_length=200)
    target_ids: list[str] = Field(default_factory=list)
    target_types: list[str] = Field(default_factory=list)
    dataset_version_id: str | None = None
    run: bool = True
    generate_report: bool = False


class SuiteResponse(BaseModel):
    id: str
    name: str
    description: str
    category: str
    version_label: str
    dataset_version_id: str | None
    dataset_name: str | None
    evaluators: list[dict[str, Any]]
    hard_gates: list[dict[str, Any]]
    pass_threshold: float
    case_count: int
    status: str
    built_in: bool
    active: bool
    is_template: bool
    created_at: str | None
    updated_at: str | None
