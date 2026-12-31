"""Release gate API schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ReleaseGateCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    application_label: str = Field(default="", max_length=160)
    target_id: str | None = None
    baseline_experiment_id: str | None = None
    latest_experiment_id: str | None = None
    policy: dict[str, Any] = Field(default_factory=dict)


class ReleaseGateUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    application_label: str | None = Field(default=None, max_length=160)
    target_id: str | None = None
    baseline_experiment_id: str | None = None
    latest_experiment_id: str | None = None
    policy: dict[str, Any] | None = None
