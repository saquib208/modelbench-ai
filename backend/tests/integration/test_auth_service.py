from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from modelbench.auth import service
from modelbench.config import Environment, Settings
from modelbench.core.exceptions import AppError
from modelbench.database.models import User, UserSession


def local_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "environment": Environment.PRODUCTION,
        "database_url": "postgresql+asyncpg://localhost:5432/modelbench",
        "log_level": "CRITICAL",
        "api_auth_token": "a" * 48,
        "auth_mode": "local",
        "rate_limit_per_minute": 0,
        "cookie_secure": False,
    }
    values.update(overrides)
    return Settings(**values)


async def test_setup_admin_creates_only_once(database):
    settings = local_settings()
    async with database.session() as session:
        result = await service.setup_admin(
            session,
            email="Admin@Example.com",
            name="Admin",
            password="a-strong-password",
            settings=settings,
        )
        assert result.user.role == "admin"
        assert result.user.email == "admin@example.com"
        assert result.session_token

    async with database.session() as session:
        with pytest.raises(AppError) as exc:
            await service.setup_admin(
                session,
                email="other@example.com",
                name="Other",
                password="a-strong-password",
                settings=settings,
            )
    assert exc.value.code == "setup_already_completed"
    assert exc.value.status_code == 409


async def test_create_user_duplicate_and_unknown_role(database):
    async with database.session() as session:
        user = await service.create_user(
            session,
            email="qa@example.com",
            name="QA",
            role="qa_engineer",
            password="a-strong-password",
        )
        assert user.email == "qa@example.com"
        with pytest.raises(AppError) as duplicate:
            await service.create_user(
                session,
                email="QA@example.com",
                name="QA 2",
                role="qa_engineer",
                password="a-strong-password",
            )
        assert duplicate.value.code == "user_exists"
        with pytest.raises(AppError):
            await service.create_user(
                session,
                email="bad@example.com",
                name="Bad",
                role="root",
                password="a-strong-password",
            )


async def test_login_wrong_password_and_throttle(database):
    settings = local_settings()
    async with database.session() as session:
        await service.create_user(
            session,
            email="throttle@example.com",
            name="Throttle",
            role="viewer",
            password="a-strong-password",
        )
    async with database.session() as session:
        with pytest.raises(AppError) as wrong:
            await service.authenticate_user(
                session,
                email="throttle@example.com",
                password="wrong-password",
                settings=settings,
                ip_address="10.0.0.1",
            )
        assert wrong.value.code == "invalid_credentials"
    for _ in range(9):
        async with database.session() as session:
            with pytest.raises(AppError):
                await service.authenticate_user(
                    session,
                    email="throttle@example.com",
                    password="wrong-password",
                    settings=settings,
                    ip_address="10.0.0.1",
                )
    async with database.session() as session:
        with pytest.raises(AppError) as throttled:
            await service.authenticate_user(
                session,
                email="throttle@example.com",
                password="a-strong-password",
                settings=settings,
                ip_address="10.0.0.1",
            )
    assert throttled.value.code == "rate_limited"
    assert throttled.value.status_code == 429


async def test_inactive_user_cannot_login(database):
    settings = local_settings()
    async with database.session() as session:
        user = await service.create_user(
            session,
            email="inactive@example.com",
            name="Inactive",
            role="viewer",
            password="a-strong-password",
        )
        user.is_active = False
    async with database.session() as session:
        with pytest.raises(AppError) as exc:
            await service.authenticate_user(
                session,
                email="inactive@example.com",
                password="a-strong-password",
                settings=settings,
                ip_address="10.0.0.2",
            )
    assert exc.value.status_code == 401


async def test_resolve_session_expiry_and_revocation(database):
    settings = local_settings()
    async with database.session() as session:
        result = await service.setup_admin(
            session,
            email="admin-resolve@example.com",
            name="Admin",
            password="a-strong-password",
            settings=settings,
        )
        token = result.session_token
        user_id = result.user.id

    async with database.session() as session:
        resolved = await service.resolve_session(session, token, settings)
        assert resolved is not None
        assert resolved[0].id == user_id

    async with database.session() as session:
        row = await session.scalar(select(UserSession).where(UserSession.user_id == user_id))
        assert row is not None
        row.expires_at = datetime.now(UTC) - timedelta(minutes=1)

    async with database.session() as session:
        assert await service.resolve_session(session, token, settings) is None

    async with database.session() as session:
        row = await session.scalar(select(UserSession).where(UserSession.user_id == user_id))
        assert row is not None
        row.expires_at = datetime.now(UTC) + timedelta(hours=1)
        row.revoked_at = datetime.now(UTC)

    async with database.session() as session:
        assert await service.resolve_session(session, token, settings) is None


