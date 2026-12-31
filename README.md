# ModelBench AI

ModelBench AI is an open-source AI Quality Engineering platform for testing, evaluating, benchmarking, comparing, and monitoring foundation models, RAG pipelines, agents, and complete AI applications.

The platform implements the full evaluation workflow described in [`spec.md`](spec.md): model and application registries, versioned datasets, test suites, async benchmark execution, deterministic and LLM-judge evaluators, RAG/agent/security/performance analytics, human review, regression release gates, reporting, workspace settings, API keys, and audit logs. The Next.js frontend connects to these APIs for all 17 product screens.

## Repository layout

ModelBench AI is a monorepo with three separated areas — backend, frontend and design — plus shared documentation.

```text
modelbench-ai/
├── backend/                     # Python 3.12 / FastAPI backend (uv workspace member)
│   ├── src/modelbench/          # Application package (modular monolith)
│   │   ├── api/v1/              # Versioned routers and FastAPI dependencies
│   │   ├── core/                # Logging, exceptions, middleware, audit helpers
│   │   ├── database/            # Async engine, SQLAlchemy models, BaseRepository
│   │   ├── registry/            # Model provider registry and connectivity tests
│   │   ├── datasets/            # Dataset import/export, versions, test cases
│   │   ├── suites/              # Reusable test suites and built-in templates
│   │   ├── evaluators/          # Deterministic and LLM-judge scoring engines
│   │   ├── experiments/         # Experiment execution, evaluations, reviews
│   │   ├── benchmarks/          # Scoring, comparison and leader computation
│   │   ├── integrations/        # External application adapters and traces
│   │   ├── analytics/           # Overview and RAG/agent/performance analytics
│   │   ├── security/            # Adversarial findings and retest workflow
│   │   ├── regression/          # Release gates and regression policies
│   │   ├── reporting/           # Report generation and exports
│   │   ├── workspace/           # Settings, API keys, audit logs
│   │   └── orchestration/       # LangGraph workflow orchestration
│   ├── alembic/                 # Async migration environment + 0001_initial_schema
│   ├── alembic.ini
│   ├── tests/                   # Pytest suite: unit/, api/, integration/
│   ├── .env.example             # Environment template (placeholders only)
│   ├── pyproject.toml           # Single owner of backend dependencies and tool config
│   └── README.md                # Backend setup, API, configuration and quality guide
├── frontend/                    # Next.js + TypeScript + Tailwind CSS foundation
│   ├── src/app/                 # App Router shell (layout, page, global styles)
│   ├── src/components/          # ui/, layout/, shared/ reusable components
│   ├── src/features/            # Feature modules, one per product screen
│   ├── src/lib/                 # API client, shared types, formatters, hooks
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

## Architecture summary

### Backend

A single FastAPI **modular monolith** with clear module boundaries under `backend/src/modelbench/`:

- `api/v1/` — versioned HTTP routers for health, overview/analytics, models, applications, datasets, test suites, evaluators, experiments, executions, evaluations, comparisons, reports, human reviews, security findings, release gates, and workspace settings/API keys/audit logs. Route handlers stay thin and receive settings and database handles via dependency injection.
- `core/` — structured logging, exception handling and error envelope, request correlation middleware, and audit logging helpers.
- `database/` — async SQLAlchemy engine and session unit-of-work, declarative base and mixins, generic `BaseRepository`, and ORM models under `database/models/`.
- Domain services — `registry/`, `datasets/`, `suites/`, `evaluators/`, `experiments/`, `benchmarks/`, `integrations/`, `analytics/`, `security/`, `regression/`, `reporting/`, `workspace/`, `orchestration/`, and `workers/`.
- `alembic/` — async migration environment. Apply migrations with `uv run alembic upgrade head`.
- `main.py` — composition root; `create_app(settings, database=...)` builds an isolated app for tests, wires the database lifespan, and exposes the module-level `app` for Uvicorn.
- `config.py` — Pydantic Settings validated from `MODELBENCH_*` environment variables and `backend/.env`.

`GET /api/v1/ready` checks PostgreSQL connectivity and returns `503` when unavailable. Demo data can be seeded with `uv run python -m modelbench.cli seed-demo`.

Architectural rules: business logic stays out of route handlers; Pydantic schemas define API contracts; model providers are kept separate from application integrations; evaluators remain independent and composable; benchmark execution is separate from evaluation; no Redis/Celery/distributed infrastructure is introduced before it is needed.

See [`docs/architecture/backend.md`](docs/architecture/backend.md), [`docs/architecture/database.md`](docs/architecture/database.md) and [`backend/README.md`](backend/README.md).

### Frontend

Next.js App Router + TypeScript + Tailwind CSS 4 frontend wired to the backend API:

- `src/app/` — route pages, root layout, design tokens, and loading/error/not-found states. `/` redirects to `/overview`; all 17 canonical routes render their feature screen.
- `src/components/ui/` — reusable, domain-agnostic primitives (buttons, inputs, cards, tables, dialogs, tabs, toasts, form fields, states).
- `src/components/layout/` — responsive sidebar with live readiness status, top bar with working global search and real alerts, workspace selector, and mobile navigation drawer.
- `src/lib/` — typed API client (`api.ts`), shared types, formatters, navigation metadata, and data-fetching hook.
- `src/features/<feature>/` — full workflows for `overview`, `models`, `applications`, `datasets`, `test-suites`, `benchmark-studio`, `executions`, `comparisons`, `evaluators`, `rag-testing`, `agent-testing`, `security`, `performance`, `regression`, `human-review`, and `reports`, plus `settings`.

Authentication uses local users with server-side cookie sessions and fixed RBAC roles (`admin`, `qa_engineer`, `security_reviewer`, `viewer`). Development defaults to `MODELBENCH_AUTH_MODE=off` (synthetic local admin); production forces local auth with first-run setup at `/login` or optional bootstrap admin env vars. See [`docs/architecture/frontend.md`](docs/architecture/frontend.md) and [`frontend/README.md`](frontend/README.md).

### Design

Design artifacts are kept separate from application code: design-system references in `design/design-system/`, screen references in `design/reference-screens/`, and static assets in `design/assets/`. Screen references cover the 17 canonical screens; their tokens and shell guide the frontend foundation without being imported into production code.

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
uv run pytest                    # full suite, coverage threshold 40%
uv run pytest tests/api/ -v      # API tests
uv run pytest tests/unit/        # unit tests
uv run pytest tests/integration/ -v  # database, repository and Alembic migration tests
uv run alembic check             # ORM metadata vs migration state (needs PostgreSQL)
uv run ruff check .
uv run ruff format --check .
uv run mypy
```

