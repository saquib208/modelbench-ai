"""Application configuration loaded from environment variables."""

from enum import StrEnum
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from modelbench import __version__

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Environment(StrEnum):
    """Supported deployment environments."""

    DEVELOPMENT = "development"
    TESTING = "testing"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """Centralized application settings.

    Values are read from environment variables prefixed with ``MODELBENCH_``
    and, when present, from a local ``.env`` file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="MODELBENCH_",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = "ModelBench AI"
    app_version: str = __version__
    environment: Environment = Environment.DEVELOPMENT
    api_prefix: str = "/api/v1"
    database_url: str = "postgresql+asyncpg://localhost:5432/modelbench"
    log_level: LogLevel = "INFO"
    log_json: bool = True
    cors_origins: list[str] = Field(default_factory=list)
    cors_allow_credentials: bool = False
    allowed_endpoint_hosts: list[str] = Field(default_factory=list)
    allow_private_endpoints: bool = False
    max_import_bytes: int = 2_000_000
    default_timeout_seconds: float = 30.0
    provider_max_retries: int = 2
    provider_retry_delay_seconds: float = 0.05
    api_auth_token: str | None = None
    proxy_shared_secret: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "MODELBENCH_PROXY_SHARED_SECRET",
            "PROXY_SHARED_SECRET",
        ),
    )
    require_auth: bool = False
    expose_docs: bool = True
    rate_limit_per_minute: int = Field(default=120, ge=0, le=10000)
    auth_mode: Literal["off", "local"] | None = None
    session_idle_hours: int = Field(default=12, ge=1, le=168)
    session_absolute_days: int = Field(default=7, ge=1, le=90)
    cookie_secure: bool | None = None
    bootstrap_admin_email: str | None = None
    bootstrap_admin_password: str | None = None
    demo_viewer_email: str = Field(
        default="demo-viewer@modelbench.local",
        validation_alias=AliasChoices(
            "MODELBENCH_DEMO_VIEWER_EMAIL",
            "DEMO_VIEWER_EMAIL",
        ),
    )
    demo_viewer_password: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "MODELBENCH_DEMO_VIEWER_PASSWORD",
            "DEMO_VIEWER_PASSWORD",
        ),
    )

    # Access-request review, Slack notifications and password-setting emails.
    public_app_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "MODELBENCH_PUBLIC_APP_URL",
            "PUBLIC_APP_URL",
        ),
    )
    slack_access_request_webhook_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "MODELBENCH_SLACK_ACCESS_REQUEST_WEBHOOK_URL",
            "SLACK_ACCESS_REQUEST_WEBHOOK_URL",
        ),
    )
    resend_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "MODELBENCH_RESEND_API_KEY",
            "RESEND_API_KEY",
        ),
    )
    access_request_from_email: str = Field(
        default="ModelBench AI <no-reply@modelbench.local>",
        validation_alias=AliasChoices(
            "MODELBENCH_ACCESS_REQUEST_FROM_EMAIL",
            "MODELBENCH_DEFAULT_FROM_EMAIL",
            "DEFAULT_FROM_EMAIL",
        ),
    )
    password_reset_expiry_hours: int = Field(default=24, ge=1, le=168)
    email_timeout_seconds: int = Field(default=10, ge=1, le=60)

    @staticmethod
    def _validate_shared_secret(value: str | None, field_name: str) -> str | None:
        """Reject placeholder or trivially short shared secrets."""

        if value is None:
            return None
        secret = value.strip()
        if not secret:
            return None
        placeholder_prefixes = (
            "change-me",
            "changeme",
            "replace-me",
            "replace-with",
            "your-",
            "example",
            "placeholder",
        )
        if len(secret) < 32 or secret.lower().startswith(placeholder_prefixes):
            raise ValueError(f"{field_name} must be a random secret of at least 32 characters.")
        return secret

    @field_validator("api_auth_token")
    @classmethod
    def validate_api_auth_token(cls, value: str | None) -> str | None:
        """Reject placeholder or trivially short API auth tokens."""

        return cls._validate_shared_secret(value, "api_auth_token")

    @field_validator("proxy_shared_secret")
    @classmethod
    def validate_proxy_shared_secret(cls, value: str | None) -> str | None:
        """Reject placeholder or trivially short browser-proxy secrets."""

        return cls._validate_shared_secret(value, "proxy_shared_secret")

    @model_validator(mode="after")
    def require_token_in_production(self) -> "Settings":
        if self.environment is Environment.PRODUCTION and not self.api_auth_token:
            raise ValueError(
                "MODELBENCH_API_AUTH_TOKEN is required when MODELBENCH_ENVIRONMENT=production"
            )
        if self.environment is Environment.PRODUCTION:
            if self.auth_mode == "off":
                raise ValueError(
                    "MODELBENCH_AUTH_MODE=off is not allowed when MODELBENCH_ENVIRONMENT=production"
                )
            if self.auth_mode is None:
                self.auth_mode = "local"
        elif self.auth_mode is None:
            self.auth_mode = "off"
        if self.cookie_secure is None:
            self.cookie_secure = self.environment is Environment.PRODUCTION
        if bool(self.bootstrap_admin_email) != bool(self.bootstrap_admin_password):
            raise ValueError(
                "MODELBENCH_ADMIN_EMAIL and MODELBENCH_ADMIN_PASSWORD must be set together"
            )
        if self.bootstrap_admin_password is not None and len(self.bootstrap_admin_password) < 12:
            raise ValueError("MODELBENCH_ADMIN_PASSWORD must be at least 12 characters when set")
        self.demo_viewer_email = self.demo_viewer_email.strip().lower()
        if not self.demo_viewer_email:
            self.demo_viewer_email = "demo-viewer@modelbench.local"
        if self.demo_viewer_password is not None:
            self.demo_viewer_password = self.demo_viewer_password.strip() or None
        if self.demo_viewer_password is not None and len(self.demo_viewer_password) < 12:
            raise ValueError(
                "MODELBENCH_DEMO_VIEWER_PASSWORD must be at least 12 characters when set"
            )
        if (
            self.bootstrap_admin_email is not None
            and self.demo_viewer_email == self.bootstrap_admin_email.strip().lower()
        ):
            raise ValueError("MODELBENCH_DEMO_VIEWER_EMAIL must differ from MODELBENCH_ADMIN_EMAIL")
        return self

    @field_validator("api_prefix")
    @classmethod
    def normalize_api_prefix(cls, value: str) -> str:
        """Ensure the API prefix begins with one slash and has no trailing slash."""

        prefix = value.strip()
        if not prefix:
            raise ValueError("api_prefix must contain a path segment, for example '/api/v1'")
        if not prefix.startswith("/"):
            prefix = f"/{prefix}"
        prefix = prefix.rstrip("/")
        if not prefix or prefix.startswith("//"):
            raise ValueError("api_prefix must be a single path prefix, for example '/api/v1'")
        return prefix

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        """Validate the PostgreSQL URL and normalize asyncpg TLS query options.

        Hosted providers such as Neon hand out ``postgresql://...?sslmode=require``
        URLs. The async engine needs the asyncpg driver and asyncpg expects
        ``ssl=require`` instead of libpq's ``sslmode``/``channel_binding``.
        """

        try:
            url = make_url(value)
        except ArgumentError as exc:
            raise ValueError("database_url must be a valid SQLAlchemy database URL") from exc
        if url.get_backend_name() != "postgresql":
            raise ValueError("database_url must use a PostgreSQL backend")
        if url.drivername in {"postgresql", "postgres"}:
            url = url.set(drivername="postgresql+asyncpg")
        if url.drivername == "postgresql+asyncpg":
            query = dict(url.query)
            sslmode = query.pop("sslmode", None)
            if sslmode is not None and "ssl" not in query:
                query["ssl"] = sslmode
            query.pop("channel_binding", None)
            url = url.set(query=query)
        return url.render_as_string(hide_password=False)

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        """Allow log levels to be supplied in any letter case."""

        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: list[str]) -> list[str]:
        """Accept only explicit HTTP(S) origins without paths or credentials."""

        normalized: list[str] = []
        for raw_origin in value:
            origin = raw_origin.strip().rstrip("/")
            parsed = urlsplit(origin)
            try:
                _ = parsed.port
            except ValueError as exc:
                raise ValueError(f"Invalid CORS origin {raw_origin!r}: invalid port") from exc
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError(
                    f"Invalid CORS origin {raw_origin!r}. "
                    "Use an origin such as 'https://app.example.com'."
                )
            normalized.append(origin)
        return normalized


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached application settings."""

    return Settings()
