"""Model registry CRUD and connection verification service."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.config import Settings
from modelbench.core.exceptions import AppError
from modelbench.database.models import ModelRecord
from modelbench.providers.registry import (
    PROVIDER_REGISTRY,
    build_provider,
    provider_label,
    supported_provider_types,
)
from modelbench.providers.schemas import ChatMessage, ConnectionResult, ProviderError
from modelbench.providers.schemas import ModelRequest as ProviderModelRequest
from modelbench.providers.service import (
    generate_for_model,
    resolve_provider_config,
    test_model_connection,
)
from modelbench.registry.schemas import (
    ConnectionTestRequest,
    ModelCreateRequest,
    ModelUpdateRequest,
)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def model_to_dict(model: ModelRecord) -> dict[str, Any]:
    """Serialize a model record without exposing any resolved credentials."""

    return {
        "id": model.id,
        "name": model.name,
        "provider_type": model.provider_type,
        "provider_label": provider_label(model.provider_type),
        "model_name": model.model_name,
        "base_url": model.base_url,
        "credential_env_var": model.credential_env_var,
        "options": dict(model.options or {}),
        "active": model.active,
        "connection_status": model.connection_status or "untested",
        "last_connection_test": model.last_connection_test,
        "created_at": _iso(model.created_at),
        "updated_at": _iso(model.updated_at),
    }


def _normalize_provider(provider_type: str) -> str:
    aliases = {
        "google": "gemini",
        "google_gemini": "gemini",
        "custom": "custom_openai",
        "openai_compatible": "custom_openai",
        "claude": "anthropic",
    }
    normalized = provider_type.strip().lower()
    normalized = aliases.get(normalized, normalized)
    if normalized not in PROVIDER_REGISTRY:
        available = ", ".join(supported_provider_types())
        raise AppError(
            f"Unsupported provider type {provider_type!r}.",
            code="unsupported_provider",
            status_code=422,
            details={"available_providers": supported_provider_types(), "available": available},
        )
    return normalized


def provider_catalog(settings: Settings) -> list[dict[str, Any]]:
    """Return provider adapter metadata derived from registered factories."""

    items: list[dict[str, Any]] = []
    for provider_type in supported_provider_types():
        provider = build_provider(provider_type, settings)
        requires_key = provider_type in {"openai", "anthropic", "gemini", "nvidia", "openrouter"}
        items.append(
            {
                "provider_type": provider_type,
                "label": provider_label(provider_type),
                "default_base_url": provider.default_base_url,
                "requires_key": requires_key,
                "supports_models_endpoint": True,
            }
        )
    return items


async def find_model(session: AsyncSession, identifier: str) -> ModelRecord:
    """Resolve a model by UUID or unique name."""

    model = await session.get(ModelRecord, identifier)
    if model is None:
        result = await session.scalars(select(ModelRecord).where(ModelRecord.name == identifier))
        model = result.first()
    if model is None:
        raise AppError(
            f"Model {identifier!r} was not found.",
            code="model_not_found",
            status_code=404,
        )
    return model


async def list_models(
    session: AsyncSession,
    *,
    provider_type: str | None = None,
    status: str | None = None,
    search: str | None = None,
    include_inactive: bool = True,
) -> list[dict[str, Any]]:
    result = await session.scalars(select(ModelRecord).order_by(ModelRecord.created_at.desc()))
    items: list[dict[str, Any]] = []
    query = search.strip().lower() if search else None
    for model in result.all():
        if not include_inactive and not model.active:
            continue
        if provider_type and provider_type.lower() not in {"all", "all providers"}:
            wanted = _normalize_provider(provider_type)
            if model.provider_type != wanted:
                continue
        if status and status.lower() not in {"all", "all statuses"}:
            wanted_status = status.lower()
            current = (model.connection_status or "untested").lower()
            if wanted_status in {"untested", "not tested"} and current == "untested":
                pass
            elif wanted_status == "auth error" and current == "error":
                message = ""
                if isinstance(model.last_connection_test, dict):
                    message = str(model.last_connection_test.get("message", "")).lower()
                if "401" not in message and "auth" not in message and "credential" not in message:
                    continue
            elif current != wanted_status:
                continue
        if query:
            haystack = " ".join(
                [
                    model.name,
                    model.model_name,
                    model.provider_type,
                    model.base_url or "",
                ]
            ).lower()
            if query not in haystack:
                continue
        items.append(model_to_dict(model))
    return items


async def create_model(session: AsyncSession, payload: ModelCreateRequest) -> dict[str, Any]:
    provider_type = _normalize_provider(payload.provider_type)
    existing = await session.scalars(select(ModelRecord).where(ModelRecord.name == payload.name))
    if existing.first() is not None:
        raise AppError(
            f"A model named {payload.name!r} already exists.",
            code="model_name_conflict",
            status_code=409,
        )
    model = ModelRecord(
        name=payload.name,
        provider_type=provider_type,
        model_name=payload.model_name,
        base_url=payload.base_url.strip() if payload.base_url else None,
        credential_env_var=payload.credential_env_var,
        options=payload.options,
        active=payload.active,
        connection_status="untested",
    )
    session.add(model)
    await session.flush()
    return model_to_dict(model)


async def update_model(
    session: AsyncSession,
    identifier: str,
    payload: ModelUpdateRequest,
) -> dict[str, Any]:
    model = await find_model(session, identifier)
    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is not None and changes["name"] != model.name:
        duplicate = await session.scalar(
            select(ModelRecord).where(
                ModelRecord.name == changes["name"],
                ModelRecord.id != model.id,
            )
        )
        if duplicate is not None:
            raise AppError(
                f"A model named {changes['name']!r} already exists.",
                code="model_name_conflict",
                status_code=409,
            )
    for field in ("name", "model_name", "base_url", "credential_env_var", "options", "active"):
        if field in changes:
            value = changes[field]
            if field in {"name", "model_name"} and value is None:
                continue
            setattr(model, field, value)
    if "provider_type" in changes and changes["provider_type"] is not None:
        normalized = _normalize_provider(changes["provider_type"])
        if normalized != model.provider_type:
            model.provider_type = normalized
            model.connection_status = "untested"
            model.last_connection_test = None
    elif any(field in changes for field in ("model_name", "base_url", "credential_env_var")):
        model.connection_status = "untested"
    await session.flush()
    return model_to_dict(model)


async def delete_model(
    session: AsyncSession, identifier: str, *, hard: bool = False
) -> dict[str, Any]:
    model = await find_model(session, identifier)
    if hard:
        await session.delete(model)
        await session.flush()
        return {"id": identifier, "deleted": True}
    model.active = False
    await session.flush()
    return {"id": model.id, "deleted": True, "deactivated": True, **model_to_dict(model)}


async def check_connection(
    session: AsyncSession,
    identifier: str,
    settings: Settings,
    *,
    overrides: ConnectionTestRequest | None = None,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Test connectivity, persist normalized status and return the result."""

    model = await find_model(session, identifier)
    original = {
        "base_url": model.base_url,
        "credential_env_var": model.credential_env_var,
        "model_name": model.model_name,
    }
    if overrides is not None:
        if overrides.base_url is not None:
            model.base_url = overrides.base_url
        if overrides.credential_env_var is not None:
            model.credential_env_var = overrides.credential_env_var
        if overrides.model_name is not None:
            model.model_name = overrides.model_name
    try:
        result: ConnectionResult = await test_model_connection(model, settings, client=client)
    except ProviderError as exc:
        result = ConnectionResult(
            ok=False,
            status="error",
            message=exc.message,
            details={"code": exc.code},
        )
    finally:
        for field, value in original.items():
            setattr(model, field, value)

    serialized = result.model_dump(mode="json")
    if not result.ok:
        serialized["status"] = "error"
        model.connection_status = "error"
    else:
        model.connection_status = "connected"
    model.last_connection_test = serialized
    await session.flush()
    return {"model_id": model.id, **serialized}


