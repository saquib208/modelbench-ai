"""Application integration and external trace persistence models."""

from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modelbench.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ApplicationIntegration(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """An external AI application connected for evaluation and observability.

    Raw secrets are never stored. ``credential_env_var`` names an environment
    variable or secret-manager reference resolved at call time.
    """

    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("name", name="uq_applications_name"),)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    integration_type: Mapped[str] = mapped_column(String(40), nullable=False)
    framework: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    framework_version: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    base_url: Mapped[str] = mapped_column(String(500), nullable=False)
    auth_type: Mapped[str] = mapped_column(String(40), default="none", nullable=False)
    credential_env_var: Mapped[str | None] = mapped_column(String(160), nullable=True)
    mapping: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    health_check_path: Mapped[str] = mapped_column(String(200), default="/health", nullable=False)
    probe_interval: Mapped[str] = mapped_column(String(40), default="Every 60s", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="unknown", nullable=False)
    status_message: Mapped[str | None] = mapped_column(String(300), nullable=True)
    last_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_checked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    last_experiment_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    options: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    traces: Mapped[list["TraceRecord"]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
    )


class TraceRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A redacted trace ingested from the Python SDK or CI integration."""

    __tablename__ = "trace_records"

    application_id: Mapped[str] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    trace_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    input: Mapped[Any] = mapped_column(JSON, nullable=True)
    output: Mapped[Any] = mapped_column(JSON, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSON,
        default=dict,
        nullable=False,
    )
    events: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)

    application: Mapped[ApplicationIntegration] = relationship(back_populates="traces")
