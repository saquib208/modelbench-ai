"""Local user, session and user-management services."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.config import Settings
from modelbench.core.audit import record_audit
from modelbench.core.exceptions import AppError
from modelbench.core.passwords import (
    PasswordPolicyError,
    hash_password,
    validate_password_policy,
    verify_password,
)
from modelbench.core.rbac import ROLE_PERMISSIONS, Role
from modelbench.database.connection import Database
from modelbench.database.models import User, UserSession

logger = structlog.get_logger(__name__)

_LOGIN_WINDOW_SECONDS = 60.0
_LOGIN_MAX_FAILURES = 10
_login_failures: dict[str, list[float]] = {}


@dataclass(frozen=True, slots=True)
class AuthResult:
    """Result of creating or authenticating a user session."""

    user: User
    session_token: str
    session_id: str
    expires_at: datetime


def hash_session_token(token: str) -> str:
    """Hash a raw session token for storage or lookup."""

    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(UTC)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def is_demo_account_email(email: str | None, settings: Settings) -> bool:
    """Return whether an email belongs to the configured read-only demo viewer."""

    if not email:
        return False
    return _normalize_email(email) == _normalize_email(settings.demo_viewer_email)


def _policy_error(exc: PasswordPolicyError) -> AppError:
    return AppError(str(exc), code="password_policy", status_code=422)


def _throttle_key(email: str, ip_address: str | None) -> str:
    return f"{ip_address or 'unknown'}:{email}"


def _check_login_throttle(key: str, now: datetime) -> None:
    cutoff = now.timestamp() - _LOGIN_WINDOW_SECONDS
    recent = [stamp for stamp in _login_failures.get(key, []) if stamp > cutoff]
    _login_failures[key] = recent
    if len(recent) >= _LOGIN_MAX_FAILURES:
        raise AppError(
            "Too many failed login attempts. Please retry shortly.",
            code="rate_limited",
            status_code=429,
        )


def _record_login_failure(key: str, now: datetime) -> None:
    cutoff = now.timestamp() - _LOGIN_WINDOW_SECONDS
    recent = [stamp for stamp in _login_failures.get(key, []) if stamp > cutoff]
    recent.append(now.timestamp())
    _login_failures[key] = recent
    if len(_login_failures) > 10000:
        stale = [item for item, stamps in _login_failures.items() if not stamps]
        for item in stale:
            _login_failures.pop(item, None)


async def get_user_count(session: AsyncSession) -> int:
    """Return the total number of local users."""

    return int(await session.scalar(select(func.count()).select_from(User)) or 0)


async def create_session(
    session: AsyncSession,
    user: User,
    settings: Settings,
    *,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResult:
    """Create a server-side session and return its raw token."""

    now = _now()
    token = secrets.token_urlsafe(32)
    absolute_expires = now + timedelta(days=settings.session_absolute_days)
    idle_expires = min(now + timedelta(hours=settings.session_idle_hours), absolute_expires)
    row = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(token),
        expires_at=idle_expires,
        absolute_expires_at=absolute_expires,
        created_at=now,
        last_seen_at=now,
        user_agent=(user_agent or "")[:255] or None,
        ip_address=(ip_address or "")[:64] or None,
    )
    session.add(row)
    await session.flush()
    return AuthResult(
        user=user,
        session_token=token,
        session_id=row.id,
        expires_at=idle_expires,
    )


async def setup_admin(
    session: AsyncSession,
    *,
    email: str,
    name: str,
    password: str,
    settings: Settings,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResult:
    """Create the first admin user when no users exist yet."""

    if await get_user_count(session) > 0:
        raise AppError(
            "Setup has already been completed.",
            code="setup_already_completed",
            status_code=409,
        )
    try:
        validate_password_policy(password)
    except PasswordPolicyError as exc:
        raise _policy_error(exc) from exc
    normalized = _normalize_email(email)
    if not normalized:
        raise AppError("Email is required.", code="invalid_email", status_code=422)
    user = User(
        email=normalized,
        name=name.strip(),
        password_hash=hash_password(password),
        role=Role.ADMIN.value,
        is_active=True,
    )
    session.add(user)
    await session.flush()
    record_audit(
        session,
        action="auth.setup",
        detail=f"Created initial admin account {normalized}.",
        actor=normalized,
        target_type="user",
        target_id=user.id,
    )
    return await create_session(
        session, user, settings, user_agent=user_agent, ip_address=ip_address
    )


async def authenticate_user(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    settings: Settings,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResult:
    """Verify credentials, apply login throttling and create a session."""

    normalized = _normalize_email(email)
    now = _now()
    key = _throttle_key(normalized, ip_address)
    _check_login_throttle(key, now)

    user = await session.scalar(select(User).where(User.email == normalized))
    valid = user is not None and user.is_active and verify_password(password, user.password_hash)
    if not valid or user is None:
        _record_login_failure(key, now)
        record_audit(
            session,
            action="auth.login_failed",
            detail=f"Failed login attempt for {normalized}.",
            actor=normalized,
            target_type="user",
        )
        raise AppError(
            "Invalid email or password.",
            code="invalid_credentials",
            status_code=401,
        )

    _login_failures.pop(key, None)
    user.last_login_at = now
    record_audit(
        session,
        action="auth.login",
        detail=f"Signed in as {normalized}.",
        actor=normalized,
        target_type="user",
        target_id=user.id,
    )
    return await create_session(
        session, user, settings, user_agent=user_agent, ip_address=ip_address
    )


async def resolve_session(
    session: AsyncSession,
    token: str,
    settings: Settings,
) -> tuple[User, UserSession] | None:
    """Resolve a raw session token to an active user and session row."""

    row = await session.scalar(
        select(UserSession).where(
            UserSession.token_hash == hash_session_token(token),
            UserSession.revoked_at.is_(None),
        )
    )
    if row is None:
        return None
    now = _now()
    if _as_utc(row.expires_at) <= now or _as_utc(row.absolute_expires_at) <= now:
        return None
    user = await session.get(User, row.user_id)
    if user is None or not user.is_active:
        return None
    row.last_seen_at = now
    row.expires_at = min(
        now + timedelta(hours=settings.session_idle_hours),
        _as_utc(row.absolute_expires_at),
    )
    await session.flush()
    return user, row


async def revoke_session(session: AsyncSession, session_id: str) -> None:
    """Revoke a single session."""

    row = await session.get(UserSession, session_id)
    if row is not None and row.revoked_at is None:
        row.revoked_at = _now()
        await session.flush()


async def revoke_user_sessions(
    session: AsyncSession,
    user_id: str,
    *,
    except_session_id: str | None = None,
) -> int:
    """Revoke every active session for a user, optionally keeping one."""

    rows = (
        await session.scalars(
            select(UserSession).where(
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None),
            )
        )
    ).all()
    now = _now()
    count = 0
    for row in rows:
        if except_session_id is not None and row.id == except_session_id:
            continue
        row.revoked_at = now
        count += 1
    await session.flush()
    return count


async def change_password(
    session: AsyncSession,
    user: User,
    *,
    current_password: str,
    new_password: str,
    settings: Settings,
    current_session_id: str | None,
) -> None:
    """Change a user's own password and revoke their other sessions."""

    del settings
    if not verify_password(current_password, user.password_hash):
        raise AppError(
            "Current password is incorrect.",
            code="invalid_credentials",
            status_code=401,
        )
    try:
        validate_password_policy(new_password)
    except PasswordPolicyError as exc:
        raise _policy_error(exc) from exc
    user.password_hash = hash_password(new_password)
    await revoke_user_sessions(session, user.id, except_session_id=current_session_id)
    record_audit(
        session,
        action="auth.password_changed",
        detail="Password changed.",
        actor=user.email,
        target_type="user",
        target_id=user.id,
    )
    await session.flush()


