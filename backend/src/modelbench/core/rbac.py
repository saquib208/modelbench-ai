"""Role-based access control permission catalog.

Roles are fixed in code for v1. Every API route and UI action is gated by
one of the permission strings defined here.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum


class Role(StrEnum):
    """Built-in workspace roles."""

    ADMIN = "admin"
    QA_ENGINEER = "qa_engineer"
    SECURITY_REVIEWER = "security_reviewer"
    VIEWER = "viewer"


ROLE_LABELS: dict[str, str] = {
    Role.ADMIN.value: "Admin",
    Role.QA_ENGINEER.value: "QA Engineer",
    Role.SECURITY_REVIEWER.value: "Security Reviewer",
    Role.VIEWER.value: "Viewer",
}

_READ_PERMISSIONS = frozenset(
    {
        "workspace:read",
        "models:read",
        "applications:read",
        "datasets:read",
        "suites:read",
        "evaluators:read",
        "experiments:read",
        "reviews:read",
        "security:read",
        "gates:read",
        "reports:read",
    }
)

_ADMIN_ONLY_PERMISSIONS = frozenset(
    {
        "workspace:write",
        "evaluators:write",
        "settings:read",
        "settings:write",
        "api_keys:read",
        "api_keys:write",
        "users:read",
        "users:write",
        "audit:read",
        "access_requests:read",
        "access_requests:write",
    }
)

_QA_PERMISSIONS = _READ_PERMISSIONS | frozenset(
    {
        "models:write",
        "applications:write",
        "datasets:write",
        "suites:write",
        "experiments:write",
        "reviews:write",
        "reports:write",
    }
)

_SECURITY_PERMISSIONS = _READ_PERMISSIONS | frozenset(
    {
        "datasets:write",
        "reviews:write",
        "security:write",
        "gates:write",
        "reports:write",
    }
)

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    Role.ADMIN.value: frozenset({"*"}),
    Role.QA_ENGINEER.value: _QA_PERMISSIONS,
    Role.SECURITY_REVIEWER.value: _SECURITY_PERMISSIONS,
    Role.VIEWER.value: _READ_PERMISSIONS,
}

ALL_PERMISSIONS: frozenset[str] = frozenset(
    (set().union(*ROLE_PERMISSIONS.values()) - {"*"}) | set(_ADMIN_ONLY_PERMISSIONS)
)

LEGACY_KEY_SCOPES: dict[str, str] = {
    "Workspace": Role.ADMIN.value,
    "CI/CD": Role.QA_ENGINEER.value,
    "Read Only": Role.VIEWER.value,
}


def role_permissions(role: str) -> frozenset[str]:
    """Return the permission set for a role key, or an empty set if unknown."""

    return ROLE_PERMISSIONS.get(role, frozenset())


def expand_permissions(role: str) -> list[str]:
    """Return the JSON-serializable permission list for a role."""

    permissions = role_permissions(role)
    if "*" in permissions:
        return ["*"]
    return sorted(permissions)


def normalize_key_scope(scope: str) -> str:
    """Map a stored API key scope to a role key, safely defaulting to viewer."""

    if scope in ROLE_PERMISSIONS:
        return scope
    return LEGACY_KEY_SCOPES.get(scope, Role.VIEWER.value)


def has_permission(permissions: Iterable[str], permission: str) -> bool:
    """Return whether a permission set grants the requested permission."""

    granted = set(permissions)
    return "*" in granted or permission in granted
