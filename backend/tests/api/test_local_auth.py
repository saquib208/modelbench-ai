from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select

from modelbench.auth import service
from modelbench.config import Environment, Settings
from modelbench.database.connection import Database
from modelbench.database.models import User, UserSession
from modelbench.main import create_app

PASSWORD = "a-strong-password"
ORIGIN = {"Origin": "http://test"}


def local_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "environment": Environment.PRODUCTION,
        "database_url": "postgresql+asyncpg://localhost:5432/modelbench",
        "log_level": "CRITICAL",
        "api_auth_token": "s" * 48,
        "auth_mode": "local",
        "rate_limit_per_minute": 0,
        "cors_origins": ["http://test"],
        "cookie_secure": False,
    }
    values.update(overrides)
    return Settings(**values)


def build_app(database: Database, **overrides: object) -> FastAPI:
    return create_app(local_settings(**overrides), database=database)


@pytest.fixture
async def local_client(database: Database) -> AsyncIterator[httpx.AsyncClient]:
    app = build_app(database)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def _setup_admin(client: httpx.AsyncClient) -> httpx.Response:
    return await client.post(
        "/api/v1/auth/setup",
        json={"email": "admin@example.com", "name": "Admin", "password": PASSWORD},
    )


async def _create_user(database: Database, email: str, role: str) -> User:
    async with database.session() as session:
        return await service.create_user(
            session,
            email=email,
            name=email.split("@")[0],
            role=role,
            password=PASSWORD,
        )


async def _login(client: httpx.AsyncClient, email: str, password: str = PASSWORD) -> httpx.Response:
    return await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )


async def test_status_setup_then_already_completed(local_client: httpx.AsyncClient) -> None:
    status = await local_client.get("/api/v1/auth/status")
    assert status.status_code == 200
    assert status.json() == {
        "setup_required": True,
        "auth_mode": "local",
        "demo_available": False,
    }

    setup = await _setup_admin(local_client)
    assert setup.status_code == 201
    body = setup.json()
    assert body["role"] == "admin"
    assert body["permissions"] == ["*"]
    assert body["auth_method"] == "session"
    assert body["user"]["email"] == "admin@example.com"
    assert "mb_session" in setup.headers.get("set-cookie", "")

    status = await local_client.get("/api/v1/auth/status")
    assert status.json() == {
        "setup_required": False,
        "auth_mode": "local",
        "demo_available": False,
    }

    second = await local_client.post(
        "/api/v1/auth/setup",
        json={"email": "other@example.com", "name": "Other", "password": PASSWORD},
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "setup_already_completed"


async def test_login_logout_and_me(local_client: httpx.AsyncClient) -> None:
    await _setup_admin(local_client)
    logout = await local_client.post("/api/v1/auth/logout", json={}, headers=ORIGIN)
    assert logout.status_code == 200

    me = await local_client.get("/api/v1/auth/me")
    assert me.status_code == 401

    wrong = await _login(local_client, "admin@example.com", "wrong-password")
    assert wrong.status_code == 401
    assert wrong.json()["error"]["code"] == "invalid_credentials"

    login = await _login(local_client, "admin@example.com")
    assert login.status_code == 200
    assert "mb_session" in login.headers.get("set-cookie", "")

    me = await local_client.get("/api/v1/auth/me")
    assert me.status_code == 200
    payload = me.json()
    assert payload["role"] == "admin"
    assert payload["permissions"] == ["*"]
    assert payload["auth_method"] == "session"
    assert payload["kind"] == "user"


async def test_session_cookie_flags(database: Database) -> None:
    app = build_app(database, cookie_secure=True)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="https://test") as client:
        setup = await client.post(
            "/api/v1/auth/setup",
            json={"email": "admin@example.com", "name": "Admin", "password": PASSWORD},
        )
    cookie = setup.headers.get("set-cookie", "")
    assert "HttpOnly" in cookie
    assert "samesite=lax" in cookie.lower()
    assert "Path=/" in cookie
    assert "Secure" in cookie


