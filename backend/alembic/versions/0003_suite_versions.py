"""Add immutable test suite version snapshots.

Revision ID: 0003_suite_versions
Revises: 0002_full_platform
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_suite_versions"
down_revision: str | Sequence[str] | None = "0002_full_platform"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the immutable test suite version history table."""

    op.create_table(
        "test_suite_versions",
        sa.Column("suite_id", sa.String(length=36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("version_label", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("dataset_version_id", sa.String(length=36), nullable=True),
        sa.Column("evaluators", sa.JSON(), nullable=False),
        sa.Column("hard_gates", sa.JSON(), nullable=False),
        sa.Column("pass_threshold", sa.Float(), nullable=False),
        sa.Column("case_count", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_test_suite_versions")),
        sa.ForeignKeyConstraint(
            ["dataset_version_id"],
            ["dataset_versions.id"],
            name=op.f("fk_test_suite_versions_dataset_version_id_dataset_versions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["suite_id"],
            ["test_suites.id"],
            name=op.f("fk_test_suite_versions_suite_id_test_suites"),
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "suite_id",
            "revision",
            name="uq_test_suite_versions_suite_id_revision",
        ),
    )
    op.create_index(
        op.f("ix_test_suite_versions_suite_id"),
        "test_suite_versions",
        ["suite_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop the test suite version history table."""

    op.drop_index(op.f("ix_test_suite_versions_suite_id"), table_name="test_suite_versions")
    op.drop_table("test_suite_versions")
