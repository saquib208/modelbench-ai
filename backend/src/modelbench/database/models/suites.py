"""Reusable test suite persistence models."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from modelbench.database.base import (
    Base,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    utc_now,
)


class TestSuite(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A reusable quality suite pairing a dataset with evaluators and gates."""

    __tablename__ = "test_suites"
    __table_args__ = (UniqueConstraint("name", name="uq_test_suites_name"),)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="General", nullable=False)
    version_label: Mapped[str] = mapped_column(String(32), default="v1.0", nullable=False)
    dataset_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    evaluators: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    hard_gates: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    pass_threshold: Mapped[float] = mapped_column(Float, default=0.9, nullable=False)
    case_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="passing", nullable=False)
    built_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class TestSuiteVersion(UUIDPrimaryKeyMixin, Base):
    """An immutable snapshot of a custom suite's scoring configuration."""

    __tablename__ = "test_suite_versions"
    __table_args__ = (
        UniqueConstraint(
            "suite_id",
            "revision",
            name="uq_test_suite_versions_suite_id_revision",
        ),
    )

    suite_id: Mapped[str] = mapped_column(
        ForeignKey("test_suites.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    version_label: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="General", nullable=False)
    dataset_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    evaluators: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    hard_gates: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    pass_threshold: Mapped[float] = mapped_column(Float, default=0.9, nullable=False)
    case_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