async def test_cookie_mutation_requires_matching_origin(
    local_client: httpx.AsyncClient,
) -> None:
    await _setup_admin(local_client)
    payload = {"general": {"workspace_name": "Renamed"}}

    no_origin = await local_client.patch("/api/v1/settings", json=payload)
    assert no_origin.status_code == 403
    assert no_origin.json()["error"]["code"] == "csrf_origin_mismatch"

    bad_origin = await local_client.patch(
        "/api/v1/settings", json=payload, headers={"Origin": "http://evil.test"}
    )
    assert bad_origin.status_code == 403
    assert bad_origin.json()["error"]["code"] == "csrf_origin_mismatch"

    ok = await local_client.patch("/api/v1/settings", json=payload, headers=ORIGIN)
    assert ok.status_code == 200


async def test_expired_session_is_rejected_and_cookie_cleared(
    database: Database, local_client: httpx.AsyncClient
) -> None:
    await _setup_admin(local_client)
    async with database.session() as session:
        row = await session.scalar(select(UserSession))
        assert row is not None
        row.expires_at = datetime.now(UTC) - timedelta(minutes=1)

    me = await local_client.get("/api/v1/auth/me")
    assert me.status_code == 401
    assert "mb_session=" in me.headers.get("set-cookie", "")
    assert (
        "Max-Age=0" in me.headers.get("set-cookie", "")
        or "max-age=0" in me.headers.get("set-cookie", "").lower()
    )


async def test_revoked_session_is_rejected(
    database: Database, local_client: httpx.AsyncClient
) -> None:
    await _setup_admin(local_client)
    async with database.session() as session:
        row = await session.scalar(select(UserSession))
        assert row is not None
        row.revoked_at = datetime.now(UTC)

    me = await local_client.get("/api/v1/auth/me")
    assert me.status_code == 401


async def test_role_change_and_deactivation_revoke_sessions(database: Database) -> None:
    admin_app = build_app(database)
    qa_app = build_app(database)
    async with (
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=admin_app), base_url="http://test"
        ) as admin_client,
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=qa_app), base_url="http://test"
        ) as qa_client,
    ):
        await _setup_admin(admin_client)
        created = await admin_client.post(
            "/api/v1/users",
            json={
                "email": "qa@example.com",
                "name": "QA",
                "role": "qa_engineer",
                "password": PASSWORD,
            },
            headers=ORIGIN,
        )
        assert created.status_code == 201
        user_id = created.json()["id"]

        assert (await _login(qa_client, "qa@example.com")).status_code == 200
        assert (await qa_client.get("/api/v1/auth/me")).status_code == 200

        changed = await admin_client.patch(
            f"/api/v1/users/{user_id}",
            json={"role": "viewer"},
            headers=ORIGIN,
        )
        assert changed.status_code == 200
        assert (await qa_client.get("/api/v1/auth/me")).status_code == 401

        assert (await _login(qa_client, "qa@example.com")).status_code == 200
        deactivated = await admin_client.patch(
            f"/api/v1/users/{user_id}",
            json={"is_active": False},
            headers=ORIGIN,
        )
        assert deactivated.status_code == 200
        assert (await qa_client.get("/api/v1/auth/me")).status_code == 401
        assert (await _login(qa_client, "qa@example.com")).status_code == 401


async def test_users_endpoints_admin_only_and_last_admin_guard(
    database: Database, local_client: httpx.AsyncClient
) -> None:
    setup = await _setup_admin(local_client)
    admin_id = setup.json()["user"]["id"]

    users = await local_client.get("/api/v1/users")
    assert users.status_code == 200
    rows = users.json()
    assert len(rows) == 1
    assert "password_hash" not in rows[0]

    created = await local_client.post(
        "/api/v1/users",
        json={
            "email": "viewer@example.com",
            "name": "Viewer",
            "role": "viewer",
            "password": PASSWORD,
        },
        headers=ORIGIN,
    )
    assert created.status_code == 201
    viewer_id = created.json()["id"]

    duplicate = await local_client.post(
        "/api/v1/users",
        json={
            "email": "viewer@example.com",
            "name": "Viewer",
            "role": "viewer",
            "password": PASSWORD,
        },
        headers=ORIGIN,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "user_exists"

    demote = await local_client.patch(
        f"/api/v1/users/{admin_id}", json={"role": "viewer"}, headers=ORIGIN
    )
    assert demote.status_code == 409
    assert demote.json()["error"]["code"] == "last_admin_required"

    self_deactivate = await local_client.patch(
        f"/api/v1/users/{admin_id}", json={"is_active": False}, headers=ORIGIN
    )
    assert self_deactivate.status_code == 409
    assert self_deactivate.json()["error"]["code"] == "cannot_deactivate_self"

    reset = await local_client.post(
        f"/api/v1/users/{viewer_id}/reset-password",
        json={"new_password": "another-strong-password"},
        headers=ORIGIN,
    )
    assert reset.status_code == 200

    viewer_app = build_app(database)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=viewer_app), base_url="http://test"
    ) as viewer_client:
        assert (await _login(viewer_client, "viewer@example.com")).status_code == 401
        assert (
            await _login(viewer_client, "viewer@example.com", "another-strong-password")
        ).status_code == 200
        forbidden = await viewer_client.get("/api/v1/users")
        assert forbidden.status_code == 403
        assert forbidden.json()["error"]["code"] == "permission_denied"


