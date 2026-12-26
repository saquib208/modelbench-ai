from typing import NoReturn

import httpx
from fastapi import FastAPI, HTTPException

from modelbench.core.exceptions import AppError


async def test_unknown_route_returns_structured_404(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "not_found",
            "message": "Not Found",
            "details": None,
        }
    }


async def test_application_error_returns_consistent_response(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    @app.get("/api/v1/_test/app-error", response_model=None)
    async def raise_app_error() -> NoReturn:
        raise AppError(
            "Benchmark not found.",
            code="benchmark_not_found",
            status_code=404,
            details={"benchmark_id": "bench-1"},
        )

    response = await client.get("/api/v1/_test/app-error")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "benchmark_not_found",
            "message": "Benchmark not found.",
            "details": {"benchmark_id": "bench-1"},
        }
    }


async def test_server_application_error_returns_consistent_response(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    @app.get("/api/v1/_test/server-error", response_model=None)
    async def raise_server_error() -> NoReturn:
        raise AppError("Processing failed.", code="processing_failed", status_code=500)

    response = await client.get("/api/v1/_test/server-error")

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "processing_failed",
            "message": "Processing failed.",
            "details": None,
        }
    }


async def test_http_exception_preserves_message_and_headers(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    @app.get("/api/v1/_test/http-error", response_model=None)
    async def raise_http_error() -> NoReturn:
        raise HTTPException(
            status_code=409,
            detail="Experiment is already running.",
            headers={"X-Conflict": "true"},
        )

    response = await client.get("/api/v1/_test/http-error")

    assert response.status_code == 409
    assert response.headers["x-conflict"] == "true"
    assert response.json() == {
        "error": {
            "code": "conflict",
            "message": "Experiment is already running.",
            "details": None,
        }
    }


async def test_http_exception_with_structured_detail_uses_fallback_message(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    @app.get("/api/v1/_test/unmapped-http-error", response_model=None)
    async def raise_unmapped_http_error() -> NoReturn:
        raise HTTPException(status_code=599, detail={"reason": "upstream"})

    response = await client.get("/api/v1/_test/unmapped-http-error")

    assert response.status_code == 599
    assert response.json() == {
        "error": {
            "code": "http_error",
            "message": "Request failed.",
            "details": {"reason": "upstream"},
        }
    }


async def test_validation_error_returns_structured_response_without_echoing_input(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    @app.get("/api/v1/_test/validate")
    async def validate(count: int) -> dict[str, int]:
        return {"count": count}

    response = await client.get("/api/v1/_test/validate", params={"count": "sensitive-value"})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["message"] == "Request validation failed."
    assert body["error"]["details"] == [
        {
            "type": "int_parsing",
            "loc": ["query", "count"],
            "msg": body["error"]["details"][0]["msg"],
        }
    ]
    assert "sensitive-value" not in response.text


async def test_unexpected_error_returns_500_without_leaking_details(app: FastAPI) -> None:
    @app.get("/api/v1/_test/unhandled", response_model=None)
    async def raise_unhandled_error() -> NoReturn:
        raise RuntimeError("sensitive internal details")

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as async_client:
        response = await async_client.get("/api/v1/_test/unhandled")

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "internal_server_error",
            "message": "An unexpected error occurred.",
            "details": None,
        }
    }
    assert "sensitive internal details" not in response.text