Test layout: `backend/tests/unit/` (configuration, logging), `backend/tests/api/` (health, errors, middleware, platform API workflows), and `backend/tests/integration/` (sessions, transactions, repositories, Alembic upgrade/downgrade and PostgreSQL offline SQL). The automated suite uses SQLite (in-memory/temp files) and needs no PostgreSQL server.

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
| 3 | Provider engine: interface, registry, connectivity and prompt testing | Implemented |
| 4 | Dataset management: JSON/JSONL/CSV import, validation, immutable versions, test cases | Implemented |
| 5 | Benchmark execution engine: async experiments across models and applications | Implemented |
| 6 | Evaluation engine: deterministic and LLM-judge evaluators, human review calibration | Implemented |
| 7 | Advanced analytics: RAG, agents, security/red-team, performance and cost | Implemented |
| 8 | Quality management: release gates, reports, workspace settings, API keys, audit logs | Implemented |
| 9 | Frontend product screens wired to the API | Implemented |

## Production deployment

The backend and containers now enforce production controls:

- `MODELBENCH_API_AUTH_TOKEN` (32+ random chars) is **required** when `MODELBENCH_ENVIRONMENT=production`; production forces local user authentication (`MODELBENCH_AUTH_MODE=local`). Browsers use Argon2id-backed local accounts and `HttpOnly` session cookies; automation calls use the shared Bearer token (admin) or a role-scoped workspace API key (`mbk_...`). Only `/health`, `/ready`, `/auth/status|setup|login|demo|password-setup`, and `/access-requests/submit` are public.
- Local users and RBAC are enforced on every API route and in the UI: fixed roles `admin`, `qa_engineer`, `security_reviewer`, `viewer`; Settings, Access Requests, API keys, users and audit logs are admin-only. First-run setup creates the initial admin at `/login`; optional `MODELBENCH_ADMIN_EMAIL`/`MODELBENCH_ADMIN_PASSWORD` seed an admin when the users table is empty.
- Public account requests mirror QualityHub: `/login?request=1` (also `/request-access`) submits a pending request and posts it to the Slack incoming webhook when `MODELBENCH_SLACK_ACCESS_REQUEST_WEBHOOK_URL` (or `SLACK_ACCESS_REQUEST_WEBHOOK_URL`) is configured. Admins review, reject, or approve requests at `/access-requests`; approval provisions a local account with the requested role and a 24-hour single-use password-setting link (`/setup-password?token=...`). Email is sent through Resend when `MODELBENCH_RESEND_API_KEY`/`RESEND_API_KEY` is set, and the admin console always shows a copyable link fallback on failure or when email is not configured. The `backend/.env.example` documents all notification variables.
- Read-only demo view: the request-access screens include **View demo**, which signs visitors into an isolated demo viewer session (`viewer` role) and shows a persistent “Demo view · Read-only” banner in the workspace with create/edit/delete actions disabled. Demo access is opt-in via `MODELBENCH_DEMO_VIEWER_PASSWORD` (12+ chars; `DEMO_VIEWER_PASSWORD` alias accepted), which seeds/repairs a dedicated `demo-viewer@modelbench.local` viewer account; the email can be changed with `MODELBENCH_DEMO_VIEWER_EMAIL`. Viewer permissions are workspace-wide, so point public demos at sample/demo data rather than a private production workspace.
- API docs/OpenAPI are disabled in production; baseline security headers (including HSTS from the Next.js app) are sent by the API and Next.js.
- Docker Compose runs a one-shot Alembic migration service, healthchecks and non-root images, binds ports to `127.0.0.1`, and enables a per-client production rate limit (`MODELBENCH_RATE_LIMIT_PER_MINUTE`, default 120) plus failed-login throttling. Set `MODELBENCH_PROXY_SHARED_SECRET` on both the frontend and backend so browser traffic is keyed by the real client IP forwarded by the Next.js proxy rather than the proxy address.
- Docker images install from the workspace lockfile (`uv.lock` / `package-lock.json`); CI builds both images and smoke-tests the backend image.

See [`docs/operations/production-deployment.md`](docs/operations/production-deployment.md) for the deployment, secrets, backup/restore and rollback runbook, or [`docs/operations/free-deployment.md`](docs/operations/free-deployment.md) for a zero-cost Vercel + Render + Neon setup (`render.yaml` is included). Remaining for an internet-facing multi-tenant rollout: SSO/enterprise identity federation, multi-tenant isolation, edge TLS/WAF/rate limits, managed PostgreSQL backups and monitoring, and a reviewed data-retention policy.
