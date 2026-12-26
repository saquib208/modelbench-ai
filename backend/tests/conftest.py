from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI

from modelbench.config import Environment, Settings
from modelbench.database.connection import Database
from modelbench.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_name="ModelBench AI",
        app_version="0.1.0",
        environment=Environment.TESTING,
        api_prefix="/api/v1",
        database_url="postgresql+asyncpg://localhost:5432/modelbench",
        log_level="CRITICAL",
        log_json=True,
        cors_origins=["http://localhost:3000"],
        cors_allow_credentials=False,
    )


@pytest.fixture
async def database() -> AsyncIterator[Database]:
    """Isolated in-memory SQLite database for repository and API tests."""

    test_database = Database("sqlite+aiosqlite://")
    await test_database.create_all()
    try:
        yield test_database
    finally:
        await test_database.drop_all()
        await test_database.dispose()


@pytest.fixture
def app(test_settings: Settings, database: Database) -> FastAPI:
    return create_app(test_settings, database=database)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client
