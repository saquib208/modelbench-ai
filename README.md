# ModelBench AI

ModelBench AI is an open-source AI Quality Engineering platform for testing, evaluating, benchmarking, comparing, and monitoring foundation models, RAG pipelines, agents, and complete AI applications.

This repository is being delivered in phases as defined in [`spec.md`](spec.md). **Phase 1 — Project Foundation** is implemented in [`backend/`](backend/README.md); later phases have not been started.

## Repository layout

```text
modelbench-ai/
├── spec.md                  # Product and technical specification (source of truth)
├── README.md                # Repository overview
├── pyproject.toml           # uv workspace root
├── uv.lock                  # Workspace lockfile
├── .python-version          # Python version pin (3.12)
├── .venv/                   # Shared root virtual environment (created by uv, git-ignored)
├── backend/                 # FastAPI backend (Python 3.12, uv workspace member)
│   ├── src/modelbench/      # Application package
│   ├── tests/               # Pytest suite
│   ├── docs/                # Backend architecture and engineering notes
│   ├── .env.example         # Environment configuration template
│   ├── pyproject.toml       # Backend dependencies and tool configuration
│   └── README.md            # Backend setup, usage, and quality commands
├── frontend/                # Reserved for the Next.js frontend (Phase 9)
└── design/                  # Reserved for design artifacts
    ├── design-system/
    ├── dashboard/
    ├── models/
    ├── benchmark-studio/
    ├── executions/
    └── applications/
```

`frontend/` and `design/` are placeholders for later phases. No Next.js application or dashboard exists yet.

The Python project is a uv workspace member in `backend/`. Running `uv sync` from `backend/` (or the repo root) resolves the workspace lockfile and installs everything into the single root `.venv/`.

## Quick start (backend)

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

See [`backend/README.md`](backend/README.md) for environment variables, testing, linting, type checking, and architecture details.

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