async def _get_user(session: AsyncSession, user_id: str) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise AppError("User was not found.", code="user_not_found", status_code=404)
    return user


async def _active_admin_count(session: AsyncSession, exclude_user_id: str | None = None) -> int:
    stmt = (
        select(func.count())
        .select_from(User)
        .where(User.role == Role.ADMIN.value, User.is_active.is_(True))
    )
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    return int(await session.scalar(stmt) or 0)


def user_to_dict(user: User) -> dict[str, Any]:
    """Serialize a user without exposing the password hash."""

    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "is_active": user.is_active,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


async def list_users(session: AsyncSession) -> list[dict[str, Any]]:
    """List local users without exposing password hashes."""

    rows = (await session.scalars(select(User).order_by(User.created_at.asc()))).all()
    return [user_to_dict(row) for row in rows]


async def create_user(
    session: AsyncSession,
    *,
    email: str,
    name: str,
    role: str,
    password: str,
) -> User:
    """Create a local user with a validated role and password."""

    if role not in ROLE_PERMISSIONS:
        raise AppError(
            f"Unknown role '{role}'.",
            code="invalid_role",
            status_code=422,
        )
    try:
        validate_password_policy(password)
    except PasswordPolicyError as exc:
        raise _policy_error(exc) from exc
    normalized = _normalize_email(email)
    if not normalized:
        raise AppError("Email is required.", code="invalid_email", status_code=422)
    existing = await session.scalar(select(User).where(User.email == normalized))
    if existing is not None:
        raise AppError(
            "A user with that email already exists.", code="user_exists", status_code=409
        )
    user = User(
        email=normalized,
        name=name.strip(),
        password_hash=hash_password(password),
        role=role,
        is_active=True,
    )
    session.add(user)
    await session.flush()
    record_audit(
        session,
        action="user.created",
        detail=f"Created user {normalized} with role {role}.",
        target_type="user",
        target_id=user.id,
    )
    return user


