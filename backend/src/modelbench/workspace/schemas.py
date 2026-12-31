"""Workspace settings schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class SettingsPatchRequest(BaseModel):
    """Partial update across workspace setting sections."""

    model_config = ConfigDict(extra="forbid")

    general: dict[str, Any] | None = None
    execution: dict[str, Any] | None = None
    notifications: dict[str, Any] | None = None


class ApiKeyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    scope: Literal["admin", "qa_engineer", "security_reviewer", "viewer"] = "viewer"
