"""Workspace settings, API key and audit log services."""

from __future__ import annotations

import hashlib
import os
import secrets
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.config import Settings
from modelbench.core.audit import record_audit
from modelbench.core.exceptions import AppError
from modelbench.core.rbac import expand_permissions
from modelbench.database.models import ApiKey, AuditLog, WorkspaceSetting
from modelbench.workspace.schemas import ApiKeyCreateRequest, SettingsPatchRequest

SECTIONS: dict[str, dict[str, Any]] = {
    "general": {
        "workspace_name": "Production AI Core",
        "environment": "production",
        "timezone": "UTC",
        "retention_days": 90,
        "default_duration_window": 30,
        "default_judge_model": None,
        "default_dataset_format": "jsonl",
        "default_severity_threshold": 0.9,
    },
    "execution": {
        "default_concurrency": 4,
        "default_timeout_seconds": 30.0,
        "provider_max_retries": 2,
        "default_repetitions": 1,
        "allow_private_endpoints": False,
        "max_import_bytes": 2_000_000,
        "enforce_hard_gates": True,
        "require_trace_redaction": True,
    },
    "notifications": {
        "notify_on_gate_failure": True,
        "notify_on_security_finding": True,
        "notify_on_review_assigned": True,
        "digest_frequency": "daily",
        "alert_email": None,
        "slack_webhook_env_var": None,
    },
}

ROLES: list[dict[str, Any]] = [
    {
        "key": "admin",
        "name": "Admin",
        "description": "Full workspace access, including settings, API keys, users and audit logs.",
        "permissions": expand_permissions("admin"),
        "members": [],
    },
    {
        "key": "qa_engineer",
        "name": "QA Engineer",
        "description": "Read all testing surfaces; create and edit models, applications, datasets, suites, experiments, reviews and reports.",
        "permissions": expand_permissions("qa_engineer"),
        "members": [],
    },
    {
        "key": "security_reviewer",
        "name": "Security Reviewer",
        "description": "Read all testing surfaces; write datasets, reviews, security findings, release gates and reports.",
        "permissions": expand_permissions("security_reviewer"),
        "members": [],
    },
    {
        "key": "viewer",
        "name": "Viewer",
        "description": "Read-only access across testing surfaces; no Settings, API keys, users or audit access.",
        "permissions": expand_permissions("viewer"),
        "members": [],
    },
]

PROVIDER_CREDENTIAL_ENV_VARS: dict[str, str] = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "nvidia": "NVIDIA_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "ollama": "",
    "custom_openai": "CUSTOM_MODEL_API_KEY",
}

_VALIDATORS: dict[str, dict[str, Any]] = {
    "general": {
        "workspace_name": (str, 1, 120),
        "environment": (str, 1, 40),
        "timezone": (str, 1, 64),
        "retention_days": (int, 1, 3650),
        "default_duration_window": (int, 1, 365),
        "default_judge_model": ("nullable_str", 1, 200),
        "default_dataset_format": ("choice", ("json", "jsonl", "csv")),
        "default_severity_threshold": (float, 0.0, 1.0),
    },
    "execution": {
        "default_concurrency": (int, 1, 32),
        "default_timeout_seconds": (float, 1.0, 600.0),
        "provider_max_retries": (int, 0, 10),
        "default_repetitions": (int, 1, 10),
        "allow_private_endpoints": (bool, None, None),
        "max_import_bytes": (int, 1024, 50_000_000),
        "enforce_hard_gates": (bool, None, None),
        "require_trace_redaction": (bool, None, None),
    },
    "notifications": {
        "notify_on_gate_failure": (bool, None, None),
        "notify_on_security_finding": (bool, None, None),
        "notify_on_review_assigned": (bool, None, None),
        "digest_frequency": ("choice", ("off", "daily", "weekly")),
        "alert_email": ("nullable_str", 3, 200),
        "slack_webhook_env_var": ("nullable_str", 1, 120),
    },
}


