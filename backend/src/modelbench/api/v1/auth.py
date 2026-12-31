"""Authentication, session and user-management API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, Response

from modelbench.access_requests import service as access_request_service
from modelbench.access_requests.schemas import PasswordSetupRequest
from modelbench.api.dependencies import DatabaseDependency, SettingsDependency
from modelbench.auth import service
from modelbench.auth.schemas import (
    LoginRequest,
    PasswordChangeRequest,
    ResetPasswordRequest,
    SetupRequest,
    UserCreateRequest,
    UserUpdateRequest,
)
from modelbench.auth.service import AuthResult
from modelbench.config import Settings
from modelbench.core.auth import (
    SESSION_COOKIE,
    Principal,
    _principal_from_user,
    get_principal,
    principal_payload,
    require_permission,
)
from modelbench.core.client_ip import resolve_client_ip
from modelbench.core.exceptions import AppError
from modelbench.database.models import User

auth_router = APIRouter(prefix="/auth", tags=["auth"])
users_router = APIRouter(prefix="/users", tags=["users"])


def _client_ip(request: Request, settings: Settings) -> str | None:
    peer_host = request.client.host if request.client is not None else None
    return resolve_client_ip(request.headers, peer_host, settings.proxy_shared_secret)


def _set_session_cookie(response: Response, result: AuthResult, settings: Settings) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=result.session_token,
        httponly=True,
        samesite="lax",
        secure=bool(settings.cookie_secure),
        path="/",
        max_age=settings.session_absolute_days * 86400,
    )


def _principal_from_auth_result(result: AuthResult, settings: Settings) -> Principal:
    return _principal_from_user(
        user_id=result.user.id,
        email=result.user.email,
        name=result.user.name,
        role=result.user.role,
        auth_method="session",
        session_id=result.session_id,
        is_demo=service.is_demo_account_email(result.user.email, settings),
    )


@auth_router.get("/status", summary="Get authentication status")
async def auth_status(
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    if settings.auth_mode == "off":
        return {"setup_required": False, "auth_mode": "off", "demo_available": False}
    async with database.session() as session:
        count = await service.get_user_count(session)
        demo_available = await service.demo_viewer_available(session, settings)
    return {
        "setup_required": count == 0,
        "auth_mode": "local",
        "demo_available": demo_available,
    }


@auth_router.post("/setup", status_code=201, summary="Create the first admin account")
async def auth_setup(
    payload: SetupRequest,
    request: Request,
    response: Response,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        result = await service.setup_admin(
            session,
            email=payload.email,
            name=payload.name,
            password=payload.password,
            settings=settings,
            user_agent=request.headers.get("user-agent"),
            ip_address=_client_ip(request, settings),
        )
    _set_session_cookie(response, result, settings)
    return principal_payload(_principal_from_auth_result(result, settings))


@auth_router.post("/login", summary="Sign in with email and password")
async def auth_login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        result = await service.authenticate_user(
            session,
            email=payload.email,
            password=payload.password,
            settings=settings,
            user_agent=request.headers.get("user-agent"),
            ip_address=_client_ip(request, settings),
        )
    _set_session_cookie(response, result, settings)
    return principal_payload(_principal_from_auth_result(result, settings))


@auth_router.post("/demo", summary="Open the read-only demo view")
async def auth_demo(
    request: Request,
    response: Response,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        result = await service.demo_login(
            session,
            settings,
            user_agent=request.headers.get("user-agent"),
            ip_address=_client_ip(request, settings),
        )
    _set_session_cookie(response, result, settings)
    return principal_payload(_principal_from_auth_result(result, settings))


@auth_router.post("/logout", summary="Sign out of the current session")
async def auth_logout(
    request: Request,
    response: Response,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, bool]:
    principal = get_principal(request)
    if principal.session_id:
        async with database.session() as session:
            await service.revoke_session(session, principal.session_id)
    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/",
        secure=bool(settings.cookie_secure),
        httponly=True,
        samesite="lax",
    )
    return {"ok": True}


@auth_router.get("/me", summary="Get the current principal")
async def auth_me(request: Request) -> dict[str, Any]:
    return principal_payload(get_principal(request))


@auth_router.post("/password", summary="Change the current user's password")
async def auth_change_password(
    payload: PasswordChangeRequest,
    request: Request,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, bool]:
    principal = get_principal(request)
    if principal.kind != "user" or principal.auth_method == "off":
        raise AppError(
            "Password changes require a signed-in user session.",
            code="password_unavailable",
            status_code=400,
        )
    if principal.is_demo:
        raise AppError(
            "Demo view is read-only. Request an account to manage your own password.",
            code="demo_read_only",
            status_code=403,
        )
    async with database.session() as session:
        user = await session.get(User, principal.id)
        if user is None:
            raise AppError("User was not found.", code="user_not_found", status_code=404)
        await service.change_password(
            session,
            user,
            current_password=payload.current_password,
            new_password=payload.new_password,
            settings=settings,
            current_session_id=principal.session_id,
        )
    return {"ok": True}


@auth_router.post("/password-setup", summary="Set a password from a one-time link")
async def auth_password_setup(
    payload: PasswordSetupRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        user = await access_request_service.setup_password(
            session,
            token=payload.token,
            new_password=payload.new_password,
        )
    return {
        "ok": True,
        "email": user.email,
        "message": "Password updated. You can now sign in with your new password.",
    }


@users_router.get(
    "",
    summary="List local users",
    dependencies=[Depends(require_permission("users:read"))],
)
async def list_users(database: DatabaseDependency) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await service.list_users(session)


@users_router.post(
    "",
    status_code=201,
    summary="Create a local user",
    dependencies=[Depends(require_permission("users:write"))],
)
async def create_user(
    payload: UserCreateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        user = await service.create_user(
            session,
            email=payload.email,
            name=payload.name,
            role=payload.role,
            password=payload.password,
        )
        return service.user_to_dict(user)


@users_router.patch(
    "/{user_id}",
    summary="Update a local user",
    dependencies=[Depends(require_permission("users:write"))],
)
async def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    request: Request,
    database: DatabaseDependency,
) -> dict[str, Any]:
    principal = get_principal(request)
    acting_user_id = principal.id if principal.kind == "user" else None
    async with database.session() as session:
        user = await service.update_user(
            session,
            user_id,
            name=payload.name,
            role=payload.role,
            is_active=payload.is_active,
            acting_user_id=acting_user_id,
        )
        return service.user_to_dict(user)


@users_router.post(
    "/{user_id}/reset-password",
    summary="Reset a local user's password",
    dependencies=[Depends(require_permission("users:write"))],
)
async def reset_user_password(
    user_id: str,
    payload: ResetPasswordRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        user = await service.admin_reset_password(
            session, user_id, new_password=payload.new_password
        )
        return service.user_to_dict(user)


@users_router.post(
    "/{user_id}/revoke-sessions",
    summary="Revoke all sessions for a user",
    dependencies=[Depends(require_permission("users:write"))],
)
async def revoke_user_sessions(user_id: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        count = await service.admin_revoke_sessions(session, user_id)
    return {"ok": True, "revoked_sessions": count}
