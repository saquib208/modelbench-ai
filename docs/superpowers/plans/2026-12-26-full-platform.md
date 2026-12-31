# ModelBench AI — Full Platform Implementation Plan

> **For agentic workers:** Execute inline task-by-task, keeping the suite green after every module. Steps use checkbox syntax.

**Goal:** Implement the full ModelBench AI product defined in `spec.md`: provider engine, datasets, suites, benchmark execution, evaluation and gates, LangGraph orchestration, external integrations, advanced suites (RAG/agent/security/performance/regression/human review), reporting, the 17-screen dashboard, and deployment/CI assets.

**Architecture:** Extend the existing FastAPI modular monolith and Next.js App Router frontend. Domain modules live under `backend/src/modelbench/<domain>/`, expose services + repositories, and are wired through `backend/src/modelbench/api/v1/`. PostgreSQL is the production store (SQLite in tests). Model providers use a common HTTPX-backed interface. Benchmark orchestration uses a LangGraph state graph around a bounded-concurrency executor. The frontend consumes `/api/v1` through a typed client and replaces placeholders with real data-backed workflows.

**Tech Stack:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic, HTTPX, LangGraph/LangChain Core, pytest; Next.js 16, React 19, TypeScript strict, Tailwind CSS 4, Recharts.

**Spec:** `spec.md`

## Global Constraints

- Never store raw API keys or secrets in the database or API responses; persist only credential environment-variable references.
- Never fabricate token counts, costs, scores, or health status. Missing provider usage is `null`; costs are labelled estimated.
- Preserve workspace isolation fields and additive migrations; do not edit `0001_initial_schema`.
- Pass `pytest` with ≥90% coverage, `ruff check .`, `ruff format --check .`, `mypy`, frontend `npm run typecheck`, and `npm run build`.
- All API errors use the existing `{"error": {code, message, details}}` envelope.

## Review Focus

- Provider timeouts, retries, and non-JSON error bodies must normalize into a single error shape and never leak credentials.
- Dataset versions become immutable once referenced by an experiment; attempted edits must fail clearly.
- Duplicate experiment runs / duplicate execution rows must not create duplicate results; cancellation must preserve partial results.
- Hard gates (critical severity / security / privacy) must override weighted scores; evaluator errors must not be recorded as model failures.
- External endpoints and imports must block SSRF targets (cloud metadata, private networks) and oversized/invalid payloads.

---

### Task 1: Schema, migration 0002, settings
**Files:** `database/models/{registry,datasets,executions,integrations,evaluations,reporting}.py`, `alembic/versions/0002_full_platform.py`, `config.py`, tests.
- Add `ApplicationIntegration`, `TestSuite`, `Evaluation`, `HumanReview`, `Report`, `WorkflowRun`, `WorkflowEvent`; add `Experiment.summary`; extend `ModelRecord` metadata if needed.
- Add settings: `allowed_endpoint_hosts`, `allow_private_endpoints`, `max_import_bytes`, `default_timeout_seconds`.
- Migration must upgrade/downgrade on SQLite and emit PostgreSQL SQL.

### Task 2: Provider engine
**Files:** `providers/{base,schemas,registry,ollama,openai,anthropic,gemini,service}.py`, `api/v1/models.py`, tests.
- Common `ModelRequest`/`ModelResponse`/`ConnectionResult` schemas; HTTPX adapters for Ollama, OpenAI, NVIDIA, OpenRouter, Claude/Anthropic, Gemini, custom OpenAI-compatible.
- Normalized `ProviderError` with retryability; nullable usage; preserve provider metadata/tool calls.
- Models CRUD + connection test endpoint.

### Task 3: Dataset management
**Files:** `datasets/{schemas,validators,importer,repository,service}.py`, `api/v1/datasets.py`, golden datasets, tests.
- JSON/JSONL/CSV parsing with actionable errors, canonical content hash, immutable used versions, test-case CRUD/filtering, cloning/export.

### Task 4: Test suites
**Files:** `test_suites/{schemas,templates,service,repository}.py`, `api/v1/test_suites.py`, tests.
- Built-in templates for factual, reasoning, instruction, hallucination, relevance, schema, consistency, RAG retrieval/faithfulness, tool/agent, security/privacy, performance/cost, multilingual, regression; custom suites CRUD.

### Task 5: Evaluators and scoring
**Files:** `evaluators/{base,schemas,registry,exact_match,rule_based,schema,semantic,faithfulness,relevance,safety,tool_call,llm_judge}.py`, `benchmarks/{scoring,cost}.py`, tests.
- Evaluator registry with versioned outputs/evidence/threshold; deterministic evaluators plus optional LLM judge provider hook.
- Weighted scoring, hard gates that override score, latency/token/cost metrics.

### Task 6: Experiments, runner, comparisons
**Files:** `experiments/{schemas,repository,service}.py`, `benchmarks/{runner,executor,comparator}.py`, `api/v1/{experiments,evaluations}.py`, tests.
- Experiment creation validation + frozen config, idempotent execution rows, bounded concurrency, retries, timeouts, cancellation, partial results.
- Persist evaluations, summary metrics/gates; comparison with mismatch warnings; human review endpoint.

### Task 7: LangGraph orchestration
**Files:** `orchestration/{state,benchmark_graph}.py`, tests.
- Compile a LangGraph benchmark workflow (validate → execute → evaluate → aggregate → report) with conditional routing for provider failure/cancel/gate failure; record `WorkflowRun`/`WorkflowEvent`; isolate threads by experiment/run.

### Task 8: External application integrations
**Files:** `integrations/{base,schemas,registry,rest,openai_compatible,instrumentation,service}.py`, `api/v1/applications.py`, tests.
- Applications CRUD + test-connection + test-run; REST/OpenAI-compatible adapters; SDK-style trace ingestion endpoint with configurable redaction; SSRF endpoint validation.

### Task 9: Reports, overview, dashboard APIs
**Files:** `reporting/{report_generator,export}.py`, `api/v1/{reports,overview}.py`, tests.
- JSON/CSV report generation/download; overview aggregates derived only from persisted data.

### Task 10: Frontend application screens
**Files:** `frontend/src/lib/api.ts`, types, feature modules under `src/features/`, all 17 route pages, shared data components.
- Implement real data-backed Overview, Models, Applications, Datasets, Test Suites, Benchmark Studio, Executions, Comparisons, Evaluators, RAG, Agent, Security, Performance/Cost, Regression Gates, Human Review, Reports, Settings.
- Keep design tokens/shell, loading/error/empty states; no hard-coded production metrics.

### Task 11: Deployment, worker, CI, documentation
**Files:** `backend/src/modelbench/workers/benchmark_worker.py`, `backend/src/modelbench/cli.py`, `Dockerfile`s, `docker-compose.yml`, `.github/workflows/ci.yml`, tests, docs/README updates.
- Local worker polling/claiming jobs, Dockerfiles, compose with PostgreSQL, CI workflow, seed/example scripts.

### Task 12: End-to-end verification
- Backend: pytest, ruff check, ruff format --check, mypy.
- Frontend: typecheck, build, route/browser smoke checks against a live backend.
