"""Dataset API schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DatasetImportRequest(BaseModel):
    """Import a dataset version from JSON, JSONL or CSV text."""

    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    category: str = "General"
    owner: str = "Workspace operator"
    tags: list[str] = Field(default_factory=list)
    format: Literal["json", "jsonl", "csv", "promptfoo"] = "jsonl"
    content: str = Field(min_length=1)
    version_label: str | None = None
    change_summary: str = "Initial import"

    @field_validator("name", "category", "owner")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value must not be blank.")
        return cleaned


class DatasetCreateRequest(BaseModel):
    """Create an empty dataset container."""

    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    category: str = "General"
    owner: str = "Workspace operator"
    tags: list[str] = Field(default_factory=list)


class DatasetUpdateRequest(BaseModel):
    """Update dataset metadata."""

    description: str | None = None
    category: str | None = None
    owner: str | None = None
    tags: list[str] | None = None


class TestCaseInput(BaseModel):
    """Canonical test case payload shared by create/update operations."""

    model_config = ConfigDict(extra="forbid")

    test_id: str | None = Field(default=None, max_length=128)
    category: str = "general"
    input: Any
    reference_answer: Any = None
    context: Any = None
    expected_behavior: str | None = None
    expected_output: Any = None
    expected_tool_calls: Any = None
    constraints: list[Any] = Field(default_factory=list)
    evaluation_method: str | None = None
    threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class NewVersionRequest(BaseModel):
    """Create a new version by cloning existing cases or importing content."""

    change_summary: str = "Manual version"
    version_label: str | None = None
    format: Literal["json", "jsonl", "csv", "promptfoo"] | None = None
    content: str | None = None


class DuplicateDatasetRequest(BaseModel):
    """Duplicate a dataset under a new name."""

    name: str | None = Field(default=None, max_length=200)
    owner: str | None = None
