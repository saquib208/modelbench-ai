"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from modelbench.api.router import api_router
from modelbench.api.v1.health import router as health_router
from modelbench.auth.service import seed_bootstrap_admin, seed_demo_viewer
from modelbench.config import Settings, get_settings
from modelbench.core.exceptions import (
    AppError,
    app_error_handler,
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from modelbench.core.logging import configure_logging
from modelbench.core.middleware import (
    RateLimitMiddleware,
    RequestLoggingMiddleware,
    SecurityHeadersMiddleware,
)
from modelbench.database.connection import Database
from modelbench.providers.schemas import ProviderError


async def provider_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    error = exc if isinstance(exc, ProviderError) else None
    if error is None:
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "Unexpected error.",
                    "details": None,
                }
            },
        )
    return JSONResponse(
        status_code=422,
        content={"error": {"code": error.code, "message": error.message, "details": error.details}},
    )


DESCRIPTION = "AI quality engineering, evaluation, benchmarking, and observability platform."


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Seed optional auth accounts and release database resources."""

    database: Database = app.state.database
    await seed_bootstrap_admin(database, app.state.settings)
    await seed_demo_viewer(database, app.state.settings)
    try:
        yield
    finally:
        await database.dispose()


def create_app(
    settings: Settings | None = None,
    *,
    database: Database | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application.

    ``database`` can be supplied by tests to use an isolated SQLite database;
    production uses a PostgreSQL ``Database`` built from ``settings.database_url``.
    """

    resolved_settings = settings if settings is not None else get_settings()
    configure_logging(
        log_level=resolved_settings.log_level,
        json_logs=resolved_settings.log_json,
    )
    expose_docs = (
        resolved_settings.expose_docs and resolved_settings.environment.value != "production"
    )
    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        description=DESCRIPTION,
        docs_url="/docs" if expose_docs else None,
        redoc_url="/redoc" if expose_docs else None,
        openapi_url="/openapi.json" if expose_docs else None,
        lifespan=_lifespan,
    )
    app.state.settings = resolved_settings
    app.state.database = (
        database if database is not None else Database(resolved_settings.database_url)
    )
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    if resolved_settings.environment.value == "production":
        app.add_middleware(
            RateLimitMiddleware,
            limit_per_minute=resolved_settings.rate_limit_per_minute,
            proxy_shared_secret=resolved_settings.proxy_shared_secret,
        )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=resolved_settings.cors_allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router, prefix=resolved_settings.api_prefix)
    # Root aliases for platform health probes (Render, uptime monitors, load balancers).
    app.include_router(health_router)
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(ProviderError, provider_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
    return app


app = create_app()
