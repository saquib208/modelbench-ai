"""Public access-request submission and admin review endpoints."""

from __future__ import annotations

from typing import Any

import structlog
from fastapi import APIRouter, Depends, Request

from modelbench.access_requests import notifications, service
from modelbench.access_requests.schemas import (
    AccessRequestApproveRequest,
    AccessRequestSubmitRequest,
    AccessRequestUpdateRequest,
)
from modelbench.api.dependencies import DatabaseDependency, SettingsDependency
from modelbench.core.auth import get_principal, require_permission

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/access-requests", tags=["access-requests"])


def _actor_user_id(request: Request) -> str | None:
    principal = get_principal(request)
    return principal.id if principal.kind == "user" else None


@router.post("/submit", status_code=201, summary="Submit a public access request")
async def submit_access_request(
    payload: AccessRequestSubmitRequest,
    request: Request,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        access_request = await service.submit_access_request(session, payload)
    slack_notified = await notifications.notify_slack_access_request(
        settings, request, access_request
    )
    logger.info(
        "access_request_submitted",
        access_request_id=access_request.id,
        slack_notified=slack_notified,
    )
    return {
        "ok": True,
        "id": access_request.id,
        "message": "Access request received. We'll review it and follow up by email.",
    }


@router.get(
    "",
    summary="List access requests",
    dependencies=[Depends(require_permission("access_requests:read"))],
)
async def list_access_requests(
    database: DatabaseDependency,
    status: str | None = None,
) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await service.list_access_requests(session, status=status)


@router.get(
    "/{request_id}",
    summary="Get an access request",
    dependencies=[Depends(require_permission("access_requests:read"))],
)
async def get_access_request(
    request_id: str,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.get_access_request(session, request_id)


@router.patch(
    "/{request_id}",
    summary="Reject or annotate an access request",
    dependencies=[Depends(require_permission("access_requests:write"))],
)
async def update_access_request(
    request_id: str,
    payload: AccessRequestUpdateRequest,
    request: Request,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        access_request = await service.update_access_request(
            session,
            request_id,
            status=payload.status,
            admin_notes=payload.admin_notes,
            actor_id=_actor_user_id(request),
        )
        return service.access_request_to_dict(access_request)


@router.post(
    "/{request_id}/approve",
    status_code=201,
    summary="Approve a request and provision a local user",
    dependencies=[Depends(require_permission("access_requests:write"))],
)
async def approve_access_request(
    request_id: str,
    payload: AccessRequestApproveRequest,
    request: Request,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        result = await service.approve_access_request(
            session,
            request_id,
            settings=settings,
            actor_id=_actor_user_id(request),
            role=payload.role,
            admin_notes=payload.admin_notes,
        )
    base_url = notifications.frontend_base_url(settings, request)
    setup_url = notifications.setup_password_url(base_url, result.setup_token)
    email_sent = await notifications.send_access_ready_email(
        settings,
        request,
        result.request,
        user=result.user,
        setup_url=setup_url,
    )
    message = (
        f"Account created. Sign-in details and the password-setting link were emailed to {result.user.email}."
        if email_sent
        else (
            "Account created. Email could not be sent — copy the password-setting link "
            f"below and share it with {result.user.email} securely."
        )
    )
    return {
        "ok": True,
        "request": service.access_request_to_dict(result.request),
        "account": {
            "id": result.user.id,
            "email": result.user.email,
            "name": result.user.name,
            "role": result.user.role,
            "password_reset_url": setup_url,
        },
        "email_sent": email_sent,
        "message": message,
    }


@router.post(
    "/{request_id}/password-reset-link",
    summary="Create a fresh password-setting link for an approved request",
    dependencies=[Depends(require_permission("access_requests:write"))],
)
async def create_password_reset_link(
    request_id: str,
    request: Request,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        result = await service.create_password_reset_link(
            session,
            request_id,
            settings=settings,
            actor_id=_actor_user_id(request),
        )
    base_url = notifications.frontend_base_url(settings, request)
    setup_url = notifications.setup_password_url(base_url, result.setup_token)
    email_sent = await notifications.send_password_reset_email(
        settings,
        request,
        result.request,
        user=result.user,
        setup_url=setup_url,
    )
    message = (
        f"A new password-setting link was emailed to {result.user.email}."
        if email_sent
        else (
            "Email could not be sent — copy the password-setting link below and share it securely."
        )
    )
    return {
        "ok": True,
        "email": result.user.email,
        "password_reset_url": setup_url,
        "email_sent": email_sent,
        "message": message,
    }