async def resolve_model_options(
    session: AsyncSession,
    identifier: str,
) -> tuple[ModelRecord, dict[str, Any]]:
    """Expose resolved provider config for debugging without returning secrets."""

    model = await find_model(session, identifier)
    config = resolve_provider_config(model)
    return model, {
        "model_name": config.model_name,
        "base_url": config.base_url,
        "has_api_key": bool(config.api_key),
    }


async def test_prompt(
    session: AsyncSession,
    identifier: str,
    prompt: str,
    settings: Settings,
) -> dict[str, Any]:
    model = await find_model(session, identifier)
    request = ProviderModelRequest(
        messages=[ChatMessage(role="user", content=prompt)], temperature=0.0, max_tokens=256
    )
    try:
        response = await generate_for_model(model, request, settings)
    except Exception as exc:
        message = getattr(exc, "message", str(exc))
        return {
            "ok": False,
            "model_id": model.id,
            "model_name": model.name,
            "error": message,
            "content": None,
            "usage": None,
            "latency_ms": None,
        }
    return {
        "ok": True,
        "model_id": model.id,
        "model_name": model.name,
        "provider": response.provider,
        "model": response.model,
        "content": response.content,
        "usage": response.usage.model_dump(mode="json"),
        "latency_ms": response.latency_ms,
        "finish_reason": response.finish_reason,
    }
