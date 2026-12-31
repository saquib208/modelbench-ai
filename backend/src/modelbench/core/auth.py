"""Request authentication and permission enforcement.

A single :class:`Principal` is resolved for each request from a session cookie,
a stored workspace API key, the shared service token, or the development-only
``auth_mode=off`` synthetic admin. Route handlers declare required permissions
with :func:`require_permission`.
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import Request, Response
from sqlalchemy import select

from modelbench.auth.service import is_demo_account_email, resolve_session
from modelbench.config import Settings
from modelbench.core.audit import set_current_actor
from modelbench.core.exceptions import AppError
from modelbench.core.rbac import has_permission, normalize_key_scope, role_permissions
from modelbench.database.models import ApiKey

SESSION_COOKIE = "mb_session"
PUBLIC_PATH_SUFFIXES = {
    "/health",
    "/ready",
    "/auth/status",
    "/auth/login",
    "/auth/setup",
    "/auth/demo",
    "/auth/password-setup",
    "/access-requests/submit",
}

AuthMethod = Literal["session", "bearer", "api_key", "off"]
PrincipalKind = Literal["user", "api_key", "service"]


@dataclass(frozen=True, slots=True)
class Principal:
    """Authenticated caller for the current request."""

    kind: PrincipalKind
    id: str
    label: str
    name: str
    role: str
    permissions: frozenset[str]
    auth_method: AuthMethod
    session_id: str | None = None
    is_demo: bool = False


def _public_path(path: str, api_prefix: str) -> bool:
    normalized = path.rstrip("/") or "/"
    prefix = api_prefix.rstrip("/")
    prefixed = {f"{prefix}{suffix}" for suffix in PUBLIC_PATH_SUFFIXES}
    return normalized in prefixed or normalized in PUBLIC_PATH_SUFFIXES


def _provided_token(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        token = auth[7:].strip()
        if token:
            return token
    api_key = request.headers.get("x-api-key", "").strip()
    return api_key or None


def _principal_from_user(
    *,
    user_id: str,
    email: str,
    name: str,
    role: str,
    auth_method: AuthMethod,
    session_id: str | None = None,
    is_demo: bool = False,
) -> Principal:
    return Principal(
        kind="user",
        id=user_id,
        label=email,
        name=name,
        role=role,
        permissions=role_permissions(role),
        auth_method=auth_method,
        session_id=session_id,
        is_demo=is_demo,
    )


def _synthetic_admin() -> Principal:
    return Principal(
        kind="user",
        id="local-dev",
        label="dev@local",
        name="Local Developer",
        role="admin",
        permissions=role_permissions("admin"),
        auth_method="off",
    )


def _service_principal() -> Principal:
    return Principal(
        kind="service",
        id="service",
        label="service-token",
        name="Service token",
        role="admin",
        permissions=role_permissions("admin"),
        auth_method="bearer",
    )


def _set_principal(request: Request, principal: Principal) -> None:
    request.state.principal = principal
    set_current_actor(principal.label)


def get_principal(request: Request) -> Principal:
    """Return the authenticated principal for the current request."""

    principal: Principal | None = getattr(request.state, "principal", None)
    if principal is None:
        raise AppError(
            "Authentication required. Provide a Bearer token or sign in.",
            code="authentication_required",
            status_code=401,
        )
    return principal


def principal_payload(principal: Principal) -> dict[str, Any]:
    """Return the API payload describing a principal."""

    permissions = ["*"] if "*" in principal.permissions else sorted(principal.permissions)
    return {
        "kind": principal.kind,
        "user": {
            "id": principal.id,
            "email": principal.label if principal.kind == "user" else None,
            "name": principal.name,
        },
        "role": principal.role,
        "permissions": permissions,
        "auth_method": principal.auth_method,
        "demo": principal.is_demo,
    }


def _check_csrf_origin(request: Request, settings: Settings) -> None:
    origin = request.headers.get("origin")
    request_origin = f"{request.url.scheme}://{request.url.netloc}"
    allowed = {request_origin, *settings.cors_origins}
    if not origin or origin not in allowed:
        raise AppError(
            "Request origin is not allowed.",
            code="csrf_origin_mismatch",
            status_code=403,
        )


async def _matches_workspace_api_key(request: Request, token: str) -> Principal | None:
    if not token.startswith(("mb_", "mbk_")):
        return None
    database = getattr(request.app.state, "database", None)
    if database is None:
        return None
    key_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    async with database.session() as session:
        row = await session.scalar(
            select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.revoked_at.is_(None))
        )
        if row is None:
            return None
        row.last_used_at = datetime.now(UTC)
        role = normalize_key_scope(row.scope)
        return Principal(
            kind="api_key",
            id=row.id,
            label=row.name,
            name=row.name,
            role=role,
            permissions=role_permissions(role),
            auth_method="api_key",
        )


async def require_api_auth(request: Request, response: Response) -> None:
    """Resolve the caller principal or raise an authentication error."""

    settings: Settings = request.app.state.settings
    if request.method.upper() == "OPTIONS":
        return
    if _public_path(request.url.path, settings.api_prefix):
        return

    if settings.auth_mode == "off":
        _set_principal(request, _synthetic_admin())
        return

    database = getattr(request.app.state, "database", None)
    invalid_cookie = False
    cookie_token = request.cookies.get(SESSION_COOKIE)
    if cookie_token and database is not None:
        async with database.session() as session:
            resolved = await resolve_session(session, cookie_token, settings)
        if resolved is not None:
            user, session_row = resolved
            if request.method.upper() not in {"GET", "HEAD", "OPTIONS"}:
                _check_csrf_origin(request, settings)
            _set_principal(
                request,
                _principal_from_user(
                    user_id=user.id,
                    email=user.email,
                    name=user.name,
                    role=user.role,
                    auth_method="session",
                    session_id=session_row.id,
                    is_demo=is_demo_account_email(user.email, settings),
                ),
            )
            return
        invalid_cookie = True
        request.state.clear_session_cookie = True
        response.delete_cookie(
            key=SESSION_COOKIE,
            path="/",
            secure=bool(settings.cookie_secure),
            httponly=True,
            samesite="lax",
        )

    token = _provided_token(request)
    if token:
        configured_token = settings.api_auth_token
        if configured_token and hmac.compare_digest(token, configured_token):
            _set_principal(request, _service_principal())
            return
        key_principal = await _matches_workspace_api_key(request, token)
        if key_principal is not None:
            _set_principal(request, key_principal)
            return
        raise AppError(
            "Invalid authentication credentials.",
            code="invalid_credentials",
            status_code=401,
        )

    if invalid_cookie:
        raise AppError(
            "Your session has expired. Please sign in again.",
            code="session_expired",
            status_code=401,
        )
    raise AppError(
        "Authentication required. Provide a Bearer token or sign in.",
        code="authentication_required",
        status_code=401,
    )


def require_permission(permission: str) -> Callable[..., Awaitable[None]]:
    """Build a FastAPI dependency that requires a permission."""

    async def dependency(request: Request) -> None:
        principal = get_principal(request)
        if not has_permission(principal.permissions, permission):
            raise AppError(
                f"Permission '{permission}' is required.",
                code="permission_denied",
                status_code=403,
            )

    dependency.required_permission = permission  # type: ignore[attr-defined]
    return dependency


def require_any_permission(*permissions: str) -> Callable[..., Awaitable[None]]:
    """Build a dependency that passes when any listed permission is granted."""

    async def dependency(request: Request) -> None:
        principal = get_principal(request)
        if not any(has_permission(principal.permissions, item) for item in permissions):
            raise AppError(
                f"Permission '{permissions[0]}' is required.",
                code="permission_denied",
                status_code=403,
            )

    dependency.required_permission = permissions[0]  # type: ignore[attr-defined]
    return dependency