async def update_user(
    session: AsyncSession,
    user_id: str,
    *,
    name: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    acting_user_id: str | None = None,
) -> User:
    """Update a user's profile, role or active status with admin safeguards."""

    user = await _get_user(session, user_id)
    if role is not None and role not in ROLE_PERMISSIONS:
        raise AppError(f"Unknown role '{role}'.", code="invalid_role", status_code=422)
    if acting_user_id == user.id and is_active is False:
        raise AppError(
            "You cannot deactivate your own account.",
            code="cannot_deactivate_self",
            status_code=409,
        )
    new_role = role if role is not None else user.role
    new_active = is_active if is_active is not None else user.is_active
    was_active_admin = user.role == Role.ADMIN.value and user.is_active
    if (
        was_active_admin
        and (new_role != Role.ADMIN.value or not new_active)
        and await _active_admin_count(session, exclude_user_id=user.id) == 0
    ):
        raise AppError(
            "At least one active admin must remain.",
            code="last_admin_required",
            status_code=409,
        )
    role_changed = new_role != user.role
    user.role = new_role
    user.is_active = new_active
    if name is not None:
        user.name = name.strip()
    if role_changed or not new_active:
        await revoke_user_sessions(session, user.id)
    record_audit(
        session,
        action="user.updated",
        detail=(
            f"Updated user {user.email}: role={user.role}, active={user.is_active}"
            + (", sessions_revoked=true" if role_changed or not new_active else "")
        ),
        target_type="user",
        target_id=user.id,
    )
    await session.flush()
    return user


async def admin_reset_password(
    session: AsyncSession,
    user_id: str,
    *,
    new_password: str,
) -> User:
    """Set a new password for a user and revoke all their sessions."""

    user = await _get_user(session, user_id)
    try:
        validate_password_policy(new_password)
    except PasswordPolicyError as exc:
        raise _policy_error(exc) from exc
    user.password_hash = hash_password(new_password)
    await revoke_user_sessions(session, user.id)
    record_audit(
        session,
        action="user.password_reset",
        detail=f"Reset password for {user.email}.",
        target_type="user",
        target_id=user.id,
    )
    await session.flush()
    return user


async def admin_revoke_sessions(session: AsyncSession, user_id: str) -> int:
    """Revoke all sessions for a user, validating the user exists."""

    user = await _get_user(session, user_id)
    count = await revoke_user_sessions(session, user.id)
    record_audit(
        session,
        action="user.sessions_revoked",
        detail=f"Revoked {count} active session(s) for {user.email}.",
        target_type="user",
        target_id=user.id,
    )
    await session.flush()
    return count


