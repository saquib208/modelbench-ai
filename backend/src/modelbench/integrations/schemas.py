"""Application integration API schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from modelbench.providers.service import validate_credential_reference

IntegrationType = Literal[
    "rest",
    "openai_compatible",
    "fastapi",
    "langserve",
    "langchain",
    "generic_rest",
]


class ApplicationCreateRequest(BaseModel):
    """Register an external AI application for testing and trace ingestion."""

    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    integration_type: IntegrationType = "rest"
    framework: str = Field(default="", max_length=80)
    framework_version: str = Field(default="", max_length=40)
    base_url: str = Field(min_length=1, max_length=500)
    auth_type: Literal["none", "bearer", "api_key"] = "none"
    credential_env_var: str | None = Field(default=None, max_length=160)
    mapping: dict[str, Any] = Field(default_factory=dict)
    health_check_path: str = Field(default="/health", max_length=200)
    probe_interval: str = Field(default="Every 60s", max_length=40)
    options: dict[str, Any] = Field(default_factory=dict)
    active: bool = True

    @field_validator("credential_env_var")
    @classmethod
    def validate_secret_reference(cls, value: str | None) -> str | None:
        return validate_credential_reference(value)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name must not be blank.")
        return cleaned


class ApplicationUpdateRequest(BaseModel):
    """Partially update an application integration."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    integration_type: IntegrationType | None = None
    framework: str | None = Field(default=None, max_length=80)
    framework_version: str | None = Field(default=None, max_length=40)
    base_url: str | None = Field(default=None, min_length=1, max_length=500)
    auth_type: Literal["none", "bearer", "api_key"] | None = None
    credential_env_var: str | None = Field(default=None, max_length=160)
    mapping: dict[str, Any] | None = None
    health_check_path: str | None = Field(default=None, max_length=200)
    probe_interval: str | None = Field(default=None, max_length=40)
    options: dict[str, Any] | None = None
    active: bool | None = None

    @field_validator("credential_env_var")
    @classmethod
    def validate_secret_reference(cls, value: str | None) -> str | None:
        return validate_credential_reference(value)


class ApplicationTestRunRequest(BaseModel):
    """Execute a sample request against an application."""

    input: Any = "Hello from ModelBench AI"
    options: dict[str, Any] = Field(default_factory=dict)


class TraceEvent(BaseModel):
    """A single span-like event recorded inside a trace."""

    model_config = ConfigDict(extra="allow")

    name: str | None = None
    type: str | None = None
    timestamp: str | None = None
    duration_ms: float | None = None
    payload: Any = None


class TraceCreateRequest(BaseModel):
    """SDK-style trace payload pushed from an external application."""

    trace_id: str | None = Field(default=None, max_length=64)
    input: Any = None
    output: Any = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    events: list[Any] = Field(default_factory=list)
    latency_ms: float | None = Field(default=None, ge=0.0)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    redact: bool | None = None


class TraceBatchRequest(BaseModel):
    """Batch ingestion of traces."""

    traces: list[TraceCreateRequest] = Field(min_length=1, max_length=200)


class ApplicationResponse(BaseModel):
    id: str
    name: str
    description: str
    integration_type: str
    type_label: str
    framework: str
    framework_version: str
    base_url: str
    auth_type: str
    credential_env_var: str | None
    mapping: dict[str, Any]
    health_check_path: str
    probe_interval: str
    status: str
    status_message: str | None
    last_latency_ms: float | None
    last_checked_at: str | None
    last_experiment_id: str | None
    active: bool
    options: dict[str, Any]
    trace_count: int = 0
    created_at: str | None
    updated_at: str | None