async def test_change_password_revokes_other_sessions(database):
    settings = local_settings()
    async with database.session() as session:
        admin = await service.setup_admin(
            session,
            email="admin-pw@example.com",
            name="Admin",
            password="a-strong-password",
            settings=settings,
        )
        user = await service.create_user(
            session,
            email="user-pw@example.com",
            name="User",
            role="viewer",
            password="a-strong-password",
        )
        first = await service.create_session(session, user, settings)
        second = await service.create_session(session, user, settings)
        await service.change_password(
            session,
            user,
            current_password="a-strong-password",
            new_password="another-strong-password",
            settings=settings,
            current_session_id=first.session_id,
        )
        assert admin.session_token
        token1 = first.session_token
        token2 = second.session_token

    async with database.session() as session:
        with pytest.raises(AppError):
            await service.change_password(
                session,
                await session.get(User, user.id),
                current_password="wrong-password",
                new_password="another-strong-password",
                settings=settings,
                current_session_id=None,
            )

    async with database.session() as session:
        sessions = (
            await session.scalars(
                select(UserSession).where(
                    UserSession.user_id == user.id,
                    UserSession.revoked_at.is_(None),
                )
            )
        ).all()
        hashes = {row.token_hash for row in sessions}
        assert service.hash_session_token(token2) not in hashes
        assert service.hash_session_token(token1) in hashes


async def test_update_user_admin_guards(database):
    async with database.session() as session:
        admin = await service.create_user(
            session,
            email="admin-guard@example.com",
            name="Admin",
            role="admin",
            password="a-strong-password",
        )
        with pytest.raises(AppError) as last_admin:
            await service.update_user(session, admin.id, role="viewer", acting_user_id=admin.id)
        assert last_admin.value.code == "last_admin_required"
        with pytest.raises(AppError) as self_deactivate:
            await service.update_user(session, admin.id, is_active=False, acting_user_id=admin.id)
        assert self_deactivate.value.code == "cannot_deactivate_self"

        second = await service.create_user(
            session,
            email="admin2-guard@example.com",
            name="Admin2",
            role="admin",
            password="a-strong-password",
        )
        demoted = await service.update_user(
            session, second.id, role="viewer", acting_user_id=admin.id
        )
        assert demoted.role == "viewer"


async def test_role_change_revokes_sessions(database):
    settings = local_settings()
    async with database.session() as session:
        admin = await service.create_user(
            session,
            email="admin-revoke@example.com",
            name="Admin",
            role="admin",
            password="a-strong-password",
        )
        user = await service.create_user(
            session,
            email="user-revoke@example.com",
            name="User",
            role="qa_engineer",
            password="a-strong-password",
        )
        created = await service.create_session(session, user, settings)
        await service.update_user(session, user.id, role="viewer", acting_user_id=admin.id)
        token = created.session_token

    async with database.session() as session:
        assert await service.resolve_session(session, token, settings) is None


async def test_admin_reset_password_revokes_sessions(database):
    settings = local_settings()
    async with database.session() as session:
        user = await service.create_user(
            session,
            email="user-reset@example.com",
            name="User",
            role="viewer",
            password="a-strong-password",
        )
        created = await service.create_session(session, user, settings)
        await service.admin_reset_password(session, user.id, new_password="reset-strong-password")
        token = created.session_token

    async with database.session() as session:
        assert await service.resolve_session(session, token, settings) is None


async def test_seed_bootstrap_admin_is_idempotent(database):
    settings = local_settings(
        bootstrap_admin_email="bootstrap@example.com",
        bootstrap_admin_password="bootstrap-password",
    )
    await service.seed_bootstrap_admin(database, settings)
    await service.seed_bootstrap_admin(database, settings)
    async with database.session() as session:
        users = (await session.scalars(select(User))).all()
    assert len(users) == 1
    assert users[0].email == "bootstrap@example.com"
    assert users[0].role == "admin"


async def test_seed_bootstrap_admin_skips_when_off(database):
    settings = local_settings(
        environment=Environment.DEVELOPMENT,
        auth_mode="off",
        bootstrap_admin_email="bootstrap@example.com",
        bootstrap_admin_password="bootstrap-password",
    )
    await service.seed_bootstrap_admin(database, settings)
    async with database.session() as session:
        assert (await session.scalars(select(User))).all() == []


async def test_list_users_omits_password_hash(database):
    async with database.session() as session:
        await service.create_user(
            session,
            email="list@example.com",
            name="List",
            role="viewer",
            password="a-strong-password",
        )
        users = await service.list_users(session)
    assert len(users) == 1
    assert "password_hash" not in users[0]
    assert users[0]["email"] == "list@example.com"
