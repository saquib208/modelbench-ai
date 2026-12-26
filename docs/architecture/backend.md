# Phase 1 Architecture — Project Foundation

## Context

ModelBench AI is planned as a modular monolith. Phase 1 establishes the backend runtime, configuration, observability, error contract, and test/quality tooling without introducing domain modules that belong to later phases. The roadmap in [`../../spec.md`](../../spec.md) remains the source of truth for future phases.

Repository-wide documentation lives under `docs/`; this file covers the backend. The frontend foundation is described in [`frontend.md`](frontend.md).

## Runtime composition

```text
Uvicorn
  └── modelbench.main:app
        └── create_app(settings)
              ├── configure_logging(...)
              ├── FastAPI(title, version, docs, ...)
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

`create_app` is the single composition root. It accepts an optional `Settings` instance so tests can build isolated applications with deterministic values. Importing `modelbench.main` also exposes `app = create_app()` for the Uvicorn CLI.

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
- `database_url` is parsed with SQLAlchemy's `make_url` and must resolve to the PostgreSQL backend. Phase 1 performs no connection or engine creation.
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
| `GET /api/v1/ready` | Readiness. Returns `status: "ready"`, application name, version, and `checks: {"application": "ok"}`. It intentionally makes no claim about PostgreSQL, Redis, or other dependencies because those integrations do not exist in Phase 1. |

Both endpoints receive application metadata through FastAPI dependency injection: `SettingsDependency` in `src/modelbench/api/dependencies.py` depends on `get_app_settings(request)`, which returns `request.app.state.settings`. Injecting settings keeps route handlers thin and lets tests override dependencies when needed.

## Dependencies and boundaries

Runtime dependencies installed in Phase 1: FastAPI, Uvicorn, Pydantic, Pydantic Settings, HTTPX, SQLAlchemy 2.x, Alembic, asyncpg, Structlog, and python-dotenv. Development dependencies: pytest, pytest-asyncio, pytest-cov, Ruff, and Mypy.

SQLAlchemy, Alembic, and asyncpg are present because the target stack requires PostgreSQL-compatible configuration, but Phase 1 does not create ORM models, migration files, sessions, or engines. HTTPX is used by the API test suite with ASGI transport; it is also the intended HTTP client for later provider/integration phases.

The repository layout reserves `frontend/` for the Next.js application and `design/` for design-system and screen artifacts. Neither contains application code in Phase 1.

## Planned growth

Future phases should extend the existing composition root and modular layout:

- Add domain packages under `src/modelbench/` as their phases begin (`providers/`, `integrations/`, `datasets/`, `test_suites/`, `benchmarks/`, `evaluators/`, `executions/`, `experiments/`, `orchestration/`, `reporting/`, `database/`, `workers/`). Do not add empty placeholder packages before they contain real functionality.
- Keep model providers (Ollama, OpenAI, NVIDIA, Anthropic, Gemini, OpenAI-compatible endpoints) separate from application integrations (REST APIs, OpenAI-compatible applications, FastAPI apps, LangChain/LangGraph apps, custom SDKs).
- Keep route handlers thin: validate input with Pydantic schemas, resolve services through FastAPI dependencies, and keep domain logic in service modules outside `api/`.
- Add versioned routers under `src/modelbench/api/v1/` and include them from `api/router.py`.
- Introduce real dependency checks on `/ready` only when the corresponding clients are wired and verifiable.
- Raise domain errors as `AppError` or subclasses so they use the established error envelope.
- Prefer dependency injection and app-factory overrides over importing global state in tests.
- Add authentication, authorization, rate limiting, and secret storage before exposing multi-user or credential-bearing features.

## Testing and quality gates

- **Tests:** pytest with pytest-asyncio auto mode. Tests are organized under `backend/tests/unit/` (configuration, logging) and `backend/tests/api/` (health, error handling, middleware); future integration, provider, evaluator and security suites will add sibling directories as those phases are implemented. HTTPX `ASGITransport` is used for API tests; coverage measures branches over `modelbench` with a minimum of 90%.
- **Linting/formatting:** Ruff targeting Python 3.12 with a 100-character line length.
- **Typing:** Mypy strict mode over `src/` and `tests/`, with the Pydantic plugin enabled.
