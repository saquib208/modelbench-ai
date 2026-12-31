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
    monkeypatch.setenv("MODELBENCH_API_AUTH_TOKEN", "a" * 48)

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
    assert settings.api_auth_token == "a" * 48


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


def test_plain_postgresql_database_url_is_normalized_to_asyncpg() -> None:
    database_url = "postgresql://bench@localhost:5432/bench"

    settings = Settings(_env_file=None, database_url=database_url)

    assert settings.database_url == "postgresql+asyncpg://bench@localhost:5432/bench"


def test_neon_style_ssl_query_is_normalized_for_asyncpg() -> None:
    database_url = (
        "postgresql://bench:secret@ep-test.us-east-2.aws.neon.tech/bench"
        "?sslmode=require&channel_binding=require"
    )

    settings = Settings(_env_file=None, database_url=database_url)

    assert "postgresql+asyncpg://" in settings.database_url
    assert "ssl=require" in settings.database_url
    assert "sslmode=" not in settings.database_url
    assert "channel_binding=" not in settings.database_url


def test_proxy_shared_secret_is_loaded_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODELBENCH_PROXY_SHARED_SECRET", "p" * 40)
    settings = Settings(_env_file=None)
    assert settings.proxy_shared_secret == "p" * 40


def test_short_proxy_shared_secret_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, proxy_shared_secret="too-short")


@pytest.mark.parametrize(
    "placeholder",
    [
        "change-me-" + "x" * 40,
        "replace-with-" + "x" * 40,
    ],
)
def test_placeholder_proxy_shared_secret_is_rejected(placeholder: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, proxy_shared_secret=placeholder)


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


def test_production_requires_api_auth_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODELBENCH_ENVIRONMENT", "production")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_short_auth_token_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, api_auth_token="short")


@pytest.mark.parametrize(
    "placeholder",
    [
        "change-me-to-a-long-random-secret",
        "replace-with-a-64-char-random-hex-token",
        "your-long-random-secret-here-1234567890",
    ],
)
def test_placeholder_auth_token_is_rejected(placeholder: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, api_auth_token=placeholder)


def test_production_defaults_to_local_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODELBENCH_ENVIRONMENT", "production")
    monkeypatch.setenv("MODELBENCH_API_AUTH_TOKEN", "a" * 48)
    settings = Settings(_env_file=None)
    assert settings.auth_mode == "local"
    assert settings.cookie_secure is True


def test_production_rejects_auth_mode_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODELBENCH_ENVIRONMENT", "production")
    monkeypatch.setenv("MODELBENCH_API_AUTH_TOKEN", "a" * 48)
    monkeypatch.setenv("MODELBENCH_AUTH_MODE", "off")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_development_defaults_to_auth_mode_off() -> None:
    settings = Settings(_env_file=None)
    assert settings.auth_mode == "off"
    assert settings.cookie_secure is False


def test_demo_viewer_settings_are_loaded_from_aliases(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEMO_VIEWER_EMAIL", "Demo-Viewer@Example.com")
    monkeypatch.setenv("DEMO_VIEWER_PASSWORD", "a-strong-demo-password")
    settings = Settings(_env_file=None)
    assert settings.demo_viewer_email == "demo-viewer@example.com"
    assert settings.demo_viewer_password == "a-strong-demo-password"


def test_short_demo_viewer_password_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, demo_viewer_password="too-short")


def test_demo_viewer_email_must_differ_from_bootstrap_admin() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            bootstrap_admin_email="admin@example.com",
            bootstrap_admin_password="a-strong-password",
            demo_viewer_email="ADMIN@example.com",
            demo_viewer_password="a-strong-demo-password",
        )


def test_access_request_notification_settings_are_loaded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "MODELBENCH_SLACK_ACCESS_REQUEST_WEBHOOK_URL",
        "https://hooks.slack.test/services/abc",
    )
    monkeypatch.setenv("MODELBENCH_RESEND_API_KEY", "re_test_key")
    monkeypatch.setenv("MODELBENCH_PUBLIC_APP_URL", "https://bench.example.com/")
    monkeypatch.setenv(
        "MODELBENCH_ACCESS_REQUEST_FROM_EMAIL", "ModelBench AI <no-reply@bench.example.com>"
    )

    settings = Settings(_env_file=None)

    assert settings.slack_access_request_webhook_url == "https://hooks.slack.test/services/abc"
    assert settings.resend_api_key == "re_test_key"
    assert settings.public_app_url == "https://bench.example.com/"
    assert settings.access_request_from_email == "ModelBench AI <no-reply@bench.example.com>"
    assert settings.password_reset_expiry_hours == 24


def test_qualityhub_style_notification_env_aliases_are_supported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SLACK_ACCESS_REQUEST_WEBHOOK_URL", "https://hooks.slack.test/services/abc")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")
    monkeypatch.setenv("DEFAULT_FROM_EMAIL", "ModelBench AI <noreply@example.com>")
    monkeypatch.setenv("PUBLIC_APP_URL", "https://bench.example.com")

    settings = Settings(_env_file=None)

    assert settings.slack_access_request_webhook_url == "https://hooks.slack.test/services/abc"
    assert settings.resend_api_key == "re_test_key"
    assert settings.access_request_from_email == "ModelBench AI <noreply@example.com>"
    assert settings.public_app_url == "https://bench.example.com"


def test_bootstrap_admin_requires_email_and_password() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, bootstrap_admin_email="admin@example.com")
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            bootstrap_admin_email="admin@example.com",
            bootstrap_admin_password="short",
        )