def _validate_section(section: str, payload: dict[str, Any]) -> dict[str, Any]:
    rules = _VALIDATORS[section]
    cleaned: dict[str, Any] = {}
    errors: list[dict[str, Any]] = []
    for key, value in payload.items():
        if key not in rules:
            errors.append({"field": f"{section}.{key}", "message": "Unknown setting key."})
            continue
        rule = rules[key]
        kind = rule[0]
        if kind == "nullable_str":
            if value is None:
                cleaned[key] = None
                continue
            if not isinstance(value, str):
                errors.append({"field": f"{section}.{key}", "message": "Must be a string or null."})
                continue
            value = value.strip()
            if not value:
                cleaned[key] = None
                continue
            if len(value) < rule[1] or len(value) > rule[2]:
                errors.append(
                    {
                        "field": f"{section}.{key}",
                        "message": f"Length must be between {rule[1]} and {rule[2]}.",
                    }
                )
                continue
            cleaned[key] = value
            continue
        if kind == "bool":
            if not isinstance(value, bool):
                errors.append({"field": f"{section}.{key}", "message": "Must be a boolean."})
                continue
            cleaned[key] = value
            continue
        if kind == "int":
            if isinstance(value, bool) or not isinstance(value, int):
                errors.append({"field": f"{section}.{key}", "message": "Must be an integer."})
                continue
            if value < rule[1] or value > rule[2]:
                errors.append(
                    {
                        "field": f"{section}.{key}",
                        "message": f"Must be between {rule[1]} and {rule[2]}.",
                    }
                )
                continue
            cleaned[key] = value
            continue
        if kind == "float":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                errors.append({"field": f"{section}.{key}", "message": "Must be a number."})
                continue
            number = float(value)
            if number < rule[1] or number > rule[2]:
                errors.append(
                    {
                        "field": f"{section}.{key}",
                        "message": f"Must be between {rule[1]} and {rule[2]}.",
                    }
                )
                continue
            cleaned[key] = number
            continue
        if kind == "str":
            if not isinstance(value, str):
                errors.append({"field": f"{section}.{key}", "message": "Must be a string."})
                continue
            cleaned_value = value.strip()
            if len(cleaned_value) < rule[1] or len(cleaned_value) > rule[2]:
                errors.append(
                    {
                        "field": f"{section}.{key}",
                        "message": f"Length must be between {rule[1]} and {rule[2]}.",
                    }
                )
                continue
            cleaned[key] = cleaned_value
            continue
        if kind == "choice":
            if value not in rule[1]:
                errors.append(
                    {
                        "field": f"{section}.{key}",
                        "message": f"Must be one of: {', '.join(rule[1])}.",
                    }
                )
                continue
            cleaned[key] = value
    if errors:
        raise AppError(
            "Workspace settings validation failed.",
            code="settings_validation_error",
            status_code=422,
            details=errors,
        )
    return cleaned


async def _stored_sections(session: AsyncSession) -> dict[str, dict[str, Any]]:
    rows = list((await session.scalars(select(WorkspaceSetting))).all())
    stored: dict[str, dict[str, Any]] = {}
    for row in rows:
        stored[row.key] = dict(row.value or {})
    merged: dict[str, dict[str, Any]] = {}
    for section, defaults in SECTIONS.items():
        merged[section] = {**defaults, **stored.get(section, {})}
    return merged


def _provider_credentials(settings: Settings) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for provider_type, env_var in PROVIDER_CREDENTIAL_ENV_VARS.items():
        configured = bool(env_var and os.environ.get(env_var))
        items.append(
            {
                "provider_type": provider_type,
                "credential_env_var": env_var or None,
                "configured": configured if env_var else True,
                "requires_key": bool(env_var),
                "message": (
                    "No credential required (local runtime)."
                    if not env_var
                    else (
                        f"{env_var} is configured in the environment."
                        if configured
                        else f"{env_var} is not set in the environment."
                    )
                ),
            }
        )
    return items


async def get_workspace_settings(
    session: AsyncSession,
    settings: Settings,
) -> dict[str, Any]:
    sections = await _stored_sections(session)
    api_keys_count = await session.scalar(
        select(func.count()).select_from(ApiKey).where(ApiKey.revoked_at.is_(None))
    )
    audit_count = await session.scalar(select(func.count()).select_from(AuditLog))
    return {
        **sections,
        "roles": ROLES,
        "provider_credentials": _provider_credentials(settings),
        "limits": {
            "max_import_bytes": settings.max_import_bytes,
            "default_timeout_seconds": settings.default_timeout_seconds,
            "provider_max_retries": settings.provider_max_retries,
            "allowed_endpoint_hosts": list(settings.allowed_endpoint_hosts),
            "allow_private_endpoints": settings.allow_private_endpoints,
        },
        "counts": {
            "active_api_keys": int(api_keys_count or 0),
            "audit_events": int(audit_count or 0),
        },
        "version": settings.app_version,
        "environment": settings.environment.value,
    }


