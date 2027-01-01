"""Add indexes for common list and filter queries.

Revision ID: 0006_perf_indexes
Revises: 0005_access_requests
Create Date: 2027-01-01
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006_perf_indexes"
down_revision: str | Sequence[str] | None = "0005_access_requests"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create non-unique indexes used by common read paths."""

    op.create_index("ix_models_provider_type", "models", ["provider_type"], unique=False)
    op.create_index("ix_models_connection_status", "models", ["connection_status"], unique=False)

    op.create_index("ix_experiments_status", "experiments", ["status"], unique=False)
    op.create_index("ix_experiments_created_at", "experiments", ["created_at"], unique=False)

    op.create_index("ix_executions_status", "executions", ["status"], unique=False)
    op.create_index(
        "ix_executions_experiment_id_status",
        "executions",
        ["experiment_id", "status"],
        unique=False,
    )

    op.create_index("ix_human_reviews_status", "human_reviews", ["status"], unique=False)

    op.create_index("ix_reports_experiment_id", "reports", ["experiment_id"], unique=False)

    op.create_index(
        "ix_security_findings_experiment_id", "security_findings", ["experiment_id"], unique=False
    )
    op.create_index("ix_security_findings_status", "security_findings", ["status"], unique=False)

    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"], unique=False)

    op.create_index(
        "ix_release_gates_latest_experiment_id",
        "release_gates",
        ["latest_experiment_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop performance indexes."""

    op.drop_index("ix_release_gates_latest_experiment_id", table_name="release_gates")
    op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    op.drop_index("ix_security_findings_status", table_name="security_findings")
    op.drop_index("ix_security_findings_experiment_id", table_name="security_findings")
    op.drop_index("ix_reports_experiment_id", table_name="reports")
    op.drop_index("ix_human_reviews_status", table_name="human_reviews")
    op.drop_index("ix_executions_experiment_id_status", table_name="executions")
    op.drop_index("ix_executions_status", table_name="executions")
    op.drop_index("ix_experiments_created_at", table_name="experiments")
    op.drop_index("ix_experiments_status", table_name="experiments")
    op.drop_index("ix_models_connection_status", table_name="models")
    op.drop_index("ix_models_provider_type", table_name="models")
