# ModelBench AI — Backend

FastAPI backend foundation for **ModelBench AI**, an AI Quality Engineering, evaluation, benchmarking, and observability platform. The product and technical specification lives at [`../spec.md`](../spec.md).

This package currently implements **Phase 1 — Project Foundation** only. It provides a production-minded application factory, environment settings, structured logging, consistent error handling, CORS configuration, and health/readiness endpoints. Model providers, datasets, benchmark execution, evaluators, database models, orchestration, and the frontend are intentionally out of scope for this phase.

## Prerequisites

- **Python 3.12** (pinned in the repository-root `.python-version`)
- **[uv](https://docs.astral.sh/uv/)** for dependency and environment management
- Optional: a PostgreSQL server for future phases. Phase 1 does not open a database connection and does not require PostgreSQL to start or pass its tests.

## Quick start

Run from the `backend/` directory:

```bash
cd backend
cp .env.example .env
uv sync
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
| `GET` | `/api/v1/ready` | Application readiness check |
| `GET` | `/docs` | Swagger UI |
| `GET` | `/redoc` | ReDoc documentation |
| `GET` | `/openapi.json` | OpenAPI schema |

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
    "application": "ok"
  }
}
```

`/api/v1/ready` currently checks only that the application is able to serve requests. It deliberately does **not** claim to verify PostgreSQL, Redis, or any other external dependency. Real dependency checks will be added when those integrations are implemented.

## Tests

```bash
uv run pytest
```

The pytest configuration in `pyproject.toml` discovers tests under `tests/`, enables pytest-asyncio auto mode, measures branch coverage for `modelbench`, and enforces a minimum coverage of 90%. Tests are grouped by type: `tests/unit/` for pure unit tests and `tests/api/` for ASGI API tests. API tests use HTTPX with ASGI transport, so no network socket is required.

Useful variants:

```bash
uv run pytest -q                          # concise test run
uv run pytest tests/api/test_health.py -v
uv run pytest tests/unit/                 # unit tests only
uv run pytest --no-cov                    # skip coverage reporting for a quick local loop
```

Coverage includes settings validation, application metadata, health and readiness responses, structured logging, request correlation, CORS, and global error handling.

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
│   │       │   ├── dependencies.py  # Shared FastAPI dependencies (app settings)
│   │       │   ├── router.py        # Top-level API router
│   │       │   └── v1/
│   │       │       └── health.py    # Health and readiness endpoints
│   │       └── core/
│   │           ├── exceptions.py    # AppError and global exception handlers
│   │           ├── logging.py       # Structlog configuration
│   │           └── middleware.py    # Request ID and structured access logging
│   ├── tests/
│   │   ├── conftest.py              # Shared fixtures
│   │   ├── unit/                    # Configuration and logging unit tests
│   │   └── api/                     # Health, error and middleware API tests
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
- **Application factory:** `create_app(settings: Settings | None = None) -> FastAPI` in `modelbench.main` allows tests to inject deterministic settings. The module-level `app` is what Uvicorn imports.
- **Settings isolation:** `Settings` reads `backend/.env` and `MODELBENCH_*` environment variables. `get_settings()` returns a cached instance for normal startup.
- **Dependency injection:** API routes receive settings through `SettingsDependency` (`api/dependencies.py`), keeping handlers thin and testable.
- **Readiness honesty:** the readiness response shows only the application check that actually exists in Phase 1.
- **PostgreSQL-forward configuration:** SQLAlchemy 2.x, Alembic, and asyncpg are installed and the database URL is validated, but no ORM models, migrations, sessions, or database connections are implemented yet.
- **Testability:** API tests use HTTPX ASGI transport and dependency-free settings overrides, keeping the suite fast and deterministic.

See [`../docs/architecture/backend.md`](../docs/architecture/backend.md) for request flow, logging, error handling, and extension guidance.

## Phase 1 scope boundaries

Not implemented in this phase, by design:

- Model provider abstractions or adapters (OpenAI, Anthropic, Ollama, NVIDIA, etc.)
- Ollama integration
- LangChain or LangGraph workflows
- Database models, sessions, or Alembic migrations
- Dataset, benchmark, evaluator, execution, or report APIs
- Frontend, dashboard, or design assets
- Authentication, authorization, queueing, or workers

## Phase status

| Phase | Scope | Status |
| --- | --- | --- |
| 1 | Project foundation, FastAPI app, settings, logging, health/readiness, tests, tooling | Implemented |
| 2 | Provider engine | Not started |
| 3 | Dataset management | Not started |
| 4 | Benchmark runner | Not started |
| 5 | Evaluation engine | Not started |
| 6 | LangGraph orchestration | Not started |
| 7 | External integrations | Not started |
| 8 | Advanced test suites | Not started |
| 9 | Dashboard | Not started |
| 10 | Deployment and CI/CD | Not started |

Phase 2 requires explicit approval before work begins.
