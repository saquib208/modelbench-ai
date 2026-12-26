# Backend Architecture — Foundation and Database Layer

## Context

ModelBench AI is a modular monolith delivered in ordered steps. Step 1 established
the backend runtime, configuration, observability, error contract and
test/quality tooling. Step 2 adds the database foundation: PostgreSQL async
connectivity, SQLAlchemy models for the upcoming provider/dataset/benchmark
steps, Alembic migrations and a repository base. Business domains are added in
their own steps; the roadmap in [`../../spec.md`](../../spec.md) remains the
source of truth.

Repository-wide documentation lives under `docs/`; this file covers the backend
runtime. The database layer is described in [`database.md`](database.md), and
the frontend foundation in [`frontend.md`](frontend.md).

## Runtime composition

```text
Uvicorn
  └── modelbench.main:app
        └── create_app(settings, database=None)
              ├── configure_logging(...)
              ├── FastAPI(title, version, docs, lifespan=...)
              ├── app.state.settings
              ├── app.state.database       # Database(settings.database_url) unless injected
              ├── RequestLoggingMiddleware
              ├── CORSMiddleware
              ├── api_router  (prefix = settings.api_prefix)
              │     └── GET /health, GET /ready
              └── exception handlers
                    ├── AppError
                    ├── StarletteHTTPException
                    ├── RequestValidationError
                    └── Exception
```

`create_app` is the single composition root. It accepts an optional `Settings` instance and an optional `Database` so tests can build isolated applications with deterministic values and an in-memory SQLite database. Production constructs `Database(settings.database_url)` (PostgreSQL + asyncpg); the engine connects lazily, so importing or starting the app never requires a reachable database. Importing `modelbench.main` also exposes `app = create_app()` for the Uvicorn CLI. The FastAPI lifespan disposes the database engine on shutdown.

### Middleware order

FastAPI/Starlette wraps middleware so the last middleware added runs first on incoming requests:

1. `CORSMiddleware` — outermost application middleware
2. `RequestLoggingMiddleware` — request ID generation/echo, access logging
3. FastAPI `ExceptionMiddleware` — routes handled exceptions to registered handlers
4. Router and endpoint

Keeping CORS outside request logging ensures CORS headers are present on normal, validation, application, and HTTP-exception responses. Unhandled `500` responses are produced by Starlette's outermost `ServerErrorMiddleware` handler, whose primary contract is to fail safely; the request is still logged by `RequestLoggingMiddleware` before the exception leaves it.

## Configuration lifecycle

`src/modelbench/config.py` defines:

- `Environment`: `development`, `testing`, `production`
- `LogLevel`: allowed uppercase log levels
- `Settings`: Pydantic Settings model reading `MODELBENCH_*` variables and optional `.env`
- `get_settings()`: `lru_cache`-backed accessor used by normal startup

Validation rules:

- `api_prefix` is normalized to one leading slash with no trailing slash and must contain a path (for example `/api/v1`).
- `database_url` is parsed with SQLAlchemy's `make_url` and must resolve to the PostgreSQL backend. `create_app` uses it to construct the async engine; tests bypass this validator only for their injected SQLite test database.
- CORS origins must be explicit HTTP(S) origins without userinfo, paths, queries, fragments, or wildcards. A browser origin is normalized without a trailing slash.
- Log levels are trimmed and uppercased before literal validation.

`Settings` uses `extra="ignore"` so unrelated environment variables do not break startup. There are no hardcoded real credentials; the default database URL has no username or password.

## Logging design

`configure_logging(log_level, json_logs)` in `src/modelbench/core/logging.py`:

- Builds one `structlog.stdlib.ProcessorFormatter` with shared processors for context variables, log level, logger name, UTC ISO timestamp, stack info, exception formatting, and Unicode decoding.
- Uses `JSONRenderer` for machine-readable logs or `ConsoleRenderer` for human-readable logs. Console colors are enabled only when stdout is a TTY.
- Replaces root handlers and attaches one stdout handler.
- Clears handlers on `uvicorn`, `uvicorn.error`, and `uvicorn.access` and enables propagation so their records use the same formatter.
- Configures Structlog to hand records to the standard-library formatter with `cache_logger_on_first_use=False`, so reconfiguration in tests and application factories takes effect immediately.

### Request correlation and access logs

`RequestLoggingMiddleware` is a pure ASGI middleware:

- Accepts an incoming `X-Request-ID` only if it is 1–128 printable ASCII characters (codes 33–126) with no whitespace; otherwise generates a 32-character UUID hex string.
- Adds `X-Request-ID` to every response that passes through it.
- Binds `request_id` into Structlog context variables for the duration of the request.
- Emits a `request.completed` log record in a `finally` block with `request_id`, `method`, `path`, `status_code`, and `duration_ms`. Unhandled exceptions therefore still produce an access log with status `500`.

## Error contract

All handled errors return:

```json
{
  "error": {
    "code": "stable_machine_code",
    "message": "Human-readable message",
    "details": null
  }
}
```

Handler responsibilities in `src/modelbench/core/exceptions.py`:

| Handler | Behavior |
| --- | --- |
| `AppError` | Uses the exception's `status_code`, `code`, `message`, and optional JSON-serializable `details`. Server errors (`>= 500`) are logged with a traceback. |
| `StarletteHTTPException` | Maps common 4xx/5xx status codes to stable codes (`not_found`, `conflict`, etc.), preserves response headers, keeps string details as the message, and otherwise uses the HTTP status phrase plus structured details. Unmapped statuses use `http_error` and the phrase `Request failed.` when no phrase exists. |
| `RequestValidationError` | Returns status `422`, code `validation_error`, message `Request validation failed.`, and sanitized details containing only `type`, `loc`, and `msg` for each issue. Invalid input values are not echoed. |
| Unhandled `Exception` | Logs the traceback and returns status `500`, code `internal_server_error`, and a generic message. Internal exception text is never returned to clients. |

Handlers registered for a specific exception type receive that type from Starlette. The handlers cast the framework-provided `Exception` to the registered type rather than maintaining unreachable fallback branches.

## Endpoints

| Endpoint | Semantics |
| --- | --- |
| `GET /api/v1/health` | Liveness. Returns `status: "healthy"`, application name, and version. Does not touch external services. |
| `GET /api/v1/ready` | Readiness. Pings PostgreSQL with `SELECT 1`. Returns HTTP 200 with `status: "ready"` and `checks: {"application": "ok", "database": "ok"}` when reachable, or HTTP 503 with `status: "not_ready"` and `"database": "unavailable"` when not. Failures are logged as warnings without connection details or credentials. |

Both endpoints receive dependencies through FastAPI dependency injection: `SettingsDependency` and `DatabaseDependency` in `src/modelbench/api/dependencies.py` resolve `request.app.state.settings` and `request.app.state.database`. Injecting them keeps route handlers thin and lets tests override dependencies when needed.

## Dependencies and boundaries

Runtime dependencies: FastAPI, Uvicorn, Pydantic, Pydantic Settings, HTTPX, SQLAlchemy 2.x with asyncio extras (installs `greenlet`), Alembic, asyncpg, Structlog, and python-dotenv. Development dependencies: pytest, pytest-asyncio, pytest-cov, Ruff, Mypy, and `aiosqlite` (test-only SQLite driver so database code can be tested without PostgreSQL).

HTTPX is used by the API test suite with ASGI transport; it is also the intended HTTP client for the provider/integration steps.

The repository layout includes `frontend/` (Next.js foundation) and `design/` (design-system and reference artifacts); product UI is implemented later.

## Planned growth

Future phases should extend the existing composition root and modular layout:

- Add domain packages under `src/modelbench/` as their steps begin (`providers/`, `datasets/`, `experiments/`, `executions/`, then `integrations/`, `test_suites/`, `benchmarks/`, `evaluators/`, `orchestration/`, `reporting/`, `workers/`). Do not add empty placeholder packages before they contain real functionality.
- Extend the repository pattern: add concrete `BaseRepository` subclasses in each domain package and keep transaction boundaries in services via `Database.session()`.
- Add new schema changes as Alembic revisions; never edit an applied revision.
- Keep model providers (Ollama, OpenAI, NVIDIA, Anthropic, Gemini, OpenAI-compatible endpoints) separate from application integrations (REST APIs, OpenAI-compatible applications, FastAPI apps, LangChain/LangGraph apps, custom SDKs).
- Keep route handlers thin: validate input with Pydantic schemas, resolve services through FastAPI dependencies, and keep domain logic in service modules outside `api/`.
- Add versioned routers under `src/modelbench/api/v1/` and include them from `api/router.py`.
- Introduce real dependency checks on `/ready` only when the corresponding clients are wired and verifiable.
- Raise domain errors as `AppError` or subclasses so they use the established error envelope.
- Prefer dependency injection and app-factory overrides over importing global state in tests.
- Add authentication, authorization, rate limiting, and secret storage before exposing multi-user or credential-bearing features.

## Testing and quality gates

- **Tests:** pytest with pytest-asyncio auto mode. Tests are organized under `backend/tests/unit/` (configuration, logging), `backend/tests/api/` (health/readiness, error handling, middleware) and `backend/tests/integration/` (database sessions, repositories, Alembic migrations); later steps add provider, evaluator and security suites. HTTPX `ASGITransport` is used for API tests; API and repository tests run against an injected in-memory SQLite database. Coverage measures branches over `modelbench` with a minimum of 90%.
- **Linting/formatting:** Ruff targeting Python 3.12 with a 100-character line length.
- **Typing:** Mypy strict mode over `src/` and `tests/`, with the Pydantic plugin enabled.
