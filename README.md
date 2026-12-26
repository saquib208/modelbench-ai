# ModelBench AI

ModelBench AI is an open-source AI Quality Engineering platform for testing, evaluating, benchmarking, comparing, and monitoring foundation models, RAG pipelines, agents, and complete AI applications.

This repository is delivered in phases as defined in [`spec.md`](spec.md). **Phase 1 — Project Foundation** is implemented; later phases have not been started.

## Repository layout

ModelBench AI is a monorepo with three separated areas — backend, frontend and design — plus shared documentation.

```text
modelbench-ai/
├── backend/                     # Python 3.12 / FastAPI backend (uv workspace member)
│   ├── src/modelbench/          # Application package (modular monolith)
│   ├── tests/                   # Pytest suite (unit/, api/; future integration/, providers/, evaluators/, security/)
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
│   ├── architecture/            # backend.md, frontend.md
│   ├── development/             # local-development.md
│   └── decisions/               # Architecture Decision Records (0001-...)
├── spec.md                      # Product and technical specification (source of truth)
├── pyproject.toml               # uv workspace root (members = ["backend"])
├── uv.lock                      # Workspace lockfile
├── .python-version              # Python 3.12 pin
├── .gitignore
└── .venv/                       # Shared root virtual environment (created by uv, git-ignored)
```

No future-domain backend packages (providers, datasets, evaluators, etc.) have been scaffolded: they are added when real implementations begin.

## Architecture summary

### Backend

A single FastAPI **modular monolith** with clear module boundaries under `backend/src/modelbench/`:

- `api/` — versioned HTTP routers (`api/v1/health.py`), shared dependencies (`api/dependencies.py`). Route handlers stay thin and delegate settings resolution to FastAPI dependency injection.
- `core/` — cross-cutting infrastructure: structured logging, exception handling and error envelope, request correlation middleware.
- `main.py` — composition root; `create_app(settings)` builds an isolated app for tests and exposes the module-level `app` for Uvicorn.
- `config.py` — Pydantic Settings validated from `MODELBENCH_*` environment variables and `backend/.env`.

Planned domains (not yet implemented): `database/`, `providers/`, `integrations/`, `datasets/`, `test_suites/`, `evaluators/`, `benchmarks/`, `executions/`, `experiments/`, `orchestration/`, `reporting/`, `workers/`.

Architectural rules: business logic stays out of route handlers; Pydantic schemas define API contracts; model providers are kept separate from application integrations; evaluators remain independent and composable; benchmark execution is separate from evaluation; no Redis/Celery/distributed infrastructure is introduced before it is needed.

See [`docs/architecture/backend.md`](docs/architecture/backend.md) and [`backend/README.md`](backend/README.md).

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
- [`docs/architecture/frontend.md`](docs/architecture/frontend.md) — frontend structure and rules
- [`docs/development/local-development.md`](docs/development/local-development.md) — setup, commands, testing, dependency workflow
- [`docs/decisions/`](docs/decisions/) — Architecture Decision Records (ADR 0001: monorepo layout and dependency ownership)
- [`docs/README.md`](docs/README.md) — documentation index

## Dependency management

- **Python dependencies** are owned solely by `backend/pyproject.toml` (runtime dependencies plus the `dev` dependency group).
- **uv workspace:** root `pyproject.toml` contains only `[tool.uv.workspace] members = ["backend"]`. This keeps one workspace lockfile (`uv.lock`) and one shared environment (root `.venv/`) while preserving backend ownership of dependencies. Do not add a second `backend/uv.lock` or `backend/.venv`.
- **Python version:** pinned to 3.12 in `.python-version`.
- **Frontend dependencies:** owned by `frontend/package.json` with the committed `frontend/package-lock.json`.
- **Dependencies already installed** (Phase 1): FastAPI, Uvicorn, Pydantic, pydantic-settings, HTTPX, SQLAlchemy 2.x, Alembic, asyncpg, Structlog, python-dotenv; dev: pytest, pytest-asyncio, pytest-cov, Ruff, Mypy. LangChain Core and LangGraph are planned for their orchestration phase and are intentionally not installed yet.

See [`docs/decisions/0001-monorepo-structure-and-dependency-management.md`](docs/decisions/0001-monorepo-structure-and-dependency-management.md).

## Quick start — backend

Prerequisites: Python 3.12, [uv](https://docs.astral.sh/uv/). PostgreSQL is optional in Phase 1.

```bash
cd backend
cp .env.example .env
uv sync
uv run uvicorn modelbench.main:app --reload
```

Open:

- Swagger UI: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/api/v1/health>
- Readiness: <http://127.0.0.1:8000/api/v1/ready>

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
uv run ruff check .
uv run ruff format --check .
uv run mypy
```

Test layout: `backend/tests/unit/` (configuration, logging), `backend/tests/api/` (health, errors, middleware). Future phases add sibling directories (`integration/`, `providers/`, `evaluators/`, `security/`) with real tests.

## Frontend checks

Run from `frontend/`:

```bash
npm run build
npm run typecheck
```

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
