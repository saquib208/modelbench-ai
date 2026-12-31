import httpx
from fastapi import FastAPI

from modelbench import __version__


async def test_health_returns_http_200(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health")

    assert response.status_code == 200


async def test_health_response_contains_expected_fields(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health")

    assert response.json() == {
        "status": "healthy",
        "application": "ModelBench AI",
        "version": "0.1.0",
    }


async def test_ready_returns_http_200(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/ready")

    assert response.status_code == 200


async def test_ready_reports_application_and_database_readiness(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/api/v1/ready")

    assert response.json() == {
        "status": "ready",
        "application": "ModelBench AI",
        "version": "0.1.0",
        "checks": {"application": "ok", "database": "ok", "migrations": "ok"},
    }


async def test_ready_returns_503_when_database_is_unavailable(
    app: FastAPI,
    client: httpx.AsyncClient,
) -> None:
    class _UnavailableDatabase:
        async def check_schema(self) -> None:
            raise ConnectionError("database down")

    app.state.database = _UnavailableDatabase()

    response = await client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "application": "ModelBench AI",
        "version": "0.1.0",
        "checks": {"application": "ok", "database": "unavailable_or_unmigrated"},
    }


async def test_application_metadata_is_correct(app: FastAPI, client: httpx.AsyncClient) -> None:
    assert app.title == "ModelBench AI"
    assert app.version == __version__ == "0.1.0"
    assert app.docs_url == "/docs"

    response = await client.get("/openapi.json")
    openapi_schema = response.json()
    assert "/api/v1/health" in openapi_schema["paths"]
    assert "/api/v1/ready" in openapi_schema["paths"]
