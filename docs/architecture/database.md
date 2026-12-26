# Database Foundation

## Scope

The database layer provides PostgreSQL connectivity, SQLAlchemy 2.0 async ORM
models, Alembic migrations and a repository base. It currently defines the
tables needed by the next development steps (model registry, datasets,
experiments, executions). Domain services and API routers are added in their own
steps; this layer does not contain business logic.

PostgreSQL is the production database (`postgresql+asyncpg://`). Integration
tests run the same repositories and migrations against SQLite (`aiosqlite`) so
the test suite needs no database server; PostgreSQL-specific migration output is
also generated offline with Alembic and verified against a real PostgreSQL
instance during development.

## Layout

```text
backend/
├── alembic.ini
├── alembic/
│   ├── env.py                     # Async migration environment (env / -x url / Settings)
│   ├── script.py.mako
│   └── versions/
│       └── 0001_initial_schema.py # models, datasets, dataset_versions, test_cases, experiments, experiment_targets, executions
└── src/modelbench/database/
    ├── base.py                    # Base, naming convention, UUID + timestamp mixins
    ├── connection.py              # Database: async engine, session unit-of-work, ping, create/drop for tests
    ├── repository.py              # BaseRepository[ModelT] generic CRUD helpers
    └── models/
        ├── registry.py            # ModelRecord
        ├── datasets.py            # Dataset, DatasetVersion, TestCase
        └── executions.py          # Experiment, ExperimentTarget, Execution
```

## Connection and sessions

`Database` (`database/connection.py`) owns:

- an `AsyncEngine` created from the validated `Settings.database_url`
  (`asyncpg`, pool pre-ping, pool size 5, max overflow 10);
- an `async_sessionmaker` with `expire_on_commit=False`;
- `session()` — an async context manager that yields an `AsyncSession`, commits
  when the block exits normally, rolls back on any exception and always closes;
- `ping()` — executes `SELECT 1` and is used by `GET /api/v1/ready`;
- `create_all()` / `drop_all()` — metadata helpers used by tests only;
- `dispose()` — called by the FastAPI lifespan on shutdown.

`create_app(settings, database=...)` accepts an optional injected `Database`.
Production builds `Database(settings.database_url)`; tests inject an isolated
in-memory SQLite database. The engine is created lazily and does not open a
network connection during import or startup, so `/api/v1/health` stays a pure
liveness check.

## Repository pattern

`BaseRepository[ModelT]` is a generic repository bound to one ORM model and one
`AsyncSession`:

| Method | Behaviour |
| --- | --- |
| `add(entity)` | Adds and flushes so generated IDs/timestamps are available |
| `get(entity_id)` | Returns the entity or `None` |
| `list(limit=100, offset=0)` | Returns a bounded page |
| `count()` | Returns total row count |
| `delete(entity)` | Deletes and flushes |

Repositories **never commit**; they flush inside the caller's unit of work
(`Database.session()`). Domain services own transactions so one API operation
can compose multiple repository calls atomically. Concrete repositories
(`ModelRepository`, `DatasetRepository`, `ExperimentRepository`, …) are added
in the steps that need them and expose domain-specific queries on top of this
base.

## Schema

All primary keys are externally exposed UUID strings (`String(36)`), all
timestamps are timezone-aware UTC, credentials are never stored (only the name
of the environment variable or secret reference), and extensible data uses JSON
columns alongside normalised relational columns.

| Table | Purpose | Key columns |
| --- | --- | --- |
| `models` | Registered model targets | unique `name`, `provider_type`, `model_name`, `base_url`, `credential_env_var`, `options`, `active`, `connection_status`, `last_connection_test` |
| `datasets` | Named dataset containers | unique `name`, `description` |
| `dataset_versions` | Immutable-by-flag snapshots | `dataset_id`, `version` (unique per dataset), `content_hash`, `source_format`, `immutable`, `test_case_count` |
| `test_cases` | Cases inside a dataset version | `dataset_version_id`, unique `test_id` per version, `category`, JSON `input`, `reference_answer`, `context`, `expected_output`, `expected_tool_calls`, `constraints`, `evaluation_method`, `threshold`, `severity`, `tags`, `metadata`, `position` |
| `experiments` | Benchmark experiment definitions | `status`, `dataset_version_id`, `baseline_experiment_id`, JSON `config`, `error`, lifecycle timestamps |
| `experiment_targets` | Selected models/applications | `experiment_id`, `target_type`, `target_id`, `label`, JSON `config`; unique per experiment/target |
| `executions` | One test case run against one target | `experiment_id`, `target_id`, `test_case_id`, `run_index`, `status`, `attempt`, JSON `request`/`response`/`error`, timestamps, `duration_ms`; unique `(experiment_id, target_id, test_case_id, run_index)` |

Referential rules: deleting a dataset cascades to versions and test cases;
deleting an experiment cascades to targets and executions; a dataset version
referenced by an experiment is protected with `ON DELETE RESTRICT`; executions
protect test cases and target rows with `ON DELETE RESTRICT`/`CASCADE` as
appropriate.

## Migrations

Alembic is configured in `backend/alembic.ini` and `backend/alembic/env.py`.
The URL precedence is:

1. `-x url=<url>` on the Alembic command line (used by tests and one-off runs)
2. `MODELBENCH_DATABASE_URL` environment variable
3. `Settings().database_url` (which reads `backend/.env`)

Standard commands (run from `backend/`):

```bash
uv run alembic upgrade head                          # apply migrations
uv run alembic downgrade -1                          # revert one revision
uv run alembic current                               # show current revision
uv run alembic revision --autogenerate -m "message"  # author a new revision
uv run alembic check                                 # verify models match migrations
```

Never edit an applied migration; add a new revision. `Base.metadata` includes
all ORM models through `modelbench.database.models`.

## Readiness

`GET /api/v1/ready` pings the database. It returns HTTP 200 with
`status: "ready"` and `checks: {"application": "ok", "database": "ok"}` when the
query succeeds, and HTTP 503 with `status: "not_ready"` and
`checks: {"application": "ok", "database": "unavailable"}` when it fails.
Failures are logged at warning level without leaking credentials or connection
details into the response.

## Tests

- `backend/tests/integration/test_database.py` exercises commit, rollback,
  default generation, repository CRUD/pagination and uniqueness against an
  in-memory SQLite database.
- `backend/tests/integration/test_migrations.py` runs `alembic upgrade head`
  and `downgrade base` against a temporary SQLite file, compares migrated
  columns with `Base.metadata`, checks PostgreSQL offline SQL generation and
  checks the `MODELBENCH_DATABASE_URL` precedence path.
- `backend/tests/api/test_health.py` covers readiness success and 503 handling.

There is no Docker requirement for the automated tests.