async def test_shared_token_and_api_key_auth(database: Database) -> None:
    app = build_app(database)
    async with (
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as admin_client,
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        anonymous = await client.get("/api/v1/models")
        assert anonymous.status_code == 401
        assert anonymous.json()["error"]["code"] == "authentication_required"

        service_call = await client.get(
            "/api/v1/models", headers={"Authorization": f"Bearer {'s' * 48}"}
        )
        assert service_call.status_code == 200

        await _setup_admin(admin_client)
        created = await admin_client.post(
            "/api/v1/api-keys",
            json={"name": "viewer-key", "scope": "viewer"},
            headers=ORIGIN,
        )
        assert created.status_code == 201
        secret = created.json()["secret"]
        key_id = created.json()["id"]

        key_call = await client.get("/api/v1/models", headers={"Authorization": f"Bearer {secret}"})
        assert key_call.status_code == 200

        revoked = await admin_client.delete(f"/api/v1/api-keys/{key_id}", headers=ORIGIN)
        assert revoked.status_code == 200
        after_revoke = await client.get(
            "/api/v1/models", headers={"Authorization": f"Bearer {secret}"}
        )
        assert after_revoke.status_code == 401
        assert after_revoke.json()["error"]["code"] == "invalid_credentials"


async def test_workspace_summary_and_viewer_reads(database: Database) -> None:
    await _create_user(database, "viewer@example.com", "viewer")
    app = build_app(database)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await _login(client, "viewer@example.com")).status_code == 200
        summary = await client.get("/api/v1/workspace/summary")
        assert summary.status_code == 200
        assert "workspace_name" in summary.json()
        evaluators = await client.get("/api/v1/evaluators")
        assert evaluators.status_code == 200


DEMO_PASSWORD = "Demo-Viewer-Password-2026!"


async def test_demo_login_returns_503_when_not_configured(
    database: Database,
) -> None:
    await _create_user(database, "admin@example.com", "admin")
    app = build_app(database)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post("/api/v1/auth/demo")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "demo_unavailable"
        assert "mb_session" not in response.headers.get("set-cookie", "")
        status = await client.get("/api/v1/auth/status")
        assert status.json() == {
            "setup_required": False,
            "auth_mode": "local",
            "demo_available": False,
        }


async def test_demo_login_opens_read_only_viewer_session(
    database: Database,
) -> None:
    await _create_user(database, "admin@example.com", "admin")
    app = build_app(database, demo_viewer_password=DEMO_PASSWORD)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        status = await client.get("/api/v1/auth/status")
        assert status.json() == {
            "setup_required": False,
            "auth_mode": "local",
            "demo_available": True,
        }

        opened = await client.post("/api/v1/auth/demo")
        assert opened.status_code == 200, opened.text
        body = opened.json()
        assert body["role"] == "viewer"
        assert body["demo"] is True
        assert body["auth_method"] == "session"
        assert body["user"]["email"] == "demo-viewer@modelbench.local"
        assert "settings:read" not in body["permissions"]
        assert all(not permission.endswith(":write") for permission in body["permissions"])
        assert "mb_session" in opened.headers.get("set-cookie", "")

        me = await client.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["demo"] is True

        # Read-only: listing works, mutating endpoints are forbidden.
        assert (await client.get("/api/v1/models")).status_code == 200
        denied = await client.post("/api/v1/datasets", json={"name": "Nope"}, headers=ORIGIN)
        assert denied.status_code == 403
        denied_admin = await client.get("/api/v1/access-requests")
        assert denied_admin.status_code == 403
        password_change = await client.post(
            "/api/v1/auth/password",
            json={"current_password": DEMO_PASSWORD, "new_password": "another-strong-password"},
            headers=ORIGIN,
        )
        assert password_change.status_code == 403
        assert password_change.json()["error"]["code"] == "demo_read_only"


