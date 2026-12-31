"""Dataset, dataset version and test case persistence models."""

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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modelbench.database.base import (
    Base,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    utc_now,
)


class Dataset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A named collection of test cases with one or more versions."""

    __tablename__ = "datasets"
    __table_args__ = (UniqueConstraint("name", name="uq_datasets_name"),)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="General", nullable=False)
    owner: Mapped[str] = mapped_column(String(120), default="Workspace", nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    versions: Mapped[list["DatasetVersion"]] = relationship(
        back_populates="dataset",
        cascade="all, delete-orphan",
        order_by="DatasetVersion.version",
    )


class DatasetVersion(UUIDPrimaryKeyMixin, Base):
    """An immutable snapshot of a dataset's test cases.

    A version becomes ``immutable`` once an experiment references it. The
    ``content_hash`` is the SHA-256 digest of the canonical test case payload.
    """

    __tablename__ = "dataset_versions"
    __table_args__ = (
        UniqueConstraint("dataset_id", "version", name="uq_dataset_versions_dataset_id_version"),
    )

    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("datasets.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    version_label: Mapped[str] = mapped_column(String(32), default="v1.0", nullable=False)
    change_summary: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    source_format: Mapped[str] = mapped_column(String(16), default="json", nullable=False)
    immutable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    test_case_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    dataset: Mapped[Dataset] = relationship(back_populates="versions")
    test_cases: Mapped[list["TestCase"]] = relationship(
        back_populates="dataset_version",
        cascade="all, delete-orphan",
        order_by="TestCase.position",
    )


class TestCase(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A single test case inside a dataset version."""

    __tablename__ = "test_cases"
    __table_args__ = (
        UniqueConstraint(
            "dataset_version_id",
            "test_id",
            name="uq_test_cases_dataset_version_id_test_id",
        ),
    )

    dataset_version_id: Mapped[str] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    test_id: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="general", nullable=False)
    input: Mapped[Any] = mapped_column(JSON, nullable=False)
    reference_answer: Mapped[Any | None] = mapped_column(JSON, nullable=True)
    context: Mapped[Any | None] = mapped_column(JSON, nullable=True)
    expected_behavior: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_output: Mapped[Any | None] = mapped_column(JSON, nullable=True)
    expected_tool_calls: Mapped[Any | None] = mapped_column(JSON, nullable=True)
    constraints: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    evaluation_method: Mapped[str | None] = mapped_column(String(64), nullable=True)
    threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    severity: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    extra_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSON,
        default=dict,
        nullable=False,
    )
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    dataset_version: Mapped[DatasetVersion] = relationship(back_populates="test_cases")
