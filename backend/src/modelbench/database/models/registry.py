"""Registered model target persistence model."""

from typing import Any

from sqlalchemy import JSON, Boolean, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from modelbench.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ModelRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A model target registered with a provider type and connection config.

    Secrets are never stored: only the name of the environment variable that
    holds the credential is persisted in ``credential_env_var``.
    """

    __tablename__ = "models"
    __table_args__ = (UniqueConstraint("name", name="uq_models_name"),)

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(200), nullable=False)
    base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    credential_env_var: Mapped[str | None] = mapped_column(String(128), nullable=True)
    options: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    connection_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_connection_test: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
