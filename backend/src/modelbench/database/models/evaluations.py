"""Evaluator configuration and persisted evaluation result models."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modelbench.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class EvaluatorConfig(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persisted overrides for a built-in evaluator definition."""

    __tablename__ = "evaluator_configs"
    __table_args__ = (UniqueConstraint("key", name="uq_evaluator_configs_key"),)

    key: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    engine_type: Mapped[str] = mapped_column(String(24), default="deterministic", nullable=False)
    version: Mapped[str] = mapped_column(String(24), default="v1.0", nullable=False)
    threshold: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    threshold_operator: Mapped[str] = mapped_column(String(8), default="gte", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    scoring_method: Mapped[str] = mapped_column(
        String(80),
        default="Normalized score",
        nullable=False,
    )
    judge_model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    calibration_dataset: Mapped[str | None] = mapped_column(String(160), nullable=True)
    instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)


class Evaluation(UUIDPrimaryKeyMixin, Base):
    """One evaluator result attached to a single execution."""

    __tablename__ = "evaluations"
    __table_args__ = (
        UniqueConstraint(
            "execution_id",
            "evaluator_key",
            name="uq_evaluations_execution_id_evaluator_key",
        ),
    )

    execution_id: Mapped[str] = mapped_column(
        ForeignKey("executions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    experiment_id: Mapped[str] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    test_case_id: Mapped[str] = mapped_column(
        ForeignKey("test_cases.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    evaluator_key: Mapped[str] = mapped_column(String(64), nullable=False)
    evaluator_name: Mapped[str] = mapped_column(String(120), nullable=False)
    engine_type: Mapped[str] = mapped_column(String(24), default="deterministic", nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="general", nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    verdict: Mapped[str] = mapped_column(String(16), default="pass", nullable=False)
    label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    execution: Mapped[Any] = relationship("Execution", back_populates="evaluations")
    experiment: Mapped[Any] = relationship("Experiment", back_populates="evaluations")
