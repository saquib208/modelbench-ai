"""Access-request review, account provisioning and password-setting services."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from modelbench.access_requests.schemas import AccessRequestSubmitRequest
from modelbench.auth.service import revoke_user_sessions
from modelbench.config import Settings
from modelbench.core.audit import record_audit
from modelbench.core.exceptions import AppError
from modelbench.core.passwords import (
    PasswordPolicyError,
    hash_password,
    validate_password_policy,
)
from modelbench.core.rbac import ROLE_PERMISSIONS
from modelbench.database.models import AccessRequest, PasswordResetToken, User

STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"
REQUEST_STATUSES = frozenset({STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED})
_PATCHABLE_STATUSES = frozenset({STATUS_PENDING, STATUS_REJECTED})


@dataclass(frozen=True, slots=True)
class ProvisionedAccountResult:
    """A freshly approved request and its one-time setup credential."""

    request: AccessRequest
    user: User
    setup_token: str


def _now() -> datetime:
    return datetime.now(UTC)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _policy_error(exc: PasswordPolicyError) -> AppError:
    return AppError(str(exc), code="password_policy", status_code=422)


def access_request_to_dict(access_request: AccessRequest) -> dict[str, Any]:
    """Serialize an access request for the admin review console."""

    reviewed_by = access_request.reviewed_by
    provisioned_user = access_request.provisioned_user
    return {
        "id": access_request.id,
        "name": access_request.name,
        "email": access_request.email,
        "company": access_request.company,
        "role_requested": access_request.role_requested,
        "phone": access_request.phone,
        "message": access_request.message,
        "status": access_request.status,
        "admin_notes": access_request.admin_notes,
        "reviewed_by": access_request.reviewed_by_id,
        "reviewed_by_name": reviewed_by.name if reviewed_by is not None else None,
        "reviewed_at": (
            access_request.reviewed_at.isoformat() if access_request.reviewed_at else None
        ),
        "provisioned_user": access_request.provisioned_user_id,
        "provisioned_user_email": provisioned_user.email if provisioned_user is not None else None,
        "provisioned_at": (
            access_request.provisioned_at.isoformat() if access_request.provisioned_at else None
        ),
        "is_provisioned": access_request.is_provisioned,
        "created_at": (
            access_request.created_at.isoformat() if access_request.created_at else None
        ),
        "updated_at": (
            access_request.updated_at.isoformat() if access_request.updated_at else None
        ),
    }


async def _get_request(session: AsyncSession, request_id: str) -> AccessRequest:
    row = await session.scalar(
        select(AccessRequest)
        .where(AccessRequest.id == request_id)
        .options(
            selectinload(AccessRequest.reviewed_by),
            selectinload(AccessRequest.provisioned_user),
        )
    )
    if row is None:
        raise AppError(
            "Access request was not found.", code="access_request_not_found", status_code=404
        )
    return row


async def submit_access_request(
    session: AsyncSession,
    payload: AccessRequestSubmitRequest,
) -> AccessRequest:
    """Store a public request; no user or session is created."""

    if payload.website.strip():
        raise AppError("Invalid submission.", code="invalid_submission", status_code=400)

    row = AccessRequest(
        name=payload.name,
        email=payload.email,
        company=payload.company,
        role_requested=payload.role_requested,
        phone=payload.phone,
        message=payload.message,
        status=STATUS_PENDING,
        admin_notes="",
    )
    session.add(row)
    await session.flush()
    record_audit(
        session,
        action="access_request.submitted",
        detail=f"Access request submitted by {row.email}.",
        actor=row.email,
        target_type="access_request",
        target_id=row.id,
        metadata={"role_requested": row.role_requested},
    )
    return row


async def list_access_requests(
    session: AsyncSession,
    *,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """List access requests, newest first, optionally filtered by status."""

    stmt = (
        select(AccessRequest)
        .options(
            selectinload(AccessRequest.reviewed_by),
            selectinload(AccessRequest.provisioned_user),
        )
        .order_by(AccessRequest.created_at.desc())
    )
    normalized = (status or "").strip().lower()
    if normalized in REQUEST_STATUSES:
        stmt = stmt.where(AccessRequest.status == normalized)
    rows = (await session.scalars(stmt)).all()
    return [access_request_to_dict(row) for row in rows]


async def get_access_request(session: AsyncSession, request_id: str) -> dict[str, Any]:
    """Return one access request for the admin console."""

    return access_request_to_dict(await _get_request(session, request_id))


async def create_password_reset_token(
    session: AsyncSession,
    user: User,
    settings: Settings,
) -> str:
    """Create a single-use password-setting token, invalidating older links."""

    now = _now()
    existing = (
        await session.scalars(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
        )
    ).all()
    for row in existing:
        row.used_at = now

    raw_token = secrets.token_urlsafe(32)
    token = PasswordResetToken(
        user_id=user.id,
        token_hash=_hash_token(raw_token),
        expires_at=now + timedelta(hours=settings.password_reset_expiry_hours),
        created_at=now,
    )
    session.add(token)
    await session.flush()
    return raw_token


async def approve_access_request(
    session: AsyncSession,
    request_id: str,
    *,
    settings: Settings,
    actor_id: str | None = None,
    role: str | None = None,
    admin_notes: str | None = None,
) -> ProvisionedAccountResult:
    """Approve a request and provision a local user with the requested role."""

    access_request = await _get_request(session, request_id)
    if access_request.is_provisioned:
        raise AppError(
            "This access request already has a provisioned account.",
            code="already_provisioned",
            status_code=409,
        )

    assigned_role = (role or access_request.role_requested).strip().lower()
    if assigned_role not in ROLE_PERMISSIONS:
        raise AppError(f"Unknown role '{assigned_role}'.", code="invalid_role", status_code=422)

    normalized_email = _normalize_email(access_request.email)
    existing = await session.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise AppError(
            "A user with that email already exists.",
            code="user_exists",
            status_code=409,
        )

    user = User(
        email=normalized_email,
        name=access_request.name,
        password_hash=hash_password(secrets.token_urlsafe(32)),
        role=assigned_role,
        is_active=True,
    )
    session.add(user)
    try:
        await session.flush()
    except IntegrityError as exc:
        raise AppError(
            "A user with that email already exists.",
            code="user_exists",
            status_code=409,
        ) from exc

    setup_token = await create_password_reset_token(session, user, settings)
    reviewer = await session.get(User, actor_id) if actor_id else None
    now = _now()
    notes = (admin_notes or "").strip()
    access_request.status = STATUS_APPROVED
    access_request.reviewed_by = reviewer
    access_request.reviewed_by_id = reviewer.id if reviewer is not None else None
    access_request.reviewed_at = now
    access_request.provisioned_user = user
    access_request.provisioned_user_id = user.id
    access_request.provisioned_at = now
    if notes:
        access_request.admin_notes = notes
    await session.flush()

    record_audit(
        session,
        action="access_request.approved",
        detail=f"Approved access request for {normalized_email} as {assigned_role}.",
        actor=reviewer.email if reviewer is not None else None,
        target_type="access_request",
        target_id=access_request.id,
        metadata={"user_id": user.id, "email": normalized_email, "role": assigned_role},
    )
    return ProvisionedAccountResult(
        request=access_request,
        user=user,
        setup_token=setup_token,
    )


async def create_password_reset_link(
    session: AsyncSession,
    request_id: str,
    *,
    settings: Settings,
    actor_id: str | None = None,
) -> ProvisionedAccountResult:
    """Generate a fresh password-setting link for an approved requester."""

    access_request = await _get_request(session, request_id)
    user = access_request.provisioned_user
    if not access_request.is_provisioned or user is None:
        raise AppError(
            "Approve this request before creating a password-setting link.",
            code="not_provisioned",
            status_code=400,
        )

    setup_token = await create_password_reset_token(session, user, settings)
    reviewer = await session.get(User, actor_id) if actor_id else None
    record_audit(
        session,
        action="access_request.password_link_created",
        detail=f"Created a new password-setting link for {user.email}.",
        actor=reviewer.email if reviewer is not None else None,
        target_type="access_request",
        target_id=access_request.id,
        metadata={"user_id": user.id},
    )
    await session.flush()
    return ProvisionedAccountResult(
        request=access_request,
        user=user,
        setup_token=setup_token,
    )


async def update_access_request(
    session: AsyncSession,
    request_id: str,
    *,
    status: str | None = None,
    admin_notes: str | None = None,
    actor_id: str | None = None,
) -> AccessRequest:
    """Reject/restore a request and record the admin decision."""

    access_request = await _get_request(session, request_id)
    normalized_status = status.strip().lower() if status is not None else None
    if normalized_status == STATUS_APPROVED:
        raise AppError(
            "Use the approve action to approve and provision an account.",
            code="validation_error",
            status_code=422,
        )
    if normalized_status is not None and normalized_status not in _PATCHABLE_STATUSES:
        raise AppError(
            "Choose a valid access-request status.",
            code="invalid_status",
            status_code=422,
        )
    if access_request.is_provisioned and normalized_status is not None:
        raise AppError(
            "This access request already has a provisioned account and must stay approved.",
            code="already_provisioned",
            status_code=409,
        )

    reviewer = await session.get(User, actor_id) if actor_id else None
    now = _now()
    if normalized_status is not None:
        access_request.status = normalized_status
    if admin_notes is not None:
        access_request.admin_notes = admin_notes.strip()
    access_request.reviewed_by = reviewer
    access_request.reviewed_by_id = reviewer.id if reviewer is not None else None
    access_request.reviewed_at = now
    await session.flush()

    action = (
        "access_request.rejected"
        if access_request.status == STATUS_REJECTED
        else "access_request.reviewed"
    )
    record_audit(
        session,
        action=action,
        detail=f"Updated access request for {access_request.email} (status={access_request.status}).",
        actor=reviewer.email if reviewer is not None else None,
        target_type="access_request",
        target_id=access_request.id,
    )
    return access_request


async def setup_password(
    session: AsyncSession,
    *,
    token: str,
    new_password: str,
) -> User:
    """Consume a one-time password-setting token and set the user's password."""

    now = _now()
    token_row = await session.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == _hash_token(token),
            PasswordResetToken.used_at.is_(None),
        )
    )
    if token_row is None or _as_utc(token_row.expires_at) <= now:
        raise AppError(
            "This password-setting link is invalid or has expired. Ask a workspace admin for a new link.",
            code="invalid_setup_token",
            status_code=400,
        )
    user = await session.get(User, token_row.user_id)
    if user is None or not user.is_active:
        raise AppError(
            "This password-setting link is invalid or has expired. Ask a workspace admin for a new link.",
            code="invalid_setup_token",
            status_code=400,
        )

    try:
        validate_password_policy(new_password)
    except PasswordPolicyError as exc:
        raise _policy_error(exc) from exc

    user.password_hash = hash_password(new_password)
    token_row.used_at = now
    await revoke_user_sessions(session, user.id)
    record_audit(
        session,
        action="auth.password_setup",
        detail="Password set from a one-time link.",
        actor=user.email,
        target_type="user",
        target_id=user.id,
    )
    await session.flush()
    return user