async def test_demo_login_requires_configured_password_even_if_viewer_exists(
    database: Database,
) -> None:
    await _create_user(database, "admin@example.com", "admin")
    await _create_user(database, "demo-viewer@modelbench.local", "viewer")
    app = build_app(database)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        status = await client.get("/api/v1/auth/status")
        assert status.json()["demo_available"] is False
        opened = await client.post("/api/v1/auth/demo")
        assert opened.status_code == 503
        assert opened.json()["error"]["code"] == "demo_unavailable"
        assert "mb_session" not in opened.headers.get("set-cookie", "")


async def test_demo_login_refuses_misconfigured_demo_account(
    database: Database,
) -> None:
    await _create_user(database, "admin@example.com", "admin")
    await _create_user(database, "demo-viewer@modelbench.local", "admin")
    app = build_app(database, demo_viewer_password=DEMO_PASSWORD)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        status = await client.get("/api/v1/auth/status")
        assert status.json()["demo_available"] is False
        opened = await client.post("/api/v1/auth/demo")
        assert opened.status_code == 503
        assert opened.json()["error"]["code"] == "demo_misconfigured"
        assert "mb_session" not in opened.headers.get("set-cookie", "")


async def test_seed_demo_viewer_is_idempotent_and_creates_viewer(
    database: Database,
) -> None:
    settings = local_settings(demo_viewer_password=DEMO_PASSWORD)
    # No users yet: seeding is skipped so first-run admin setup is not blocked.
    await service.seed_demo_viewer(database, settings)
    async with database.session() as session:
        assert await service.get_user_count(session) == 0

    await _create_user(database, "admin@example.com", "admin")
    await service.seed_demo_viewer(database, settings)
    await service.seed_demo_viewer(database, settings)
    async with database.session() as session:
        users = (
            await session.scalars(select(User).where(User.email == "demo-viewer@modelbench.local"))
        ).all()
        assert len(users) == 1
        assert users[0].role == "viewer"
        assert users[0].is_active is True
        assert users[0].name == "Demo Viewer"


async def test_off_mode_me_returns_synthetic_admin() -> None:
    settings = Settings(
        _env_file=None,
        environment=Environment.TESTING,
        database_url="postgresql+asyncpg://localhost:5432/modelbench",
        log_level="CRITICAL",
        api_auth_token=None,
        auth_mode="off",
    )
    database = Database("sqlite+aiosqlite://")
    await database.create_all()
    try:
        app = create_app(settings, database=database)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            me = await client.get("/api/v1/auth/me")
            assert me.status_code == 200
            payload = me.json()
            assert payload["user"]["id"] == "local-dev"
            assert payload["user"]["email"] == "dev@local"
            assert payload["role"] == "admin"
            assert payload["permissions"] == ["*"]
            assert payload["auth_method"] == "off"
            status = await client.get("/api/v1/auth/status")
            assert status.json() == {
                "setup_required": False,
                "auth_mode": "off",
                "demo_available": False,
            }
    finally:
        await database.drop_all()
        await database.dispose()


async def test_change_password_endpoint(local_client: httpx.AsyncClient) -> None:
    await _setup_admin(local_client)
    changed = await local_client.post(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": "another-strong-password"},
        headers=ORIGIN,
    )
    assert changed.status_code == 200
    wrong_current = await local_client.post(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": "third-strong-password"},
        headers=ORIGIN,
    )
    assert wrong_current.status_code == 401
    await local_client.post("/api/v1/auth/logout", json={}, headers=ORIGIN)
    assert (await _login(local_client, "admin@example.com")).status_code == 401
    assert (
        await _login(local_client, "admin@example.com", "another-strong-password")
    ).status_code == 200
