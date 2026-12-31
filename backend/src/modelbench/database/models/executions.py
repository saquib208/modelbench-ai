"""Experiment, target and execution persistence models."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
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


class Experiment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A benchmark experiment definition and its lifecycle state.

    ``config`` stores the complete resolved run configuration (generation
    parameters, concurrency, retries, evaluator selection) so results remain
    reproducible from the stored snapshot.
    """

    __tablename__ = "experiments"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str | None] = mapped_column(String(40), unique=True, index=True, nullable=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    experiment_type: Mapped[str] = mapped_column(String(64), default="benchmark", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="created", nullable=False)
    dataset_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    baseline_experiment_id: Mapped[str | None] = mapped_column(
        ForeignKey("experiments.id", ondelete="SET NULL"),
        nullable=True,
    )
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    targets: Mapped[list["ExperimentTarget"]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
    )
    executions: Mapped[list["Execution"]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
    )
    evaluations: Mapped[list[Any]] = relationship(
        "Evaluation",
        back_populates="experiment",
        cascade="all, delete-orphan",
    )


class ExperimentTarget(UUIDPrimaryKeyMixin, Base):
    """A model or application selected as an experiment target."""

    __tablename__ = "experiment_targets"
    __table_args__ = (
        UniqueConstraint(
            "experiment_id",
            "target_type",
            "target_id",
            name="uq_experiment_targets_experiment_id_target_type_target_id",
        ),
    )

    experiment_id: Mapped[str] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    target_type: Mapped[str] = mapped_column(String(32), default="model", nullable=False)
    target_id: Mapped[str] = mapped_column(String(36), nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    experiment: Mapped[Experiment] = relationship(back_populates="targets")
    executions: Mapped[list["Execution"]] = relationship(
        back_populates="target",
        cascade="all, delete-orphan",
    )


class Execution(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One test case execution against one target.

    The unique constraint prevents duplicate result rows when a run is retried
    or replayed for the same experiment, target, test case and repetition.
    """

    __tablename__ = "executions"
    __table_args__ = (
        UniqueConstraint(
            "experiment_id",
            "target_id",
            "test_case_id",
            "run_index",
            name="uq_executions_experiment_id_target_id_test_case_id_run_index",
        ),
    )

    experiment_id: Mapped[str] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    target_id: Mapped[str] = mapped_column(
        ForeignKey("experiment_targets.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    test_case_id: Mapped[str] = mapped_column(
        ForeignKey("test_cases.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    run_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    request: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    response: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[float | None] = mapped_column(Float, nullable=True)

    experiment: Mapped[Experiment] = relationship(back_populates="executions")
    target: Mapped[ExperimentTarget] = relationship(back_populates="executions")
    evaluations: Mapped[list[Any]] = relationship(
        "Evaluation",
        back_populates="execution",
        cascade="all, delete-orphan",
    )
