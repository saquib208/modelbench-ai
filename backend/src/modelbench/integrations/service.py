"""External application integration persistence and trace ingestion service."""

from __future__ import annotations

import hashlib
import re
import secrets
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.config import Settings
from modelbench.core.exceptions import AppError
from modelbench.core.types import JsonValue
from modelbench.database.models import ApplicationIntegration, TraceRecord
from modelbench.integrations.adapters import (
    TYPE_LABELS,
    IntegrationError,
    build_application_adapter,
    validate_application_base_url,
    validate_path,
)
from modelbench.integrations.schemas import (
    ApplicationCreateRequest,
    ApplicationTestRunRequest,
    ApplicationUpdateRequest,
    TraceCreateRequest,
)

_SENSITIVE_KEYS = {
    "authorization",
    "api_key",
    "apikey",
    "api-key",
    "x-api-key",
    "password",
    "passwd",
    "secret",
    "client_secret",
    "access_token",
    "refresh_token",
    "token",
    "credential",
    "credentials",
    "cookie",
    "set-cookie",
    "private_key",
    "session_cookie",
}
_SECRET_VALUE_PATTERNS = (
    re.compile(r"(?i)bearer\s+[a-z0-9._\-]{8,}"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{12,}\b"),
    re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[=:]\s*[^\s,;\"']{4,}"),
)


def _iso(value: JsonValue) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def type_label(integration_type: str) -> str:
    return TYPE_LABELS.get(integration_type, integration_type.replace("_", " ").title())


def application_to_dict(
    application: ApplicationIntegration,
    *,
    trace_count: int = 0,
) -> dict[str, Any]:
    return {
        "id": application.id,
        "name": application.name,
        "description": application.description,
        "integration_type": application.integration_type,
        "type_label": type_label(application.integration_type),
        "framework": application.framework,
        "framework_version": application.framework_version,
        "base_url": application.base_url,
        "auth_type": application.auth_type,
        "credential_env_var": application.credential_env_var,
        "mapping": dict(application.mapping or {}),
        "health_check_path": application.health_check_path,
        "probe_interval": application.probe_interval,
        "status": application.status,
        "status_message": application.status_message,
        "last_latency_ms": application.last_latency_ms,
        "last_checked_at": application.last_checked_at,
        "last_experiment_id": application.last_experiment_id,
        "active": application.active,
        "options": dict(application.options or {}),
        "trace_count": trace_count,
        "created_at": _iso(application.created_at),
        "updated_at": _iso(application.updated_at),
    }


def trace_to_dict(trace: TraceRecord) -> dict[str, Any]:
    return {
        "id": trace.id,
        "application_id": trace.application_id,
        "trace_code": trace.trace_code,
        "input": trace.input,
        "output": trace.output,
        "metadata": trace.metadata_json,
        "events": trace.events,
        "latency_ms": trace.latency_ms,
        "input_tokens": trace.input_tokens,
        "output_tokens": trace.output_tokens,
        "created_at": _iso(trace.created_at),
    }


def _validate_application_payload(
    settings: Settings,
    *,
    base_url: str,
    health_check_path: str,
    mapping: dict[str, Any],
) -> None:
    validate_application_base_url(base_url, settings, resolve_dns=False)
    validate_path(health_check_path or "/health", field="health_check_path")
    for key in ("request_path", "chat_path", "input_field", "response_path", "tool_calls_path"):
        value = mapping.get(key)
        if key in {"request_path", "chat_path"} and isinstance(value, str) and value:
            validate_path(value, field=f"mapping.{key}")


async def _trace_count(session: AsyncSession, application_id: str) -> int:
    count = await session.scalar(
        select(func.count())
        .select_from(TraceRecord)
        .where(TraceRecord.application_id == application_id)
    )
    return int(count or 0)


async def find_application(session: AsyncSession, identifier: str) -> ApplicationIntegration:
    application = await session.get(ApplicationIntegration, identifier)
    if application is None:
        by_name = await session.scalars(
            select(ApplicationIntegration).where(ApplicationIntegration.name == identifier)
        )
        application = by_name.first()
    if application is None:
        raise AppError(
            f"Application {identifier!r} was not found.",
            code="application_not_found",
            status_code=404,
        )
    return application


async def list_applications(
    session: AsyncSession,
    *,
    search: str | None = None,
    integration_type: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    result = await session.scalars(
        select(ApplicationIntegration).order_by(ApplicationIntegration.created_at.desc())
    )
    rows = list(result.all())
    counts_result = await session.execute(
        select(TraceRecord.application_id, func.count()).group_by(TraceRecord.application_id)
    )
    counts = {str(app_id): int(count) for app_id, count in counts_result.all()}
    query = search.lower().strip() if search else None
    items: list[dict[str, Any]] = []
    for application in rows:
        if (
            integration_type
            and integration_type.lower() not in {"all", "all types"}
            and application.integration_type != integration_type.lower()
        ):
            continue
        if (
            status
            and status.lower() not in {"all", "all statuses"}
            and application.status.lower() != status.lower()
        ):
            continue
        if query:
            haystack = " ".join(
                [
                    application.name,
                    application.description,
                    application.framework,
                    application.base_url,
                ]
            ).lower()
            if query not in haystack:
                continue
        items.append(application_to_dict(application, trace_count=counts.get(application.id, 0)))
    return items


async def get_application(session: AsyncSession, identifier: str) -> dict[str, Any]:
    application = await find_application(session, identifier)
    return application_to_dict(
        application,
        trace_count=await _trace_count(session, application.id),
    )


async def create_application(
    session: AsyncSession,
    payload: ApplicationCreateRequest,
    settings: Settings,
) -> dict[str, Any]:
    _validate_application_payload(
        settings,
        base_url=payload.base_url,
        health_check_path=payload.health_check_path,
        mapping=payload.mapping,
    )
    duplicate = await session.scalars(
        select(ApplicationIntegration).where(ApplicationIntegration.name == payload.name)
    )
    if duplicate.first() is not None:
        raise AppError(
            f"An application named {payload.name!r} already exists.",
            code="application_name_conflict",
            status_code=409,
        )
    if payload.auth_type != "none" and not payload.credential_env_var:
        raise AppError(
            "Authentication requires a credential environment variable reference.",
            code="credential_reference_required",
            status_code=422,
            details=[
                {"field": "credential_env_var", "message": "Required for authenticated apps."}
            ],
        )
    application = ApplicationIntegration(
        name=payload.name,
        description=payload.description,
        integration_type=payload.integration_type,
        framework=payload.framework,
        framework_version=payload.framework_version,
        base_url=payload.base_url.rstrip("/"),
        auth_type=payload.auth_type,
        credential_env_var=payload.credential_env_var,
        mapping=payload.mapping,
        health_check_path=payload.health_check_path,
        probe_interval=payload.probe_interval,
        status="unknown",
        active=payload.active,
        options=payload.options,
    )
    session.add(application)
    await session.flush()
    return application_to_dict(application)


async def update_application(
    session: AsyncSession,
    identifier: str,
    payload: ApplicationUpdateRequest,
    settings: Settings,
) -> dict[str, Any]:
    application = await find_application(session, identifier)
    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is not None and changes["name"] != application.name:
        duplicate = await session.scalar(
            select(ApplicationIntegration).where(
                ApplicationIntegration.name == changes["name"],
                ApplicationIntegration.id != application.id,
            )
        )
        if duplicate is not None:
            raise AppError(
                f"An application named {changes['name']!r} already exists.",
                code="application_name_conflict",
                status_code=409,
            )
    prospective_base = changes.get("base_url", application.base_url)
    prospective_health = changes.get("health_check_path", application.health_check_path)
    prospective_mapping = changes.get("mapping", application.mapping or {})
    if any(key in changes for key in ("base_url", "health_check_path", "mapping")):
        _validate_application_payload(
            settings,
            base_url=prospective_base,
            health_check_path=prospective_health,
            mapping=prospective_mapping,
        )
    for field in (
        "name",
        "description",
        "integration_type",
        "framework",
        "framework_version",
        "base_url",
        "auth_type",
        "credential_env_var",
        "mapping",
        "health_check_path",
        "probe_interval",
        "options",
        "active",
    ):
        if field in changes and changes[field] is not None:
            setattr(application, field, changes[field])
    if "base_url" in changes or "health_check_path" in changes or "integration_type" in changes:
        application.status = "unknown"
        application.status_message = None
    await session.flush()
    return application_to_dict(
        application,
        trace_count=await _trace_count(session, application.id),
    )


async def delete_application(session: AsyncSession, identifier: str) -> None:
    application = await find_application(session, identifier)
    await session.delete(application)
    await session.flush()


@asynccontextmanager
async def _http_client(
    settings: Settings,
    client: httpx.AsyncClient | None,
) -> AsyncIterator[httpx.AsyncClient]:
    if client is not None:
        yield client
        return
    timeout = httpx.Timeout(settings.default_timeout_seconds)
    async with httpx.AsyncClient(timeout=timeout) as created:
        yield created


async def run_test_connection(
    session: AsyncSession,
    identifier: str,
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    application = await find_application(session, identifier)
    adapter = build_application_adapter(application, settings)
    async with _http_client(settings, client) as http_client:
        try:
            result = await adapter.test_connection(http_client)
        except IntegrationError as exc:
            await _record_failed_check(session, application, exc.message, exc.code)
            raise AppError(
                exc.message,
                code=exc.code,
                status_code=exc.status_code,
                details=exc.details,
            ) from exc
    application.status = result.status
    application.status_message = result.message
    application.last_latency_ms = result.latency_ms
    application.last_checked_at = _now_iso()
    await session.flush()
    return {
        "application_id": application.id,
        **result.model_dump(mode="json"),
    }


async def _record_failed_check(
    session: AsyncSession,
    application: ApplicationIntegration,
    message: str,
    code: str,
) -> None:
    application.status = "error"
    application.status_message = message[:300]
    application.last_checked_at = _now_iso()
    await session.flush()


async def invoke_application(
    session: AsyncSession,
    application: ApplicationIntegration,
    sample_input: JsonValue,
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Invoke an application adapter and return a normalized response."""

    adapter = build_application_adapter(application, settings)
    async with _http_client(settings, client) as http_client:
        try:
            return await adapter.invoke(http_client, sample_input)
        except IntegrationError as exc:
            if exc.code != "integration_credential_missing":
                application.status = "error"
                application.status_message = exc.message[:300]
                application.last_checked_at = _now_iso()
                await session.flush()
            raise


async def test_run_application(
    session: AsyncSession,
    identifier: str,
    payload: ApplicationTestRunRequest,
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,  # noqa: PT028
) -> dict[str, Any]:
    application = await find_application(session, identifier)
    started = time.perf_counter()
    try:
        result = await invoke_application(
            session, application, payload.input, settings, client=client
        )
    except IntegrationError as exc:
        return {
            "application_id": application.id,
            "ok": False,
            "status": "error",
            "content": None,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "usage": None,
            "tool_calls": [],
            "metadata": {"code": exc.code},
            "message": exc.message,
        }
    return {
        "application_id": application.id,
        "ok": True,
        "status": "completed",
        "content": result.get("content"),
        "model": result.get("model"),
        "latency_ms": result.get("latency_ms"),
        "usage": result.get("usage"),
        "tool_calls": result.get("tool_calls", []),
        "metadata": result.get("metadata", {}),
        "message": "Sample request completed.",
    }


_SENSITIVE_KEY_FRAGMENTS = (
    "api_key",
    "apikey",
    "api-key",
    "authorization",
    "password",
    "passwd",
    "secret",
    "credential",
    "cookie",
    "private_key",
)


def _is_sensitive_key(key: str, extra_keys: set[str]) -> bool:
    lowered = key.strip().lower()
    if lowered in extra_keys:
        return True
    if lowered in _SENSITIVE_KEYS:
        return True
    # "input_tokens" / "output_tokens" are usage counters, not secrets.
    if lowered in {"input_tokens", "output_tokens", "total_tokens", "token_count"}:
        return False
    return any(fragment in lowered for fragment in _SENSITIVE_KEY_FRAGMENTS)


def _scrub_string(value: str) -> str:
    scrubbed = value
    for pattern in _SECRET_VALUE_PATTERNS:
        scrubbed = pattern.sub("[REDACTED]", scrubbed)
    return scrubbed


def redact_payload(value: JsonValue, *, extra_keys: set[str] | None = None) -> JsonValue:
    """Recursively redact credentials and high-risk secret values."""

    extra = extra_keys or set()
    if isinstance(value, dict):
        return {
            key: "[REDACTED]"
            if _is_sensitive_key(str(key), extra)
            else redact_payload(item, extra_keys=extra)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_payload(item, extra_keys=extra) for item in value]
    if isinstance(value, tuple):
        return [redact_payload(item, extra_keys=extra) for item in value]
    if isinstance(value, str):
        return _scrub_string(value)
    return value


def _trace_fingerprint(trace: TraceRecord) -> str:
    import json

    canonical = json.dumps(
        {
            "application_id": trace.application_id,
            "input": trace.input,
            "output": trace.output,
            "metadata": trace.metadata_json,
            "events": trace.events,
        },
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def ingest_trace(
    session: AsyncSession,
    identifier: str,
    payload: TraceCreateRequest,
) -> dict[str, Any]:
    application = await find_application(session, identifier)
    options = application.options or {}
    should_redact = (
        payload.redact if payload.redact is not None else bool(options.get("redact_traces", True))
    )
    extra_keys = {
        str(key).lower() for key in (options.get("redaction_keys") or []) if isinstance(key, str)
    }
    trace_input = payload.input
    trace_output = payload.output
    trace_metadata = dict(payload.metadata)
    trace_events = list(payload.events)
    if should_redact:
        trace_input = redact_payload(trace_input, extra_keys=extra_keys)
        trace_output = redact_payload(trace_output, extra_keys=extra_keys)
        trace_metadata = redact_payload(trace_metadata, extra_keys=extra_keys)
        trace_events = redact_payload(trace_events, extra_keys=extra_keys)
    trace_code = (payload.trace_id or "").strip() or f"trace_{secrets.token_hex(6)}"
    if len(trace_code) > 64:
        raise AppError(
            "trace_id must be 64 characters or fewer.",
            code="trace_validation_error",
            status_code=422,
            details=[{"field": "trace_id", "message": "Maximum length is 64 characters."}],
        )
    existing = await session.scalars(
        select(TraceRecord).where(
            TraceRecord.application_id == application.id,
            TraceRecord.trace_code == trace_code,
        )
    )
    duplicate = existing.first()
    trace = TraceRecord(
        application_id=application.id,
        trace_code=trace_code,
        input=trace_input,
        output=trace_output,
        metadata_json=trace_metadata,
        events=trace_events,
        latency_ms=payload.latency_ms,
        input_tokens=payload.input_tokens,
        output_tokens=payload.output_tokens,
    )
    if duplicate is not None and _trace_fingerprint(duplicate) == _trace_fingerprint(trace):
        return {**trace_to_dict(duplicate), "duplicate": True}
    if duplicate is not None:
        trace_code = f"{trace_code}-{secrets.token_hex(3)}"[:64]
        trace.trace_code = trace_code
    session.add(trace)
    await session.flush()
    if payload.latency_ms is not None:
        application.last_latency_ms = payload.latency_ms
    return {**trace_to_dict(trace), "duplicate": False}


async def list_traces(
    session: AsyncSession,
    application_id: str,
    *,
    limit: int = 50,
) -> list[dict[str, Any]]:
    result = await session.scalars(
        select(TraceRecord)
        .where(TraceRecord.application_id == application_id)
        .order_by(TraceRecord.created_at.desc())
        .limit(limit)
    )
    return [trace_to_dict(trace) for trace in result.all()]


async def get_trace(session: AsyncSession, trace_identifier: str) -> dict[str, Any]:
    trace = await session.get(TraceRecord, trace_identifier)
    if trace is None:
        by_code = await session.scalars(
            select(TraceRecord).where(TraceRecord.trace_code == trace_identifier)
        )
        trace = by_code.first()
    if trace is None:
        raise AppError("Trace was not found.", code="trace_not_found", status_code=404)
    return trace_to_dict(trace)


async def application_stats(session: AsyncSession, identifier: str) -> dict[str, Any]:
    application = await find_application(session, identifier)
    traces = list(
        (
            await session.scalars(
                select(TraceRecord)
                .where(TraceRecord.application_id == application.id)
                .order_by(TraceRecord.created_at.desc())
            )
        ).all()
    )
    latencies = [trace.latency_ms for trace in traces if trace.latency_ms is not None]
    tokens_complete = [
        trace
        for trace in traces
        if trace.input_tokens is not None and trace.output_tokens is not None
    ]
    summary: dict[str, Any] = {
        "application_id": application.id,
        "status": application.status,
        "trace_count": len(traces),
        "avg_trace_latency_ms": (round(sum(latencies) / len(latencies), 2) if latencies else None),
        "total_input_tokens": (
            sum(trace.input_tokens or 0 for trace in traces)
            if traces and len(tokens_complete) == len(traces)
            else None
        ),
        "total_output_tokens": (
            sum(trace.output_tokens or 0 for trace in traces)
            if traces and len(tokens_complete) == len(traces)
            else None
        ),
        "usage_coverage": round(len(tokens_complete) / len(traces), 4) if traces else 0.0,
        "last_trace_at": _iso(traces[0].created_at) if traces else None,
        "last_experiment_id": application.last_experiment_id,
    }
    return summary
