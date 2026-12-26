# Local Development

## Prerequisites

- Python 3.12 (pinned in `.python-version`)
- [uv](https://docs.astral.sh/uv/) for Python environments and dependencies
- Node.js 20.9+ and npm for the frontend
- PostgreSQL for running the backend and migrations (not required for the automated test suite, which uses SQLite)

## Repository layout

| Path | Purpose |
| --- | --- |
| `backend/` | FastAPI backend, Python project, SQLAlchemy models, Alembic migrations, tests |
| `frontend/` | Next.js + TypeScript + Tailwind foundation |
| `design/` | Design-system artifacts, reference screens, assets |
| `docs/` | Architecture, development and decision documentation |
| `spec.md` | Product and technical specification |

## Backend setup and startup

Start PostgreSQL locally (Docker example):

```bash
docker run -d --name modelbench-postgres \
  -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=modelbench \
  -p 5432:5432 postgres:16-alpine
```

Set `MODELBENCH_DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/modelbench`
in `backend/.env`, then run from `backend/`:

```bash
cd backend
cp .env.example .env
uv sync
uv run alembic upgrade head
uv run uvicorn modelbench.main:app --reload
```

`backend/` is the only member of the uv workspace declared in the repository-root
`pyproject.toml`. `uv sync` resolves the workspace lockfile at `uv.lock` and
installs into the shared root `.venv/`.

Open:

- Swagger UI: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/api/v1/health>
- Readiness: <http://127.0.0.1:8000/api/v1/ready> (pings PostgreSQL; `503` when unavailable)

### Database migrations

Run from `backend/`:

```bash
uv run alembic upgrade head                          # apply all revisions
uv run alembic current                               # current revision
uv run alembic check                                 # detect model/migration drift
uv run alembic downgrade -1                          # revert one revision
uv run alembic revision --autogenerate -m "message"  # create a new revision
```

Alembic resolves the database URL in this order: `-x url=<url>`, the
`MODELBENCH_DATABASE_URL` environment variable, then `Settings().database_url`
from `backend/.env`. The initial revision `0001_initial_schema` creates
`models`, `datasets`, `dataset_versions`, `test_cases`, `experiments`,
`experiment_targets` and `executions`. Applied migrations are immutable; always
add a new revision. See [`../architecture/database.md`](../architecture/database.md).

Environment variables are documented in [`../../backend/README.md`](../../backend/README.md#configuration).
Local secrets belong in `backend/.env`, which is git-ignored. Never commit real
credentials; `.env.example` contains placeholders only.

## Backend tests and quality checks

Run from `backend/`:

```bash
uv run pytest
uv run pytest tests/api/test_health.py -v
uv run pytest tests/integration/ -v      # database, repository and migrations (SQLite)
uv run pytest --no-cov
uv run ruff check .
uv run ruff format --check .
uv run mypy
```

Test layout:

```text
backend/tests/
├── conftest.py        # Shared FastAPI/HTTPX and in-memory SQLite Database fixtures
├── unit/              # Pure unit tests (configuration, logging)
├── api/               # ASGI API tests (health/readiness, errors, middleware)
└── integration/       # Database sessions, repositories and Alembic migrations
```

Later steps add `providers/`, `evaluators/` and `security/` under
`backend/tests/` alongside the modules they cover. The automated suite needs no
PostgreSQL server: API and repository tests use in-memory SQLite and migration
tests use temporary SQLite files plus PostgreSQL offline SQL generation.

## Frontend setup and startup

Run from `frontend/`:

```bash
cd frontend
npm install
npm run dev          # http://localhost:3000
```

Quality and production checks:

```bash
npm run build
npm run start
npm run typecheck
```

## Dependency management

- **Python:** `backend/pyproject.toml` is the single owner of backend
  dependencies and tool configuration. Its dev dependencies live in the `dev`
  dependency group.
- **Lockfile and environment:** the repository-root `pyproject.toml` only
  declares the uv workspace member (`backend`). The root `uv.lock` is the
  workspace lockfile and the root `.venv/` is the shared environment.
- **Add or remove Python dependencies:** run `uv add <package>` or
  `uv remove <package>` from `backend/`. Do not edit `uv.lock` by hand and do not
  run `uv lock --upgrade` for unrelated work.
- **Frontend:** `frontend/package.json` owns frontend dependencies and
  `frontend/package-lock.json` is the committed lockfile.

## Documentation and design conventions

- Architecture notes: `docs/architecture/`
- How-to and workflow docs: `docs/development/`
- Architecture Decision Records: `docs/decisions/` (one numbered Markdown file per decision)
- Design references: `design/design-system/`, `design/reference-screens/`, `design/assets/`
- Root `README.md` is the project entry point; `backend/README.md` is the backend reference.
