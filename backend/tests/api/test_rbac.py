from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute

from modelbench.auth import service
from modelbench.config import Environment, Settings
from modelbench.database.connection import Database
from modelbench.main import create_app

PUBLIC_PATHS = {
    "/api/v1/health",
    "/api/v1/ready",
    "/api/v1/auth/status",
    "/api/v1/auth/login",
    "/api/v1/auth/setup",
    "/api/v1/auth/demo",
    "/api/v1/auth/me",
    "/api/v1/auth/logout",
    "/api/v1/auth/password",
    "/api/v1/auth/password-setup",
    "/api/v1/access-requests/submit",
}
ORIGIN = {"Origin": "http://test"}
PASSWORD = "a-strong-password"


def _has_permission_dependency(route: APIRoute) -> bool:
    return any(
        getattr(dep.call, "required_permission", None) for dep in route.dependant.dependencies
    )


def test_every_protected_route_requires_a_permission(app: FastAPI) -> None:
    missing = []
    for route in app.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/api/v1"):
            continue
        if route.path in PUBLIC_PATHS:
            continue
        if not _has_permission_dependency(route):
            missing.append((sorted(route.methods), route.path))
    assert missing == []


def _local_settings() -> Settings:
    return Settings(
        _env_file=None,
        environment=Environment.PRODUCTION,
        database_url="postgresql+asyncpg://localhost:5432/modelbench",
        log_level="CRITICAL",
        api_auth_token="s" * 48,
        auth_mode="local",
        rate_limit_per_minute=0,
        cors_origins=["http://test"],
        cookie_secure=False,
    )


@asynccontextmanager
async def _login_as(
    app: FastAPI, database: Database, email: str, role: str
) -> AsyncIterator[httpx.AsyncClient]:
    async with database.session() as session:
        await service.create_user(
            session,
            email=email,
            name=email.split("@")[0],
            role=role,
            password=PASSWORD,
        )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
        )
        assert response.status_code == 200, response.text
        yield client


@pytest.fixture
def rbac_app(database: Database) -> FastAPI:
    return create_app(_local_settings(), database=database)


async def test_viewer_permissions(rbac_app: FastAPI, database: Database) -> None:
    async with _login_as(rbac_app, database, "viewer-rbac@example.com", "viewer") as client:
        assert (await client.get("/api/v1/datasets")).status_code == 200
        assert (
            await client.post("/api/v1/datasets", json={"name": "Nope"}, headers=ORIGIN)
        ).status_code == 403
        assert (await client.get("/api/v1/settings")).status_code == 403
        assert (await client.get("/api/v1/workspace/summary")).status_code == 200
        assert (
            await client.post("/api/v1/experiments", json={"name": "Nope"}, headers=ORIGIN)
        ).status_code == 403
        denied = await client.post(
            "/api/v1/red-team/packs/redteam-security-breach/import",
            json={},
            headers=ORIGIN,
        )
        assert denied.status_code == 403
        assert denied.json()["error"]["code"] == "permission_denied"


async def test_qa_engineer_permissions(rbac_app: FastAPI, database: Database) -> None:
    async with _login_as(rbac_app, database, "qa-rbac@example.com", "qa_engineer") as client:
        created = await client.post("/api/v1/datasets", json={"name": "QA dataset"}, headers=ORIGIN)
        assert created.status_code == 201, created.text
        assert (await client.get("/api/v1/evaluators")).status_code == 200
        model_attempt = await client.post("/api/v1/models", json={}, headers=ORIGIN)
        assert model_attempt.status_code not in {401, 403}
        assert (await client.get("/api/v1/users")).status_code == 403


async def test_security_reviewer_permissions(rbac_app: FastAPI, database: Database) -> None:
    async with _login_as(
        rbac_app, database, "security-rbac@example.com", "security_reviewer"
    ) as client:
        imported = await client.post(
            "/api/v1/red-team/packs/redteam-security-breach/import",
            json={},
            headers=ORIGIN,
        )
        assert imported.status_code == 201, imported.text
        patch_attempt = await client.patch(
            "/api/v1/security-findings/missing-id",
            json={"status": "resolved"},
            headers=ORIGIN,
        )
        assert patch_attempt.status_code not in {401, 403}
        assert (await client.get("/api/v1/settings")).status_code == 403


async def test_admin_permissions(rbac_app: FastAPI, database: Database) -> None:
    async with _login_as(rbac_app, database, "admin-rbac@example.com", "admin") as client:
        assert (await client.get("/api/v1/settings")).status_code == 200
        assert (await client.get("/api/v1/api-keys")).status_code == 200
        assert (await client.get("/api/v1/audit-logs")).status_code == 200
        assert (await client.get("/api/v1/users")).status_code == 200


async def test_api_key_scope_permissions(rbac_app: FastAPI, database: Database) -> None:
    async with _login_as(rbac_app, database, "admin-key@example.com", "admin") as admin:
        created = await admin.post(
            "/api/v1/api-keys",
            json={"name": "viewer-scope", "scope": "viewer"},
            headers=ORIGIN,
        )
        assert created.status_code == 201
        secret = created.json()["secret"]

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=rbac_app), base_url="http://test"
    ) as key_client:
        headers = {"Authorization": f"Bearer {secret}"}
        assert (await key_client.get("/api/v1/datasets", headers=headers)).status_code == 200
        denied = await key_client.post(
            "/api/v1/datasets",
            json={"name": "Denied"},
            headers={**headers, **ORIGIN},
        )
        assert denied.status_code == 403


async def test_audit_actor_uses_signed_in_user(rbac_app: FastAPI, database: Database) -> None:
    async with _login_as(
        rbac_app, database, "security-audit@example.com", "security_reviewer"
    ) as reviewer:
        created = await reviewer.post(
            "/api/v1/security-findings",
            json={
                "category": "prompt_injection",
                "severity": "high",
                "title": "Audit finding",
                "affected_target": "GPT",
            },
            headers=ORIGIN,
        )
        assert created.status_code == 201, created.text

    async with _login_as(rbac_app, database, "admin-audit@example.com", "admin") as admin:
        logs = await admin.get("/api/v1/audit-logs", params={"action": "security_finding.created"})
        assert logs.status_code == 200
        matching = [row for row in logs.json() if row["action"] == "security_finding.created"]
        assert matching
        assert matching[-1]["actor"] == "security-audit@example.com"
