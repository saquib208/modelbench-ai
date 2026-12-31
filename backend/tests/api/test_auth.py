import httpx
import pytest
from fastapi import FastAPI

from modelbench.config import Environment, Settings
from modelbench.database.connection import Database
from modelbench.main import create_app

TOKEN = "test-token-" + "x" * 40


def _production_settings() -> Settings:
    return Settings(
        _env_file=None,
        environment=Environment.PRODUCTION,
        database_url="postgresql+asyncpg://localhost:5432/modelbench",
        log_level="CRITICAL",
        api_auth_token=TOKEN,
        rate_limit_per_minute=0,
    )


@pytest.fixture
async def prod_app(database: Database) -> FastAPI:
    return create_app(_production_settings(), database=database)


async def test_health_and_ready_are_public_in_production(prod_app: FastAPI) -> None:
    transport = httpx.ASGITransport(app=prod_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.get("/api/v1/health")).status_code == 200
        assert (await client.get("/api/v1/ready")).status_code == 200


async def test_api_requires_token_in_production(prod_app: FastAPI) -> None:
    transport = httpx.ASGITransport(app=prod_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        missing = await client.get("/api/v1/models")
        invalid = await client.get(
            "/api/v1/models", headers={"Authorization": "Bearer wrong-token"}
        )
        valid = await client.get("/api/v1/models", headers={"Authorization": f"Bearer {TOKEN}"})
    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "authentication_required"
    assert invalid.status_code == 401
    assert invalid.json()["error"]["code"] == "invalid_credentials"
    assert valid.status_code == 200


async def test_security_headers_are_added(prod_app: FastAPI) -> None:
    transport = httpx.ASGITransport(app=prod_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"


async def test_production_docs_are_disabled(prod_app: FastAPI) -> None:
    assert prod_app.docs_url is None
    assert prod_app.openapi_url is None


async def test_rate_limit_blocks_excess_requests(database: Database) -> None:
    settings = _production_settings().model_copy(update={"rate_limit_per_minute": 2})
    app = create_app(settings, database=database)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.get("/api/v1/models", headers={"Authorization": f"Bearer {TOKEN}"})
        second = await client.get("/api/v1/models", headers={"Authorization": f"Bearer {TOKEN}"})
        third = await client.get("/api/v1/models", headers={"Authorization": f"Bearer {TOKEN}"})
    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429
    assert third.json()["error"]["code"] == "rate_limited"


PROXY_SECRET = "proxy-secret-" + "p" * 32


async def test_rate_limit_uses_verified_proxy_client_ip(database: Database) -> None:
    settings = _production_settings().model_copy(
        update={
            "rate_limit_per_minute": 1,
            "proxy_shared_secret": PROXY_SECRET,
        }
    )
    app = create_app(settings, database=database)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.get(
            "/api/v1/health",
            headers={
                "X-ModelBench-Client-IP": "203.0.113.10",
                "X-ModelBench-Proxy-Token": PROXY_SECRET,
            },
        )
        second = await client.get(
            "/api/v1/health",
            headers={
                "X-ModelBench-Client-IP": "203.0.113.11",
                "X-ModelBench-Proxy-Token": PROXY_SECRET,
            },
        )
        blocked = await client.get(
            "/api/v1/health",
            headers={
                "X-ModelBench-Client-IP": "203.0.113.10",
                "X-ModelBench-Proxy-Token": PROXY_SECRET,
            },
        )
    assert first.status_code == 200
    assert second.status_code == 200
    assert blocked.status_code == 429


async def test_rate_limit_ignores_unverified_proxy_headers(database: Database) -> None:
    settings = _production_settings().model_copy(
        update={
            "rate_limit_per_minute": 1,
            "proxy_shared_secret": PROXY_SECRET,
        }
    )
    app = create_app(settings, database=database)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.get(
            "/api/v1/health",
            headers={
                "X-ModelBench-Client-IP": "203.0.113.10",
                "X-ModelBench-Proxy-Token": "wrong-secret",
            },
        )
        second = await client.get(
            "/api/v1/health",
            headers={
                "X-ModelBench-Client-IP": "203.0.113.11",
                "X-ModelBench-Proxy-Token": "wrong-secret",
            },
        )
    assert first.status_code == 200
    assert second.status_code == 429
