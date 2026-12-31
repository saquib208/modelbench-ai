"""Integration tests for Alembic migrations."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from modelbench.database.models import Base

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_VERSION_TABLE = "alembic_version"


def _run_alembic(*args: str, cwd: Path = BACKEND_ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", *args],
        cwd=cwd,
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )


def _table_columns(connection: sqlite3.Connection, table: str) -> set[str]:
    rows = connection.execute(f'PRAGMA table_info("{table}")').fetchall()
    return {str(row[1]) for row in rows}


def test_migration_upgrade_matches_orm_metadata(tmp_path: Path) -> None:
    database_file = tmp_path / "migration.db"
    result = _run_alembic(
        "-x",
        f"url=sqlite+aiosqlite:///{database_file}",
        "upgrade",
        "head",
    )

    assert result.returncode == 0, result.stderr

    connection = sqlite3.connect(database_file)
    try:
        table_names = {
            str(row[0])
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        for table_name in (
            "models",
            "datasets",
            "dataset_versions",
            "test_cases",
            "experiments",
            "experiment_targets",
            "executions",
            "applications",
            "trace_records",
            "test_suites",
            "test_suite_versions",
            "evaluator_configs",
            "evaluations",
            "human_reviews",
            "reports",
            "release_gates",
            "security_findings",
            "workspace_settings",
            "api_keys",
            "audit_logs",
            "workflow_runs",
            "workflow_events",
            "users",
            "user_sessions",
            "access_requests",
            "password_reset_tokens",
        ):
            assert table_name in table_names
        assert ALEMBIC_VERSION_TABLE in table_names

        for table in Base.metadata.sorted_tables:
            assert table.name in table_names
            migrated_columns = _table_columns(connection, table.name)
            assert migrated_columns == {column.name for column in table.columns}
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
        assert version == ("0005_access_requests",)
    finally:
        connection.close()


def test_migration_downgrade_removes_core_tables(tmp_path: Path) -> None:
    database_file = tmp_path / "downgrade.db"
    upgrade = _run_alembic(
        "-x",
        f"url=sqlite+aiosqlite:///{database_file}",
        "upgrade",
        "head",
    )
    assert upgrade.returncode == 0, upgrade.stderr

    downgrade = _run_alembic(
        "-x",
        f"url=sqlite+aiosqlite:///{database_file}",
        "downgrade",
        "base",
    )

    assert downgrade.returncode == 0, downgrade.stderr
    connection = sqlite3.connect(database_file)
    try:
        table_names = {
            str(row[0])
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert "models" not in table_names
        assert "executions" not in table_names
        assert ALEMBIC_VERSION_TABLE in table_names
    finally:
        connection.close()


def test_postgresql_offline_sql_generation() -> None:
    result = _run_alembic(
        "-x",
        "url=postgresql+asyncpg://bench:secret@localhost:5432/modelbench",
        "upgrade",
        "head",
        "--sql",
    )

    assert result.returncode == 0, result.stderr
    sql = result.stdout
    assert "CREATE TABLE models" in sql
    assert "CREATE TABLE executions" in sql
    assert "JSON" in sql
    assert "CREATE INDEX ix_executions_experiment_id" in sql
    assert "0001_initial_schema" in sql
    assert "0002_full_platform" in sql
    assert "CREATE TABLE applications" in sql
    assert "CREATE TABLE evaluations" in sql
    assert "CREATE TABLE workflow_runs" in sql


def test_local_auth_migration_rewrites_legacy_scopes(tmp_path: Path) -> None:
    database_file = tmp_path / "local_auth.db"
    url = f"sqlite+aiosqlite:///{database_file}"
    upgrade = _run_alembic("-x", f"url={url}", "upgrade", "0003_suite_versions")
    assert upgrade.returncode == 0, upgrade.stderr

    connection = sqlite3.connect(database_file)
    try:
        connection.execute(
            "INSERT INTO api_keys (id, name, prefix, key_hash, scope, created_at) "
            "VALUES ('k1', 'CI', 'mbk_123456', ?, 'CI/CD', '2026-01-01')",
            ("a" * 64,),
        )
        connection.execute(
            "INSERT INTO api_keys (id, name, prefix, key_hash, scope, created_at) "
            "VALUES ('k2', 'Legacy', 'mbk_654321', ?, 'Workspace', '2026-01-01')",
            ("b" * 64,),
        )
        connection.execute(
            "INSERT INTO api_keys (id, name, prefix, key_hash, scope, created_at) "
            "VALUES ('k3', 'Read', 'mbk_111111', ?, 'Read Only', '2026-01-01')",
            ("c" * 64,),
        )
        connection.commit()
    finally:
        connection.close()

    upgrade = _run_alembic("-x", f"url={url}", "upgrade", "0004_local_auth")
    assert upgrade.returncode == 0, upgrade.stderr

    connection = sqlite3.connect(database_file)
    try:
        rows = dict(
            connection.execute("SELECT id, scope || ':' || is_legacy FROM api_keys").fetchall()
        )
        tables = {
            str(row[0])
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
    finally:
        connection.close()

    assert rows == {
        "k1": "qa_engineer:1",
        "k2": "admin:1",
        "k3": "viewer:1",
    }
    assert {"users", "user_sessions"} <= tables

    downgrade = _run_alembic("-x", f"url={url}", "downgrade", "0003_suite_versions")
    assert downgrade.returncode == 0, downgrade.stderr
    connection = sqlite3.connect(database_file)
    try:
        tables = {
            str(row[0])
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        columns = _table_columns(connection, "api_keys")
    finally:
        connection.close()
    assert "users" not in tables
    assert "user_sessions" not in tables
    assert "access_requests" not in tables
    assert "password_reset_tokens" not in tables
    assert "is_legacy" not in columns


def test_alembic_uses_modelbench_database_url_environment(tmp_path: Path) -> None:
    database_file = tmp_path / "env.db"
    environment = dict(os.environ)
    environment["MODELBENCH_DATABASE_URL"] = f"sqlite+aiosqlite:///{database_file}"

    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_ROOT,
        env=environment,
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, result.stderr
    assert database_file.exists()
