"""Full platform schema: integrations, suites, evaluations, reviews, reports and workflows.

Revision ID: 0002_full_platform
Revises: 0001_initial_schema
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_full_platform"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add columns and tables required by the full ModelBench platform."""

    op.add_column(
        "datasets",
        sa.Column("category", sa.String(length=64), nullable=False, server_default="General"),
    )
    op.add_column(
        "datasets",
        sa.Column("owner", sa.String(length=120), nullable=False, server_default="Workspace"),
    )
    op.add_column(
        "datasets",
        sa.Column("tags", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
    )
    op.add_column(
        "dataset_versions",
        sa.Column("version_label", sa.String(length=32), nullable=False, server_default="v1.0"),
    )
    op.add_column(
        "dataset_versions",
        sa.Column("change_summary", sa.String(length=255), nullable=False, server_default=""),
    )
    op.add_column("experiments", sa.Column("code", sa.String(length=40), nullable=True))
    op.add_column(
        "experiments",
        sa.Column("summary", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
    )
    op.create_index(op.f("ix_experiments_code"), "experiments", ["code"], unique=True)

    op.create_table(
        "applications",
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("integration_type", sa.String(length=40), nullable=False),
        sa.Column("framework", sa.String(length=80), nullable=False),
        sa.Column("framework_version", sa.String(length=40), nullable=False),
        sa.Column("base_url", sa.String(length=500), nullable=False),
        sa.Column("auth_type", sa.String(length=40), nullable=False),
        sa.Column("credential_env_var", sa.String(length=160), nullable=True),
        sa.Column("mapping", sa.JSON(), nullable=False),
        sa.Column("health_check_path", sa.String(length=200), nullable=False),
        sa.Column("probe_interval", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("status_message", sa.String(length=300), nullable=True),
        sa.Column("last_latency_ms", sa.Float(), nullable=True),
        sa.Column("last_checked_at", sa.String(length=40), nullable=True),
        sa.Column("last_experiment_id", sa.String(length=36), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_applications")),
        sa.UniqueConstraint("name", name="uq_applications_name"),
    )
    op.create_table(
        "trace_records",
        sa.Column("application_id", sa.String(length=36), nullable=False),
        sa.Column("trace_code", sa.String(length=64), nullable=False),
        sa.Column("input", sa.JSON(), nullable=True),
        sa.Column("output", sa.JSON(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("events", sa.JSON(), nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_trace_records")),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["applications.id"],
            name=op.f("fk_trace_records_application_id_applications"),
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        op.f("ix_trace_records_application_id"),
        "trace_records",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_trace_records_trace_code"),
        "trace_records",
        ["trace_code"],
        unique=False,
    )

    op.create_table(
        "test_suites",
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("version_label", sa.String(length=32), nullable=False),
        sa.Column("dataset_version_id", sa.String(length=36), nullable=True),
        sa.Column("evaluators", sa.JSON(), nullable=False),
        sa.Column("hard_gates", sa.JSON(), nullable=False),
        sa.Column("pass_threshold", sa.Float(), nullable=False),
        sa.Column("case_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("built_in", sa.Boolean(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_test_suites")),
        sa.UniqueConstraint("name", name="uq_test_suites_name"),
        sa.ForeignKeyConstraint(
            ["dataset_version_id"],
            ["dataset_versions.id"],
            name=op.f("fk_test_suites_dataset_version_id_dataset_versions"),
            ondelete="SET NULL",
        ),
    )
    op.create_index(
        op.f("ix_test_suites_dataset_version_id"),
        "test_suites",
        ["dataset_version_id"],
        unique=False,
    )

    op.create_table(
        "evaluator_configs",
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("engine_type", sa.String(length=24), nullable=False),
        sa.Column("version", sa.String(length=24), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=False),
        sa.Column("threshold_operator", sa.String(length=8), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("scoring_method", sa.String(length=80), nullable=False),
        sa.Column("judge_model", sa.String(length=120), nullable=True),
        sa.Column("calibration_dataset", sa.String(length=160), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evaluator_configs")),
        sa.UniqueConstraint("key", name="uq_evaluator_configs_key"),
    )

    op.create_table(
        "evaluations",
        sa.Column("execution_id", sa.String(length=36), nullable=False),
        sa.Column("experiment_id", sa.String(length=36), nullable=False),
        sa.Column("test_case_id", sa.String(length=36), nullable=False),
        sa.Column("evaluator_key", sa.String(length=64), nullable=False),
        sa.Column("evaluator_name", sa.String(length=120), nullable=False),
        sa.Column("engine_type", sa.String(length=24), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=True),
        sa.Column("verdict", sa.String(length=16), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evaluations")),
        sa.ForeignKeyConstraint(
            ["execution_id"],
            ["executions.id"],
            name=op.f("fk_evaluations_execution_id_executions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["experiment_id"],
            ["experiments.id"],
            name=op.f("fk_evaluations_experiment_id_experiments"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["test_case_id"],
            ["test_cases.id"],
            name=op.f("fk_evaluations_test_case_id_test_cases"),
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "execution_id",
            "evaluator_key",
            name="uq_evaluations_execution_id_evaluator_key",
        ),
    )
    op.create_index(
        op.f("ix_evaluations_execution_id"),
        "evaluations",
        ["execution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_evaluations_experiment_id"),
        "evaluations",
        ["experiment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_evaluations_test_case_id"),
        "evaluations",
        ["test_case_id"],
        unique=False,
    )

    op.create_table(
        "human_reviews",
        sa.Column("review_code", sa.String(length=40), nullable=False),
        sa.Column("execution_id", sa.String(length=36), nullable=True),
        sa.Column("experiment_id", sa.String(length=36), nullable=True),
        sa.Column("test_case_id", sa.String(length=36), nullable=True),
        sa.Column("test_case_label", sa.String(length=64), nullable=False),
        sa.Column("case_label", sa.String(length=64), nullable=False),
        sa.Column("model_label", sa.String(length=120), nullable=False),
        sa.Column("evaluator_key", sa.String(length=64), nullable=False),
        sa.Column("evaluator_name", sa.String(length=120), nullable=False),
        sa.Column("ai_score", sa.Float(), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("expected_answer", sa.Text(), nullable=False),
        sa.Column("model_output", sa.Text(), nullable=False),
        sa.Column("judge_rationale", sa.Text(), nullable=False),
        sa.Column("disagreement_note", sa.Text(), nullable=False),
        sa.Column("reviewer", sa.String(length=120), nullable=False),
        sa.Column("decision", sa.String(length=40), nullable=True),
        sa.Column("final_score", sa.Float(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_human_reviews")),
        sa.UniqueConstraint("review_code", name="uq_human_reviews_review_code"),
        sa.ForeignKeyConstraint(
            ["execution_id"],
            ["executions.id"],
            name=op.f("fk_human_reviews_execution_id_executions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["experiment_id"],
            ["experiments.id"],
            name=op.f("fk_human_reviews_experiment_id_experiments"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["test_case_id"],
            ["test_cases.id"],
            name=op.f("fk_human_reviews_test_case_id_test_cases"),
            ondelete="SET NULL",
        ),
    )
    op.create_index(
        op.f("ix_human_reviews_execution_id"),
        "human_reviews",
        ["execution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_human_reviews_experiment_id"),
        "human_reviews",
        ["experiment_id"],
        unique=False,
    )

    op.create_table(
        "reports",
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("report_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("experiment_id", sa.String(length=36), nullable=True),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("sections", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.String(length=120), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reports")),
        sa.UniqueConstraint("code", name="uq_reports_code"),
        sa.ForeignKeyConstraint(
            ["experiment_id"],
            ["experiments.id"],
            name=op.f("fk_reports_experiment_id_experiments"),
            ondelete="SET NULL",
        ),
    )
    op.create_table(
        "release_gates",
        sa.Column("gate_code", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("application_label", sa.String(length=160), nullable=False),
        sa.Column("target_id", sa.String(length=36), nullable=True),
        sa.Column("baseline_experiment_id", sa.String(length=36), nullable=True),
        sa.Column("latest_experiment_id", sa.String(length=36), nullable=True),
        sa.Column("policy", sa.JSON(), nullable=False),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("hard_blocker", sa.Boolean(), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_release_gates")),
        sa.UniqueConstraint("gate_code", name="uq_release_gates_gate_code"),
        sa.ForeignKeyConstraint(
            ["baseline_experiment_id"],
            ["experiments.id"],
            name=op.f("fk_release_gates_baseline_experiment_id_experiments"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["latest_experiment_id"],
            ["experiments.id"],
            name=op.f("fk_release_gates_latest_experiment_id_experiments"),
            ondelete="SET NULL",
        ),
    )
    op.create_table(
        "security_findings",
        sa.Column("finding_code", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("affected_target", sa.String(length=160), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("case_label", sa.String(length=64), nullable=False),
        sa.Column("experiment_id", sa.String(length=36), nullable=True),
        sa.Column("adversarial_input", sa.Text(), nullable=False),
        sa.Column("actual_output", sa.Text(), nullable=False),
        sa.Column("expected_behavior", sa.Text(), nullable=False),
        sa.Column("remediation", sa.Text(), nullable=False),
        sa.Column("retest_count", sa.Integer(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_security_findings")),
        sa.UniqueConstraint("finding_code", name="uq_security_findings_finding_code"),
        sa.ForeignKeyConstraint(
            ["experiment_id"],
            ["experiments.id"],
            name=op.f("fk_security_findings_experiment_id_experiments"),
            ondelete="SET NULL",
        ),
    )

    op.create_table(
        "workspace_settings",
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_workspace_settings")),
    )
    op.create_table(
        "api_keys",
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("prefix", sa.String(length=24), nullable=False),
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scope", sa.String(length=80), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_api_keys")),
        sa.UniqueConstraint("key_hash", name="uq_api_keys_key_hash"),
    )
    op.create_table(
        "audit_logs",
        sa.Column("actor", sa.String(length=120), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("target_type", sa.String(length=48), nullable=True),
        sa.Column("target_id", sa.String(length=64), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_table(
        "workflow_runs",
        sa.Column("experiment_id", sa.String(length=36), nullable=True),
        sa.Column("workflow_name", sa.String(length=80), nullable=False),
        sa.Column("thread_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("state", sa.JSON(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workflow_runs")),
        sa.ForeignKeyConstraint(
            ["experiment_id"],
            ["experiments.id"],
            name=op.f("fk_workflow_runs_experiment_id_experiments"),
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        op.f("ix_workflow_runs_experiment_id"),
        "workflow_runs",
        ["experiment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_workflow_runs_thread_id"),
        "workflow_runs",
        ["thread_id"],
        unique=False,
    )
    op.create_table(
        "workflow_events",
        sa.Column("workflow_run_id", sa.String(length=36), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("node", sa.String(length=80), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workflow_events")),
        sa.ForeignKeyConstraint(
            ["workflow_run_id"],
            ["workflow_runs.id"],
            name=op.f("fk_workflow_events_workflow_run_id_workflow_runs"),
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        op.f("ix_workflow_events_workflow_run_id"),
        "workflow_events",
        ["workflow_run_id"],
        unique=False,
    )


def downgrade() -> None:
    """Remove full platform tables and added columns."""

    op.drop_index(op.f("ix_workflow_events_workflow_run_id"), table_name="workflow_events")
    op.drop_table("workflow_events")
    op.drop_index(op.f("ix_workflow_runs_thread_id"), table_name="workflow_runs")
    op.drop_index(op.f("ix_workflow_runs_experiment_id"), table_name="workflow_runs")
    op.drop_table("workflow_runs")
    op.drop_table("audit_logs")
    op.drop_table("api_keys")
    op.drop_table("workspace_settings")
    op.drop_table("security_findings")
    op.drop_table("release_gates")
    op.drop_table("reports")
    op.drop_index(op.f("ix_human_reviews_experiment_id"), table_name="human_reviews")
    op.drop_index(op.f("ix_human_reviews_execution_id"), table_name="human_reviews")
    op.drop_table("human_reviews")
    op.drop_index(op.f("ix_evaluations_test_case_id"), table_name="evaluations")
    op.drop_index(op.f("ix_evaluations_experiment_id"), table_name="evaluations")
    op.drop_index(op.f("ix_evaluations_execution_id"), table_name="evaluations")
    op.drop_table("evaluations")
    op.drop_table("evaluator_configs")
    op.drop_index(op.f("ix_test_suites_dataset_version_id"), table_name="test_suites")
    op.drop_table("test_suites")
    op.drop_index(op.f("ix_trace_records_trace_code"), table_name="trace_records")
    op.drop_index(op.f("ix_trace_records_application_id"), table_name="trace_records")
    op.drop_table("trace_records")
    op.drop_table("applications")

    op.drop_index(op.f("ix_experiments_code"), table_name="experiments")
    with op.batch_alter_table("experiments") as batch_op:
        batch_op.drop_column("summary")
        batch_op.drop_column("code")
    with op.batch_alter_table("dataset_versions") as batch_op:
        batch_op.drop_column("change_summary")
        batch_op.drop_column("version_label")
    with op.batch_alter_table("datasets") as batch_op:
        batch_op.drop_column("tags")
        batch_op.drop_column("owner")
        batch_op.drop_column("category")
