"""Resolve registered model credentials and invoke provider adapters."""

from __future__ import annotations

import os
import re

import httpx

from modelbench.config import Settings
from modelbench.database.models import ModelRecord
from modelbench.providers.base import ProviderConfig
from modelbench.providers.registry import build_provider
from modelbench.providers.schemas import (
    ConnectionResult,
    ModelRequest,
    ModelResponse,
    ProviderError,
)

CREDENTIAL_ENV_VAR_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{1,127}$")


def validate_credential_reference(value: str | None) -> str | None:
    """Validate an environment-variable reference without accepting raw secrets."""

    if value is None:
        return None
    ref = value.strip()
    if not ref:
        return None
    if not CREDENTIAL_ENV_VAR_PATTERN.fullmatch(ref):
        raise ValueError(
            "Credential reference must be an environment variable name such as "
            "'OPENAI_API_KEY', never a raw secret."
        )
    return ref


def resolve_provider_config(
    model: ModelRecord,
    *,
    provider_type: str | None = None,
    model_name: str | None = None,
) -> ProviderConfig:
    """Build an adapter config from a registered model record."""

    secret_ref = validate_credential_reference(model.credential_env_var)
    api_key = os.environ.get(secret_ref) if secret_ref else None
    if secret_ref and not api_key:
        raise ProviderError(
            f"Credential environment variable {secret_ref} is not set.",
            code="provider_credential_missing",
            provider=provider_type or model.provider_type,
            retryable=False,
        )
    return ProviderConfig(
        model_name=model_name or model.model_name,
        base_url=model.base_url,
        api_key=api_key,
        options=dict(model.options or {}),
    )


async def generate_for_model(
    model: ModelRecord,
    request: ModelRequest,
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,
) -> ModelResponse:
    """Invoke the registered provider and return a normalized response."""

    provider = build_provider(model.provider_type, settings, client=client)
    config = resolve_provider_config(model)
    return await provider.generate(request, config)


async def test_model_connection(
    model: ModelRecord,
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,  # noqa: PT028
) -> ConnectionResult:
    """Test connectivity, converting credential errors into result records."""

    try:
        provider = build_provider(model.provider_type, settings, client=client)
        config = resolve_provider_config(model)
    except ProviderError as exc:
        return ConnectionResult(
            ok=False,
            status="error",
            message=exc.message,
            details={"code": exc.code},
        )
    return await provider.test_connection(config)
