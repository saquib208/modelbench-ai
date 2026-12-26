# ModelBench AI

ModelBench AI is an open-source AI Quality Engineering platform for testing, evaluating, benchmarking, comparing, and monitoring foundation models, RAG pipelines, agents, and complete AI applications.

This repository is delivered incrementally as defined in [`spec.md`](spec.md). Implemented so far: **Step 1 — Project Foundation** and **Step 2 — Database Foundation** (PostgreSQL connection, SQLAlchemy models, Alembic migrations, repository pattern). Next: **Step 3 — Provider Engine**.

## Repository layout

ModelBench AI is a monorepo with three separated areas — backend, frontend and design — plus shared documentation.

```text
modelbench-ai/
├── backend/                     # Python 3.12 / FastAPI backend (uv workspace member)
│   ├── src/modelbench/          # Application package (modular monolith)
│   │   ├── api/                 # Versioned routers and FastAPI dependencies
│   │   ├── core/                # Logging, exceptions, middleware
│   │   └── database/            # Async engine, SQLAlchemy models, BaseRepository
│   ├── alembic/                 # Async migration environment + 0001_initial_schema
│   ├── alembic.ini
│   ├── tests/                   # Pytest suite: unit/, api/, integration/
│   ├── .env.example             # Environment template (placeholders only)
│   ├── pyproject.toml           # Single owner of backend dependencies and tool config
│   └── README.md                # Backend setup, API, configuration and quality guide
├── frontend/                    # Next.js + TypeScript + Tailwind CSS foundation
│   ├── src/app/                 # App Router shell (layout, page, global styles)
│   ├── src/components/          # ui/, layout/, shared/ reusable components
│   ├── src/features/            # Feature-based modules (placeholders only)
│   ├── package.json
│   └── README.md
├── design/                      # Design references, kept out of production code
│   ├── design-system/           # Tokens, component specs, visual language
│   ├── reference-screens/       # Screen references (dashboard, models, applications, ...)
│   └── assets/                  # Logos, icons, illustrations
├── docs/                        # Root-level documentation
│   ├── architecture/            # backend.md, database.md, frontend.md
│   ├── development/             # local-development.md
│   └── decisions/               # Architecture Decision Records (0001-...)
├── spec.md                      # Product and technical specification (source of truth)
├── pyproject.toml               # uv workspace root (members = ["backend"])
├── uv.lock                      # Workspace lockfile
├── .python-version              # Python 3.12 pin
├── .gitignore
└── .venv/                       # Shared root virtual environment (created by uv, git-ignored)
```

Only implemented backend packages exist (`api/`, `core/`, `database/`). Provider, dataset, benchmark and evaluation packages are added in their own steps.

## Architecture summary

### Backend

A single FastAPI **modular monolith** with clear module boundaries under `backend/src/modelbench/`:

- `api/` — versioned HTTP routers (`api/v1/health.py`), shared dependencies (`api/dependencies.py`). Route handlers stay thin and receive settings and database handles via FastAPI dependency injection.
- `core/` — cross-cutting infrastructure: structured logging, exception handling and error envelope, request correlation middleware.
- `database/` — async SQLAlchemy engine and session unit-of-work (`connection.py`), declarative base and mixins (`base.py`), generic `BaseRepository` (`repository.py`), and ORM models under `database/models/`.
- `alembic/` — async migration environment; revision `0001_initial_schema` creates the core schema.
- `main.py` — composition root; `create_app(settings, database=...)` builds an isolated app for tests, wires the database lifespan, and exposes the module-level `app` for Uvicorn.
- `config.py` — Pydantic Settings validated from `MODELBENCH_*` environment variables and `backend/.env`.

Current schema tables: `models`, `datasets`, `dataset_versions`, `test_cases`, `experiments`, `experiment_targets`, `executions`. `GET /api/v1/ready` checks PostgreSQL connectivity and returns `503` when unavailable.

Planned domains (not yet implemented): `providers/`, `integrations/`, `test_suites/`, `evaluators/`, `benchmarks/`, `executions/`, `experiments/`, `orchestration/`, `reporting/`, `workers/`.

Architectural rules: business logic stays out of route handlers; Pydantic schemas define API contracts; model providers are kept separate from application integrations; evaluators remain independent and composable; benchmark execution is separate from evaluation; no Redis/Celery/distributed infrastructure is introduced before it is needed.

See [`docs/architecture/backend.md`](docs/architecture/backend.md), [`docs/architecture/database.md`](docs/architecture/database.md) and [`backend/README.md`](backend/README.md).

### Frontend

Next.js App Router + TypeScript + Tailwind CSS foundation with a feature-based source layout:

- `src/app/` — routing/layout shell only.
- `src/components/{ui,layout,shared}/` — reusable, generic UI, layout and cross-feature components.
- `src/features/<feature>/` — placeholders for `dashboard`, `models`, `applications`, `datasets`, `benchmarks`, `executions`, `comparisons`, `evaluators`, `rag-testing`, `agent-testing`, `security`, `performance`, `regression`, `human-review`, `reports`.