async def update_workspace_settings(
    session: AsyncSession,
    payload: SettingsPatchRequest,
    settings: Settings,
) -> dict[str, Any]:
    changes = payload.model_dump(exclude_unset=True)
    validated: dict[str, dict[str, Any]] = {}
    for section in ("general", "execution", "notifications"):
        if changes.get(section) is not None:
            validated[section] = _validate_section(section, changes[section])
    for section, values in validated.items():
        row = await session.get(WorkspaceSetting, section)
        if row is None:
            row = WorkspaceSetting(key=section, value={})
            session.add(row)
        row.value = {**(row.value or {}), **values}
    if validated:
        record_audit(
            session,
            action="settings.updated",
            detail="Updated workspace settings: " + ", ".join(sorted(validated)),
            target_type="workspace_settings",
            target_id=", ".join(sorted(validated)),
            metadata={"sections": sorted(validated)},
        )
    await session.flush()
    return await get_workspace_settings(session, settings)


def _mask_key(secret: str) -> str:
    return f"{secret[:8]}…{secret[-4:]}" if len(secret) > 12 else secret


def api_key_to_dict(key: ApiKey) -> dict[str, Any]:
    return {
        "id": key.id,
        "name": key.name,
        "prefix": key.prefix,
        "scope": key.scope,
        "legacy": bool(key.is_legacy),
        "status": "revoked" if key.revoked_at is not None else "active",
        "last_used_at": key.last_used_at.isoformat() if key.last_used_at else None,
        "revoked_at": key.revoked_at.isoformat() if key.revoked_at else None,
        "created_at": key.created_at.isoformat() if key.created_at else None,
    }


async def list_api_keys(session: AsyncSession) -> list[dict[str, Any]]:
    rows = list((await session.scalars(select(ApiKey).order_by(ApiKey.created_at.desc()))).all())
    return [api_key_to_dict(row) for row in rows]


async def create_api_key(
    session: AsyncSession,
    payload: ApiKeyCreateRequest,
) -> dict[str, Any]:
    raw = f"mbk_{secrets.token_urlsafe(24)}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    prefix = raw[:10]
    key = ApiKey(
        name=payload.name.strip(),
        prefix=prefix,
        key_hash=digest,
        scope=payload.scope,
        created_at=datetime.now(UTC),
    )
    session.add(key)
    await session.flush()
    record_audit(
        session,
        action="api_key.created",
        detail=f"Created API key {key.name} ({_mask_key(raw)}) with scope {key.scope}.",
        target_type="api_key",
        target_id=key.id,
    )
    return {
        **api_key_to_dict(key),
        "secret": raw,
        "warning": "Store this API key now. It is only shown once and cannot be recovered.",
    }


async def revoke_api_key(session: AsyncSession, identifier: str) -> dict[str, Any]:
    key = await session.get(ApiKey, identifier)
    if key is None:
        raise AppError("API key was not found.", code="api_key_not_found", status_code=404)
    if key.revoked_at is None:
        key.revoked_at = datetime.now(UTC)
        record_audit(
            session,
            action="api_key.revoked",
            detail=f"Revoked API key {key.name} ({key.prefix}).",
            target_type="api_key",
            target_id=key.id,
        )
    await session.flush()
    return api_key_to_dict(key)


async def list_audit_logs(
    session: AsyncSession,
    *,
    action: str | None = None,
    search: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    rows = list(
        (
            await session.scalars(
                select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
            )
        ).all()
    )
    query = search.strip().lower() if search else None
    items: list[dict[str, Any]] = []
    for entry in rows:
        if (
            action
            and action.lower() not in {"all", "all actions"}
            and not entry.action.lower().startswith(action.lower())
        ):
            continue
        if query:
            haystack = " ".join(
                [entry.actor, entry.action, entry.detail, entry.target_type or ""]
            ).lower()
            if query not in haystack:
                continue
        items.append(
            {
                "id": entry.id,
                "actor": entry.actor,
                "action": entry.action,
                "detail": entry.detail,
                "target_type": entry.target_type,
                "target_id": entry.target_id,
                "metadata": dict(entry.event_metadata or {}),
                "created_at": entry.created_at.isoformat() if entry.created_at else None,
            }
        )
    return items


async def get_workspace_summary_name(session: AsyncSession, fallback: str) -> str:
    """Return the stored workspace name for lightweight authenticated summary."""

    from modelbench.database.models import WorkspaceSetting

    row = await session.get(WorkspaceSetting, "general")
    if row is not None and isinstance(row.value, dict):
        name = str(row.value.get("workspace_name") or "").strip()
        if name:
            return name
    return fallback
