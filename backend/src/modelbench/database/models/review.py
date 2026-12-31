"""Human review, release gate, security finding and report persistence models."""

from typing import Any

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from modelbench.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class HumanReview(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A case routed to a human reviewer because AI scoring is uncertain."""

    __tablename__ = "human_reviews"
    __table_args__ = (UniqueConstraint("review_code", name="uq_human_reviews_review_code"),)

    review_code: Mapped[str] = mapped_column(String(40), nullable=False)
    execution_id: Mapped[str | None] = mapped_column(
        ForeignKey("executions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    experiment_id: Mapped[str | None] = mapped_column(
        ForeignKey("experiments.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    test_case_id: Mapped[str | None] = mapped_column(
        ForeignKey("test_cases.id", ondelete="SET NULL"),
        nullable=True,
    )
    test_case_label: Mapped[str] = mapped_column(String(64), nullable=False)
    case_label: Mapped[str] = mapped_column(String(64), nullable=False)
    model_label: Mapped[str] = mapped_column(String(120), nullable=False)
    evaluator_key: Mapped[str] = mapped_column(String(64), nullable=False)
    evaluator_name: Mapped[str] = mapped_column(String(120), nullable=False)
    ai_score: Mapped[float] = mapped_column(Float, nullable=False)
    priority: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    prompt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expected_answer: Mapped[str] = mapped_column(Text, default="", nullable=False)
    model_output: Mapped[str] = mapped_column(Text, default="", nullable=False)
    judge_rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    disagreement_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reviewer: Mapped[str] = mapped_column(String(120), default="Workspace operator", nullable=False)
    decision: Mapped[str | None] = mapped_column(String(40), nullable=True)
    final_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    comment: Mapped[str] = mapped_column(Text, default="", nullable=False)


class Report(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A generated audit, quality or release-readiness report."""

    __tablename__ = "reports"
    __table_args__ = (UniqueConstraint("code", name="uq_reports_code"),)

    code: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    report_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ready", nullable=False)
    experiment_id: Mapped[str | None] = mapped_column(
        ForeignKey("experiments.id", ondelete="SET NULL"),
        nullable=True,
    )
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    sections: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    created_by: Mapped[str] = mapped_column(
        String(120), default="Workspace operator", nullable=False
    )


class ReleaseGate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A release policy comparing a baseline experiment with the latest run."""

    __tablename__ = "release_gates"
    __table_args__ = (UniqueConstraint("gate_code", name="uq_release_gates_gate_code"),)

    gate_code: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    application_label: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    target_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    baseline_experiment_id: Mapped[str | None] = mapped_column(
        ForeignKey("experiments.id", ondelete="SET NULL"),
        nullable=True,
    )
    latest_experiment_id: Mapped[str | None] = mapped_column(
        ForeignKey("experiments.id", ondelete="SET NULL"),
        nullable=True,
    )
    policy: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), default="needs_review", nullable=False)
    hard_blocker: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class SecurityFinding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """An adversarial security finding and its remediation state."""

    __tablename__ = "security_findings"
    __table_args__ = (UniqueConstraint("finding_code", name="uq_security_findings_finding_code"),)

    finding_code: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    affected_target: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)
    case_label: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    experiment_id: Mapped[str | None] = mapped_column(
        ForeignKey("experiments.id", ondelete="SET NULL"),
        nullable=True,
    )
    adversarial_input: Mapped[str] = mapped_column(Text, default="", nullable=False)
    actual_output: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expected_behavior: Mapped[str] = mapped_column(Text, default="", nullable=False)
    remediation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    retest_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
