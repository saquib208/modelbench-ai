"""Application configuration loaded from environment variables."""

from enum import StrEnum
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator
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
        """Validate the database URL and require a PostgreSQL backend."""

        try:
            url = make_url(value)
        except ArgumentError as exc:
            raise ValueError("database_url must be a valid SQLAlchemy database URL") from exc
        if url.get_backend_name() != "postgresql":
            raise ValueError("database_url must use a PostgreSQL backend")
        return value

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
