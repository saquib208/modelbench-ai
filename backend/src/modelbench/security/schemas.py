"""Security finding schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SecurityFindingUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["open", "in_review", "resolved", "accepted_risk"] | None = None
    remediation: str | None = Field(default=None, max_length=4000)
    severity: Literal["low", "medium", "high", "critical"] | None = None


class SecurityFindingCreateRequest(BaseModel):
    category: str = Field(min_length=1, max_length=80)
    severity: Literal["low", "medium", "high", "critical"]
    title: str = Field(min_length=1, max_length=200)
    affected_target: str = Field(min_length=1, max_length=160)
    case_label: str = ""
    experiment_id: str | None = None
    adversarial_input: str = ""
    actual_output: str = ""
    expected_behavior: str = ""
    remediation: str = ""
