"""Slack and Resend notifications for access requests and approvals."""

from __future__ import annotations

import asyncio
import json
import urllib.request
from urllib.parse import quote, urlsplit

import structlog
from fastapi import Request

from modelbench.config import Settings
from modelbench.core.rbac import ROLE_LABELS
from modelbench.database.models import AccessRequest, User

logger = structlog.get_logger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"
RESEND_USER_AGENT = "ModelBenchAI/1.0 (ResendEmailClient)"
DEFAULT_FRONTEND_URL = "http://localhost:3000"


def frontend_base_url(settings: Settings, request: Request | None) -> str:
    """Resolve the public frontend URL for links in notifications."""

    configured = (settings.public_app_url or "").strip().rstrip("/")
    if configured:
        return configured
    if request is not None:
        origin = request.headers.get("origin") or request.headers.get("referer") or ""
        if origin:
            parts = urlsplit(origin)
            if parts.scheme in {"http", "https"} and parts.netloc:
                return f"{parts.scheme}://{parts.netloc}"
        base = str(request.base_url).strip().rstrip("/")
        if base:
            return base
    return DEFAULT_FRONTEND_URL


def setup_password_url(base_url: str, token: str) -> str:
    """Build the public one-time password-setting link."""

    return f"{base_url.rstrip('/')}/setup-password?token={quote(token, safe='')}"


def _post_json_sync(request: urllib.request.Request, timeout: int) -> None:
    with urllib.request.urlopen(request, timeout=timeout):  # noqa: S310
        return


async def _post_json(request: urllib.request.Request, timeout_seconds: int) -> None:
    await asyncio.to_thread(_post_json_sync, request, timeout_seconds)


async def notify_slack_access_request(
    settings: Settings,
    request: Request | None,
    access_request: AccessRequest,
) -> bool:
    """Post a new access request to the configured Slack channel webhook."""

    webhook = (settings.slack_access_request_webhook_url or "").strip()
    if not webhook:
        return False
    webhook_parts = urlsplit(webhook)
    if webhook_parts.scheme not in {"http", "https"} or not webhook_parts.netloc:
        logger.warning(
            "slack_access_request_webhook_invalid",
            access_request_id=access_request.id,
        )
        return False
    review_url = f"{frontend_base_url(settings, request)}/access-requests"
    text = (
        "*New ModelBench AI access request*\n"
        f"Name: {access_request.name}\n"
        f"Email: {access_request.email}\n"
        f"Company: {access_request.company}\n"
        f"Role requested: {access_request.role_requested}\n"
        f"Phone: {access_request.phone}\n"
        f"Message: {access_request.message}\n"
        f"Review & approve: {review_url}\n"
        f"Request ID: {access_request.id}"
    )
    payload = json.dumps({"text": text}).encode("utf-8")
    slack_request = urllib.request.Request(  # noqa: S310
        webhook,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        await _post_json(slack_request, timeout_seconds=5)
        return True
    except Exception:
        logger.exception(
            "slack_access_request_delivery_failed",
            access_request_id=access_request.id,
        )
        return False


async def send_resend_email(
    settings: Settings,
    *,
    to_email: str,
    subject: str,
    text: str,
) -> bool:
    """Deliver an email through Resend's HTTPS API when configured."""

    api_key = (settings.resend_api_key or "").strip()
    if not api_key or not to_email:
        return False
    payload = json.dumps(
        {
            "from": settings.access_request_from_email,
            "to": [to_email],
            "subject": subject,
            "text": text,
        }
    ).encode("utf-8")
    resend_request = urllib.request.Request(
        RESEND_API_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": RESEND_USER_AGENT,
        },
        method="POST",
    )
    try:
        await _post_json(resend_request, timeout_seconds=settings.email_timeout_seconds)
        return True
    except Exception:
        logger.exception(
            "resend_email_delivery_failed",
            recipient_domain=to_email.rsplit("@", 1)[-1] if "@" in to_email else None,
        )
        return False


async def send_access_ready_email(
    settings: Settings,
    request: Request | None,
    access_request: AccessRequest,
    *,
    user: User,
    setup_url: str,
) -> bool:
    """Email an approved requester their sign-in details and password-setting link."""

    app_url = frontend_base_url(settings, request)
    role_label = ROLE_LABELS.get(user.role, user.role)
    subject = "Your ModelBench AI account is ready"
    body = (
        f"Hi {access_request.name},\n\n"
        "Your ModelBench AI account has been approved.\n\n"
        f"Sign in: {app_url}/login\n"
        f"Email: {user.email}\n"
        f"Role: {role_label}\n"
        f"Set your password: {setup_url}\n\n"
        "The password-setting link expires in 24 hours and can be used once. "
        "If it expires, ask a workspace admin for a new link.\n"
    )
    return await send_resend_email(
        settings,
        to_email=user.email,
        subject=subject,
        text=body,
    )


async def send_password_reset_email(
    settings: Settings,
    request: Request | None,
    access_request: AccessRequest,
    *,
    user: User,
    setup_url: str,
) -> bool:
    """Email a fresh password-setting link for an approved account."""

    app_url = frontend_base_url(settings, request)
    subject = "Reset your ModelBench AI password"
    body = (
        f"Hi {access_request.name},\n\n"
        "A new password-setting link was requested for your ModelBench AI account.\n\n"
        f"Email: {user.email}\n"
        f"Set a new password: {setup_url}\n\n"
        "This link expires in 24 hours and can be used once. "
        f"After setting your password, sign in at {app_url}/login.\n"
    )
    return await send_resend_email(
        settings,
        to_email=user.email,
        subject=subject,
        text=body,
    )