No product features or API integration are implemented yet. See [`docs/architecture/frontend.md`](docs/architecture/frontend.md) and [`frontend/README.md`](frontend/README.md).

### Design

Design artifacts are kept separate from application code: design-system references in `design/design-system/`, screen references in `design/reference-screens/`, and static assets in `design/assets/`. Only placeholders exist in Phase 1.

### Documentation

- [`docs/architecture/backend.md`](docs/architecture/backend.md) — backend runtime, logging, errors, testing, growth plan
- [`docs/architecture/database.md`](docs/architecture/database.md) — database connection, schema, repositories and migrations
- [`docs/architecture/frontend.md`](docs/architecture/frontend.md) — frontend structure and rules
- [`docs/development/local-development.md`](docs/development/local-development.md) — setup, commands, testing, dependency workflow
- [`docs/decisions/`](docs/decisions/) — Architecture Decision Records (ADR 0001: monorepo layout and dependency ownership)
- [`docs/README.md`](docs/README.md) — documentation index

## Dependency management

- **Python dependencies** are owned solely by `backend/pyproject.toml` (runtime dependencies plus the `dev` dependency group).
- **uv workspace:** root `pyproject.toml` contains only `[tool.uv.workspace] members = ["backend"]`. This keeps one workspace lockfile (`uv.lock`) and one shared environment (root `.venv/`) while preserving backend ownership of dependencies. Do not add a second `backend/uv.lock` or `backend/.venv`.
- **Python version:** pinned to 3.12 in `.python-version`.
- **Frontend dependencies:** owned by `frontend/package.json` with the committed `frontend/package-lock.json`.
- **Dependencies already installed:** FastAPI, Uvicorn, Pydantic, pydantic-settings, HTTPX, SQLAlchemy 2.x with asyncio support (`greenlet`), Alembic, asyncpg, Structlog, python-dotenv; dev: pytest, pytest-asyncio, pytest-cov, Ruff, Mypy and `aiosqlite` (test-only database driver). LangChain Core and LangGraph are planned for their orchestration phase and are intentionally not installed yet.

See [`docs/decisions/0001-monorepo-structure-and-dependency-management.md`](docs/decisions/0001-monorepo-structure-and-dependency-management.md).

## Quick start — backend

Prerequisites: Python 3.12, [uv](https://docs.astral.sh/uv/), and a PostgreSQL server for readiness/database operations. Start one locally with Docker:

```bash
docker run -d --name modelbench-postgres \
  -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=modelbench \
  -p 5432:5432 postgres:16-alpine
```

Then configure `backend/.env` with
`MODELBENCH_DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/modelbench`.

```bash
cd backend
cp .env.example .env
uv sync
uv run alembic upgrade head
uv run uvicorn modelbench.main:app --reload
```

Open:

- Swagger UI: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/api/v1/health> (pure liveness)
- Readiness: <http://127.0.0.1:8000/api/v1/ready> (application + PostgreSQL; `503` if the database is unreachable)

## Quick start — frontend

Prerequisite: Node.js 20.9+ and npm.

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:3000>.

## Backend testing and quality commands

Run from `backend/`:

```bash
uv run pytest                    # full suite, coverage threshold 90%
uv run pytest tests/api/ -v      # API tests
uv run pytest tests/unit/        # unit tests
uv run pytest tests/integration/ -v  # database, repository and Alembic migration tests
uv run alembic check             # ORM metadata vs migration state (needs PostgreSQL)
uv run ruff check .
uv run ruff format --check .
uv run mypy
```

Test layout: `backend/tests/unit/` (configuration, logging), `backend/tests/api/` (health, errors, middleware), `backend/tests/integration/` (sessions, transactions, repositories, Alembic upgrade/downgrade and PostgreSQL offline SQL). The automated suite uses SQLite (in-memory/temp files) and needs no PostgreSQL server.

Migration commands (from `backend/`): `uv run alembic upgrade head`, `uv run alembic current`, `uv run alembic downgrade -1`, `uv run alembic revision --autogenerate -m "message"`. The URL comes from `backend/.env` / `MODELBENCH_DATABASE_URL`, or `-x url=...`.

## Frontend checks

Run from `frontend/`:

```bash
npm run build
npm run typecheck
```

## Development sequence and phase status

| Step | Scope | Status |
| --- | --- | --- |
| 1 | Project foundation: FastAPI app, settings, logging, health, tests, tooling | Implemented |
| 2 | Database foundation: PostgreSQL connection, SQLAlchemy models, Alembic migrations, repository pattern | Implemented |
| 3 | Provider engine: interface, registry, Ollama integration, connection testing | Next — not started |
| 4 | Dataset management: JSON/JSONL/CSV import, validation, dataset versioning | Planned |
| 5 | Benchmark execution engine: run datasets across multiple models and persist results | Planned |

Further spec phases (evaluation engine, LangGraph orchestration, external integrations, advanced test suites, dashboard, deployment/CI) remain planned and are not started.
