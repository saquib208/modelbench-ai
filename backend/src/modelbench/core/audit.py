"""Append-only workspace audit logging helper."""

from __future__ import annotations

from contextvars import ContextVar
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.database.models import AuditLog

_actor_var: ContextVar[str | None] = ContextVar("modelbench_audit_actor", default=None)


def set_current_actor(actor: str | None) -> None:
    """Set the acting principal for audit entries in the current request context."""

    _actor_var.set(actor)


def current_actor(default: str = "Workspace operator") -> str:
    """Return the current request actor or a fallback label."""

    return _actor_var.get() or default


def record_audit(
    session: AsyncSession,
    *,
    action: str,
    detail: str,
    actor: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Queue an audit log row; the caller's session commits it."""

    entry = AuditLog(
        actor=actor or current_actor(),
        action=action,
        detail=detail,
        target_type=target_type,
        target_id=target_id,
        event_metadata=metadata or {},
    )
    session.add(entry)
    return entry