async def demo_viewer_available(session: AsyncSession, settings: Settings) -> bool:
    """Return whether the public read-only demo view can be opened."""

    if settings.auth_mode != "local" or not settings.demo_viewer_password:
        return False
    email = _normalize_email(settings.demo_viewer_email)
    user = await session.scalar(select(User).where(User.email == email))
    if user is not None:
        return bool(user.is_active and user.role == Role.VIEWER.value)
    return await get_user_count(session) > 0


async def _create_demo_viewer(session: AsyncSession, settings: Settings) -> User:
    email = _normalize_email(settings.demo_viewer_email)
    user = User(
        email=email,
        name="Demo Viewer",
        password_hash=hash_password(settings.demo_viewer_password or secrets.token_urlsafe(48)),
        role=Role.VIEWER.value,
        is_active=True,
    )
    session.add(user)
    await session.flush()
    record_audit(
        session,
        action="auth.demo_viewer_created",
        detail=f"Created read-only demo viewer account {email}.",
        actor=email,
        target_type="user",
        target_id=user.id,
    )
    logger.info("demo_viewer_created", email=email)
    return user


async def seed_demo_viewer(database: Database, settings: Settings) -> None:
    """Ensure the configured read-only demo viewer exists when opted in."""

    if settings.auth_mode != "local" or not settings.demo_viewer_password:
        return
    email = _normalize_email(settings.demo_viewer_email)
    async with database.session() as session:
        # Never create the demo account before first-run admin setup; a stray
        # viewer row would otherwise count as the first user and lock setup.
        if await get_user_count(session) == 0:
            return
        user = await session.scalar(select(User).where(User.email == email))
        if user is None:
            await _create_demo_viewer(session, settings)
            return
        if user.role != Role.VIEWER.value or not user.is_active:
            logger.warning("demo_viewer_misconfigured", email=email)
            return
        if not verify_password(settings.demo_viewer_password, user.password_hash):
            user.password_hash = hash_password(settings.demo_viewer_password)
            await session.flush()
            logger.info("demo_viewer_password_synced", email=email)


async def demo_login(
    session: AsyncSession,
    settings: Settings,
    *,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResult:
    """Open a read-only session for the configured demo viewer account."""

    if settings.auth_mode != "local":
        raise AppError(
            "Demo view is unavailable when authentication is disabled.",
            code="demo_unavailable",
            status_code=503,
        )
    if not settings.demo_viewer_password:
        raise AppError(
            "Demo access is not configured. Submit an access request to explore the workspace.",
            code="demo_unavailable",
            status_code=503,
        )
    email = _normalize_email(settings.demo_viewer_email)
    user = await session.scalar(select(User).where(User.email == email))
    if user is None:
        if await get_user_count(session) == 0:
            raise AppError(
                "Demo access is not configured. Submit an access request to explore the workspace.",
                code="demo_unavailable",
                status_code=503,
            )
        user = await _create_demo_viewer(session, settings)
    if not user.is_active or user.role != Role.VIEWER.value:
        raise AppError(
            "Demo access is not available right now.",
            code="demo_misconfigured",
            status_code=503,
        )
    user.last_login_at = _now()
    record_audit(
        session,
        action="auth.demo_login",
        detail=f"Opened read-only demo view as {email}.",
        actor=email,
        target_type="user",
        target_id=user.id,
        metadata={"demo": True},
    )
    return await create_session(
        session,
        user,
        settings,
        user_agent=user_agent,
        ip_address=ip_address,
    )


async def seed_bootstrap_admin(database: Database, settings: Settings) -> None:
    """Idempotently create the first admin from bootstrap env vars when needed."""

    if settings.auth_mode != "local":
        return
    if not settings.bootstrap_admin_email or not settings.bootstrap_admin_password:
        return
    async with database.session() as session:
        if await get_user_count(session) > 0:
            return
        await create_user(
            session,
            email=settings.bootstrap_admin_email,
            name="Workspace Admin",
            role=Role.ADMIN.value,
            password=settings.bootstrap_admin_password,
        )
    logger.info("bootstrap_admin_created", email=settings.bootstrap_admin_email.strip().lower())
