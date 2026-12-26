# ADR 0001: Monorepo layout and Python dependency ownership

- **Status:** Accepted
- **Date:** 2026-12-26
- **Deciders:** ModelBench AI engineering

## Context

ModelBench AI needs one repository that holds the FastAPI backend, the future
Next.js frontend, design references and architecture documentation, while
remaining a modular monolith. The repository must stay easy to run locally and
ready for incremental, phased delivery.

Two constraints shaped the Python tooling decision:

1. Backend dependencies must have a single clear owner and must not be duplicated
   across multiple configuration files.
2. The local Python virtual environment lives at the repository root as `.venv/`
   so editors and commands use one shared environment across the repository.

## Decision

1. **Three separated areas:** `backend/` (Python/FastAPI), `frontend/`
   (Next.js/TypeScript/Tailwind) and `design/` (design references), with
   cross-cutting documentation under root `docs/`.
2. **Backend owns Python dependencies:** all runtime, dev dependencies and tool
   configuration (pytest, coverage, Ruff, Mypy) live in `backend/pyproject.toml`.
   The repository-root `pyproject.toml` contains only the uv workspace
   declaration:

   ```toml
   [tool.uv.workspace]
   members = ["backend"]
   ```

3. **One workspace lockfile and environment:** `uv.lock` and `.venv/` live at the
   repository root because uv resolves workspaces at the workspace root. There is
   no `backend/uv.lock` or `backend/.venv`; having both would create competing
   dependency states.
4. **Version pin:** Python 3.12 is pinned once in root `.python-version`.
5. **Tests live with the backend package:** under `backend/tests/`, categorized
   by test type (`unit/`, `api/`, and later `integration/`, `providers/`,
   `evaluators/`, `security/`).
6. **Docs are root-level:** architecture under `docs/architecture/`, workflows
   under `docs/development/`, decisions under `docs/decisions/`.
7. **Design references stay separate:** `design/design-system/`,
   `design/reference-screens/`, `design/assets/`.
8. **No future-domain placeholders in backend code:** packages such as
   `providers/` or `evaluators/` are added only when real implementations exist.

## Alternatives considered

- **Standalone backend project with `backend/pyproject.toml` and `backend/uv.lock`.**
  Simpler in isolation, but `uv sync` would create `backend/.venv`, splitting the
  environment from the root `.venv` and from editor configuration. Rejected.
- **Root project with `src/` and `tests/` at repository root.** Avoids a backend
  folder but mixes Python with frontend/design areas and makes a true monorepo
  layout harder to maintain. Rejected.
- **Duplicate dependency configs at root and backend.** Rejected: violates single
  ownership and risks divergent versions.

## Consequences

- Running `uv sync`, `uv run pytest`, `uv run uvicorn ...`, Ruff or Mypy from
  `backend/` uses the root `.venv/` and the root workspace lockfile.
- Dependency changes are made from `backend/` (`uv add ...`, `uv remove ...`) and
  update the root `uv.lock`.
- If the backend later needs an independent deployment lockfile detached from the
  monorepo workspace, this ADR should be superseded with a migration decision.
