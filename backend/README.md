# ModelBench AI — Backend

FastAPI backend foundation for **ModelBench AI**, an AI Quality Engineering, evaluation, benchmarking, and observability platform. The product and technical specification lives at [`../spec.md`](../spec.md).

This package implements the full ModelBench AI backend: a production-minded application factory, environment settings, structured logging, consistent error handling, CORS configuration, health/readiness endpoints, PostgreSQL async connectivity, SQLAlchemy models, Alembic migrations, and domain modules for model providers, datasets, test suites, evaluators, benchmark execution, external application integrations, analytics, security findings, release gates, reporting, workspace settings, API keys, audit logs, and LangGraph orchestration.

## Prerequisites

- **Python 3.12** (pinned in the repository-root `.python-version`)
- **[uv](https://docs.astral.sh/uv/)** for dependency and environment management
- A **PostgreSQL** server for running the application and applying migrations (`GET /api/v1/ready` reports `503` until the database is reachable). The automated test suite does not require PostgreSQL; it uses in-memory SQLite for repository/API tests and temporary SQLite files for migration tests.

Quick local PostgreSQL with Docker:

```bash
docker run -d --name modelbench-postgres \
  -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=modelbench \
  -p 5432:5432 postgres:16-alpine
```

Then set `MODELBENCH_DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/modelbench` in `backend/.env`.

## Quick start

Run from the `backend/` directory:

```bash
cd backend
cp .env.example .env
uv sync
uv run alembic upgrade head
uv run uvicorn modelbench.main:app --reload
```

`backend/` is a member of the uv workspace declared in the repository-root `pyproject.toml`. `uv sync` resolves the workspace lockfile, installs into the shared root `.venv/`, installs Python 3.12 if needed, installs all runtime and development dependencies, and installs the `modelbench` package in editable mode from `src/`.

Open:

- Swagger UI: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/api/v1/health>
- Readiness: <http://127.0.0.1:8000/api/v1/ready>

By default the API listens on <http://127.0.0.1:8000>. Use `--host` and `--port` to change the bind address.

Adjust values in `.env` for your environment. Do not commit `.env`; it is ignored by Git. Real credentials and API keys must be supplied through environment variables or a secret manager, never hardcoded in source or committed.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Liveness check for the API process |
| `GET` | `/api/v1/ready` | Application and database readiness check |
| `GET` | `/api/v1/overview` | Dashboard overview derived from persisted data |
| `/api/v1/models`, `/providers` | Model registry, connection and prompt tests |
| `/api/v1/applications` | External application integrations, traces, health checks |
| `/api/v1/datasets` | Dataset import/export, versions and test cases |
| `/api/v1/test-suites` | Reusable suites, templates and evaluator specs |
| `/api/v1/experiments`, `/executions`, `/comparisons` | Benchmark runs, results and comparisons |
| `/api/v1/evaluators`, `/evaluations` | Evaluator configuration, previews and scoring |
| `/api/v1/reports`, `/human-reviews` | Reports, exports and review adjudication |
| `/api/v1/security-findings`, `/release-gates` | Security triage and regression gates |
| `/api/v1/analytics/*` | RAG, agent, security and performance analytics |
| `/api/v1/settings`, `/api-keys`, `/audit-logs` | Workspace configuration and administration |
| `GET` | `/docs`, `/redoc`, `/openapi.json` | API documentation and schema |

The complete, authoritative list is available in Swagger UI (`/docs`) or `/openapi.json`.

Example health response:

```json
{
  "status": "healthy",
  "application": "ModelBench AI",
  "version": "0.1.0"
}
```

Example readiness response:

```json
{
  "status": "ready",
  "application": "ModelBench AI",
  "version": "0.1.0",
  "checks": {
    "application": "ok",
    "database": "ok"
  }
}
```

`/api/v1/ready` executes `SELECT 1` against PostgreSQL and returns HTTP `503` with `status: "not_ready"` and `"database": "unavailable"` when the database cannot be reached. Health stays a pure liveness check and never touches the database. No other external dependencies (Redis, model providers) exist yet.

## Tests

```bash
uv run pytest
```

The pytest configuration in `pyproject.toml` discovers tests under `tests/`, enables pytest-asyncio auto mode, measures branch coverage for `modelbench`, and enforces a minimum coverage of 40%. Tests are grouped by type: `tests/unit/` for pure unit tests, `tests/api/` for ASGI API tests and `tests/integration/` for database/session, repository and Alembic migration tests. API and integration tests use SQLite in-memory or temporary files and need no network socket or PostgreSQL server.

Useful variants:

```bash
uv run pytest -q                          # concise test run
uv run pytest tests/api/test_health.py -v
uv run pytest tests/unit/                 # unit tests only
uv run pytest tests/integration/ -v       # database, repository and migration tests
uv run pytest --no-cov                    # skip coverage reporting for a quick local loop
```

Coverage includes settings validation, application metadata, health and readiness responses (including database outage), structured logging, request correlation, CORS, global error handling, database transaction semantics, repository CRUD and Alembic migration consistency.

### Database migrations

Run from `backend/`:

```bash
uv run alembic upgrade head          # apply migrations to MODELBENCH_DATABASE_URL / backend/.env
uv run alembic current               # show current revision
uv run alembic check                 # verify ORM models match the migration state
uv run alembic downgrade -1          # revert the most recent revision
```

Migrations live in `alembic/versions/` and cover the full platform schema (registry, datasets, suites, experiments, executions, evaluations, reviews, reports, security findings, release gates, workspace settings, API keys, audit logs). See [`../docs/architecture/database.md`](../docs/architecture/database.md) for schema and repository details. Never edit an applied migration; add a new revision.

## Code quality

Linting and formatting with Ruff:

```bash
uv run ruff check .
uv run ruff format --check .
```

Apply automatic fixes when appropriate:

```bash
uv run ruff check --fix .
uv run ruff format .
```

Static type checking with Mypy (strict, covering `src/` and `tests/`):

```bash
uv run mypy
```

## Configuration

Settings are defined in `src/modelbench/config.py` using Pydantic Settings. Values are read from environment variables prefixed with `MODELBENCH_` and, when present, from `backend/.env` (relative to the working directory, so run commands from `backend/`).

| Variable | Default | Description |
| --- | --- | --- |
| `MODELBENCH_APP_NAME` | `ModelBench AI` | Application name returned by health endpoints and OpenAPI metadata |
| `MODELBENCH_APP_VERSION` | `0.1.0` | Application version returned by health endpoints and OpenAPI metadata |
| `MODELBENCH_ENVIRONMENT` | `development` | Deployment mode: `development`, `testing`, or `production` |
| `MODELBENCH_API_PREFIX` | `/api/v1` | Prefix for versioned API routes; leading slash is normalized |
| `MODELBENCH_DATABASE_URL` | `postgresql+asyncpg://localhost:5432/modelbench` | SQLAlchemy URL; must use a PostgreSQL backend |
| `MODELBENCH_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL` (case-insensitive) |
| `MODELBENCH_LOG_JSON` | `true` | Emit JSON logs (`true`) or console logs (`false`) |
| `MODELBENCH_CORS_ORIGINS` | `[]` | JSON array of browser origins, for example `["http://localhost:3000"]` |
| `MODELBENCH_CORS_ALLOW_CREDENTIALS` | `false` | Whether cross-origin requests may include credentials |
| `MODELBENCH_PUBLIC_APP_URL` | request origin / `http://localhost:3000` | Public frontend base URL used in Slack and password-setting links (`PUBLIC_APP_URL` also accepted) |
| `MODELBENCH_SLACK_ACCESS_REQUEST_WEBHOOK_URL` | empty | Slack incoming webhook for new access requests; reuse the same channel as QualityHub (`SLACK_ACCESS_REQUEST_WEBHOOK_URL` also accepted) |
| `MODELBENCH_RESEND_API_KEY` | empty | Resend API key for approval/reset emails; when unset or delivery fails, copyable links remain available (`RESEND_API_KEY` also accepted) |
| `MODELBENCH_ACCESS_REQUEST_FROM_EMAIL` | `ModelBench AI <no-reply@modelbench.local>` | Verified sender address for Resend (`DEFAULT_FROM_EMAIL` also accepted) |
| `MODELBENCH_PASSWORD_RESET_EXPIRY_HOURS` | `24` | Lifetime of one-time password-setting links (1–168 hours) |
| `MODELBENCH_EMAIL_TIMEOUT_SECONDS` | `10` | Timeout for Resend HTTPS requests (1–60 seconds) |
| `MODELBENCH_DEMO_VIEWER_EMAIL` | `demo-viewer@modelbench.local` | Read-only demo viewer account email (`DEMO_VIEWER_EMAIL` also accepted) |
| `MODELBENCH_DEMO_VIEWER_PASSWORD` | empty | Opt-in 12+ char password; when set, startup seeds/repairs the read-only demo viewer used by `POST /api/v1/auth/demo` (`DEMO_VIEWER_PASSWORD` also accepted) |

Configuration is validated at startup:

- `api_prefix` must contain a single path prefix, for example `/api/v1`.
- `database_url` must be a valid SQLAlchemy URL using a PostgreSQL backend. Phase 1 validates the URL only; it does not create an engine or connect to PostgreSQL.
- CORS entries must be explicit `http` or `https` origins (`scheme://host[:port]`), without paths, credentials, wildcards, queries, or fragments. Origins are normalized by trimming whitespace and trailing slashes.

No real credentials are stored in `.env.example` or in source defaults.

## Logging and request correlation

Structured logging is configured in `src/modelbench/core/logging.py` with Structlog and the standard library `logging` module. Structlog and standard-library loggers (including Uvicorn loggers) share one formatter and handler.

- `MODELBENCH_LOG_JSON=true` emits one JSON object per log record, including timestamp, level, logger, event, and bound context.
- `MODELBENCH_LOG_JSON=false` emits a console-friendly format (colorized only when stdout is a TTY).
- `RequestLoggingMiddleware` reads a valid incoming `X-Request-ID` header or generates a UUID, returns it in the response, binds it into the logging context, and emits one `request.completed` log record with method, path, status code, and duration in milliseconds.

Incoming request IDs are accepted only when they contain 1–128 printable ASCII characters without spaces; otherwise a new ID is generated.

## Error handling

All handled errors use the same response envelope:

```json
{
  "error": {
    "code": "not_found",
    "message": "Not Found",
    "details": null
  }
}
```

Implemented handlers cover:

- `AppError` (and future subclasses) with an explicit error code, status code, and optional details.
- Starlette/FastAPI `HTTPException`, preserving response headers and mapping common status codes to stable error codes.
- Request validation errors (`422`), with `type`, `loc`, and `msg` details. Raw invalid input values are not echoed back.
- Unexpected exceptions (`500`), logged with a traceback and returned as a generic `internal_server_error` without exposing internal details.

## Project structure

```text
modelbench-ai/
├── pyproject.toml               # uv workspace root (members = ["backend"])
├── uv.lock                      # Workspace lockfile
├── .python-version              # Python 3.12 pin
├── .venv/                       # Shared root virtual environment (git-ignored)
├── backend/
│   ├── src/
│   │   └── modelbench/
│   │       ├── __init__.py          # Package version
│   │       ├── main.py              # App factory and module-level app instance
│   │       ├── config.py            # Pydantic Settings and validators
│   │       ├── api/
│   │       │   ├── dependencies.py  # Shared FastAPI dependencies (settings, database)
│   │       │   ├── router.py        # Top-level API router
│   │       │   └── v1/
│   │       │       └── health.py    # Health and database-backed readiness endpoints
│   │       ├── core/
│   │       │   ├── exceptions.py    # AppError and global exception handlers
│   │       │   ├── logging.py       # Structlog configuration
│   │       │   └── middleware.py    # Request ID and structured access logging
│   │       └── database/
│   │           ├── base.py          # Declarative Base, naming conventions, mixins
│   │           ├── connection.py    # Async engine, session unit-of-work, ping
│   │           ├── repository.py    # Generic BaseRepository[ModelT]
│   │           └── models/
│   │               ├── registry.py   # ModelRecord
│   │               ├── datasets.py   # Dataset, DatasetVersion, TestCase
│   │               └── executions.py # Experiment, ExperimentTarget, Execution
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py                   # Async Alembic environment
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 0001_initial_schema.py
│   ├── tests/
│   │   ├── conftest.py              # Shared fixtures (API + in-memory SQLite DB)
│   │   ├── unit/                    # Configuration and logging unit tests
│   │   ├── api/                     # Health, error and middleware API tests
│   │   └── integration/             # Database, repository and Alembic tests
│   ├── .env.example
│   ├── pyproject.toml               # Backend dependencies and tool configuration
│   └── README.md
├── frontend/                    # Next.js + TypeScript + Tailwind foundation
├── design/                      # Design references (design-system, reference-screens, assets)
├── docs/                        # Root documentation
│   ├── architecture/            # Backend and frontend architecture
│   ├── development/             # Local development, testing and commands
│   └── decisions/               # Architecture Decision Records
└── spec.md                      # Product and technical specification
```

`backend/pyproject.toml` is the single owner of Python dependencies. The root
`pyproject.toml` only declares the uv workspace so `uv sync` from `backend/`
uses the shared root `.venv/` and root `uv.lock`. See
[`../docs/decisions/0001-monorepo-structure-and-dependency-management.md`](../docs/decisions/0001-monorepo-structure-and-dependency-management.md).

## Architecture notes

- **Modular monolith:** a single FastAPI application with clear module boundaries under `modelbench`. Future domains (providers, datasets, benchmarks, evaluators, executions, reporting) will be added under `src/modelbench/` as their phases begin; no empty placeholder modules were created.
- **Application factory:** `create_app(settings: Settings | None = None, *, database: Database | None = None) -> FastAPI` in `modelbench.main` allows tests to inject deterministic settings and an isolated database. The module-level `app` is what Uvicorn imports; its lifespan disposes the database engine on shutdown.
- **Settings isolation:** `Settings` reads `backend/.env` and `MODELBENCH_*` environment variables and validates a PostgreSQL database URL. `get_settings()` returns a cached instance for normal startup.
- **Dependency injection:** API routes receive settings and the database through `SettingsDependency` and `DatabaseDependency` (`api/dependencies.py`), keeping handlers thin and testable.
- **Database layer:** `Database` owns the async SQLAlchemy engine and session unit of work; ORM models live under `database/models/`; repositories extend `BaseRepository[ModelT]` and never commit. Alembic revision `0001_initial_schema` defines the core schema for models, datasets, experiments and executions. See [`../docs/architecture/database.md`](../docs/architecture/database.md).
- **Readiness honesty:** `/api/v1/ready` pings PostgreSQL and returns `503` with `status: "not_ready"` when unavailable; `/health` never touches external services.
- **Testability:** API tests use HTTPX ASGI transport with an injected in-memory SQLite database; repository and migration integration tests run without an external database server.

See [`../docs/architecture/backend.md`](../docs/architecture/backend.md) for request flow, logging, error handling, and extension guidance.

## Current scope boundaries

Implemented now: project foundation, database foundation (models, migrations,
repository base, readiness check).

Not implemented yet, by design:

- Model provider abstractions or adapters (OpenAI, Anthropic, Ollama, NVIDIA, etc.) — next step
- Dataset import, validation, versioning APIs and services
- Benchmark execution, evaluators, reporting and orchestration
- Application integrations, advanced test suites, frontend dashboard
- Authentication, authorization, queueing, or workers/deployment

## Development sequence

| Step | Scope | Status |
| --- | --- | --- |
| 1 | Project foundation: FastAPI app, settings, logging, health/readiness, tests, tooling | Implemented |
| 2 | Database foundation: PostgreSQL connection, SQLAlchemy models, Alembic migrations, repository pattern | Implemented |
| 3 | Provider engine: interface, registry, Ollama adapter, connection testing | Not started |
| 4 | Dataset management: JSON/JSONL/CSV import, validation, versioning | Not started |
| 5 | Benchmark execution engine: run datasets across models and persist results | Not started |

