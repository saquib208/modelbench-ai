import json

import httpx
import pytest

from modelbench.config import Settings
from modelbench.main import create_app


async def test_response_includes_generated_request_id(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health")

    request_id = response.headers["x-request-id"]
    assert len(request_id) == 32
    int(request_id, 16)


async def test_valid_request_id_is_echoed(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"X-Request-ID": "req-123"})

    assert response.headers["x-request-id"] == "req-123"


async def test_invalid_request_id_is_replaced(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"X-Request-ID": "invalid id"})

    assert response.headers["x-request-id"] != "invalid id"
    assert len(response.headers["x-request-id"]) == 32


async def test_request_completion_is_logged_with_context(
    capsys: pytest.CaptureFixture[str], test_settings: Settings
) -> None:
    app = create_app(test_settings.model_copy(update={"log_level": "INFO"}))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as async_client:
        response = await async_client.get("/api/v1/health", headers={"X-Request-ID": "req-logged"})

    assert response.status_code == 200
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]
    record = next(item for item in records if item["event"] == "request.completed")
    assert record["request_id"] == "req-logged"
    assert record["method"] == "GET"
    assert record["path"] == "/api/v1/health"
    assert record["status_code"] == 200
    assert isinstance(record["duration_ms"], int | float)


async def test_cors_allows_configured_origin(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})

    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


async def test_cors_does_not_allow_unconfigured_origin(client: httpx.AsyncClient) -> None:
    response = await client.get(
        "/api/v1/health", headers={"Origin": "https://untrusted.example.com"}
    )

    assert "access-control-allow-origin" not in response.headers


async def test_cors_credentials_can_be_enabled(test_settings: Settings) -> None:
    app = create_app(test_settings.model_copy(update={"cors_allow_credentials": True}))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as async_client:
        response = await async_client.get(
            "/api/v1/health", headers={"Origin": "http://localhost:3000"}
        )

    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert response.headers["access-control-allow-credentials"] == "true"
