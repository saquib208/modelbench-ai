import os

import pytest
from pydantic import ValidationError

from modelbench.config import Environment, Settings, get_settings


@pytest.fixture(autouse=True)
def clean_modelbench_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(os.environ):
        if name.startswith("MODELBENCH_"):
            monkeypatch.delenv(name, raising=False)


def test_settings_defaults() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_name == "ModelBench AI"
    assert settings.app_version == "0.1.0"
    assert settings.environment is Environment.DEVELOPMENT
    assert settings.api_prefix == "/api/v1"
    assert settings.database_url == "postgresql+asyncpg://localhost:5432/modelbench"
    assert settings.log_level == "INFO"
    assert settings.log_json is True
    assert settings.cors_origins == []
    assert settings.cors_allow_credentials is False


def test_settings_are_loaded_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODELBENCH_APP_NAME", "Custom Bench")
    monkeypatch.setenv("MODELBENCH_APP_VERSION", "1.2.3")
    monkeypatch.setenv("MODELBENCH_ENVIRONMENT", "production")
    monkeypatch.setenv("MODELBENCH_API_PREFIX", "api/v2/")
    monkeypatch.setenv(
        "MODELBENCH_DATABASE_URL",
        "postgresql+asyncpg://bench:secret@db.example.com:5432/bench",
    )
    monkeypatch.setenv("MODELBENCH_LOG_LEVEL", "debug")
    monkeypatch.setenv("MODELBENCH_LOG_JSON", "false")
    monkeypatch.setenv(
        "MODELBENCH_CORS_ORIGINS",
        '["https://app.example.com/", " http://localhost:3000 "]',
    )
    monkeypatch.setenv("MODELBENCH_CORS_ALLOW_CREDENTIALS", "true")

    settings = Settings(_env_file=None)

    assert settings.app_name == "Custom Bench"
    assert settings.app_version == "1.2.3"
    assert settings.environment is Environment.PRODUCTION
    assert settings.api_prefix == "/api/v2"
    assert settings.database_url == "postgresql+asyncpg://bench:secret@db.example.com:5432/bench"
    assert settings.log_level == "DEBUG"
    assert settings.log_json is False
    assert settings.cors_origins == ["https://app.example.com", "http://localhost:3000"]
    assert settings.cors_allow_credentials is True


@pytest.mark.parametrize("api_prefix", ["", "/", "//api"])
def test_invalid_api_prefix_is_rejected(api_prefix: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, api_prefix=api_prefix)


@pytest.mark.parametrize(
    "database_url",
    [
        "sqlite+aiosqlite:///tmp/modelbench.db",
        "mysql+pymysql://localhost/modelbench",
        "not-a-database-url",
    ],
)
def test_non_postgresql_database_url_is_rejected(database_url: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=database_url)


def test_plain_postgresql_database_url_is_accepted() -> None:
    database_url = "postgresql://bench@localhost:5432/bench"

    settings = Settings(_env_file=None, database_url=database_url)

    assert settings.database_url == database_url


@pytest.mark.parametrize("log_level", ["verbose", 123])
def test_invalid_log_level_is_rejected(log_level: object) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, log_level=log_level)


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "not-an-origin",
        "ftp://example.com",
        "https://example.com/path",
        "https://user:password@example.com",
        "http://localhost:notaport",
    ],
)
def test_invalid_cors_origin_is_rejected(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins=[origin])


def test_cors_origin_with_explicit_port_is_accepted() -> None:
    settings = Settings(_env_file=None, cors_origins=["https://example.com:8443"])

    assert settings.cors_origins == ["https://example.com:8443"]


def test_get_settings_is_cached() -> None:
    get_settings.cache_clear()
    try:
        first = get_settings()
        second = get_settings()
    finally:
        get_settings.cache_clear()

    assert first is second
