"""Model registry API schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from modelbench.providers.service import validate_credential_reference


class ModelCreateRequest(BaseModel):
    """Register a model target. Secrets must be environment variable references."""

    name: str = Field(min_length=1, max_length=120)
    provider_type: str = Field(min_length=1, max_length=50)
    model_name: str = Field(min_length=1, max_length=200)
    base_url: str | None = Field(default=None, max_length=500)
    credential_env_var: str | None = Field(default=None, max_length=128)
    options: dict[str, Any] = Field(default_factory=dict)
    active: bool = True

    @field_validator("credential_env_var")
    @classmethod
    def validate_secret_reference(cls, value: str | None) -> str | None:
        return validate_credential_reference(value)

    @field_validator("name", "provider_type", "model_name")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value must not be blank.")
        return cleaned


class ModelUpdateRequest(BaseModel):
    """Partially update a registered model."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    provider_type: str | None = Field(default=None, min_length=1, max_length=50)
    model_name: str | None = Field(default=None, min_length=1, max_length=200)
    base_url: str | None = Field(default=None, max_length=500)
    credential_env_var: str | None = Field(default=None, max_length=128)
    options: dict[str, Any] | None = None
    active: bool | None = None

    @field_validator("credential_env_var")
    @classmethod
    def validate_secret_reference(cls, value: str | None) -> str | None:
        return validate_credential_reference(value)


class ConnectionTestRequest(BaseModel):
    """Optional overrides used by connection tests before saving changes."""

    base_url: str | None = Field(default=None, max_length=500)
    credential_env_var: str | None = Field(default=None, max_length=128)
    model_name: str | None = Field(default=None, max_length=200)

    @field_validator("credential_env_var")
    @classmethod
    def validate_secret_reference(cls, value: str | None) -> str | None:
        return validate_credential_reference(value)


class ModelResponse(BaseModel):
    """Serialized registered model."""

    id: str
    name: str
    provider_type: str
    provider_label: str
    model_name: str
    base_url: str | None
    credential_env_var: str | None
    options: dict[str, Any]
    active: bool
    connection_status: str
    last_connection_test: dict[str, Any] | None = None
    created_at: str | None = None
    updated_at: str | None = None


class ProviderCatalogItem(BaseModel):
    """Provider adapter metadata for registration forms."""

    provider_type: str
    label: str
    default_base_url: str
    requires_key: bool
    supports_models_endpoint: bool = True


class ConnectionTestResponse(BaseModel):
    """Normalized provider connection test result."""

    model_id: str | None = None
    ok: bool
    status: str
    message: str
    latency_ms: float | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    checked_at: str | None = None


__all__ = [
    "ConnectionTestRequest",
    "ConnectionTestResponse",
    "ModelCreateRequest",
    "ModelResponse",
    "ModelUpdateRequest",
    "ProviderCatalogItem",
]
