# Test Suites Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement task-by-task.

**Goal:** Turn Test Suites into a guided, metadata-backed suite library that explains fit and launches Benchmark Studio with the chosen suite.

**Architecture:** Backend adds immutable `test_suite_versions`, derives usage/last-run metadata from experiments, builds dataset field profiles and compatibility recommendations from existing dataset cases, and exposes them through enriched suite responses plus two endpoints. Frontend rewrites the suite library/detail/builder around those fields and pre-fills Benchmark Studio via URL query parameters.

**Tech Stack:** FastAPI, SQLAlchemy async, Alembic, Pydantic; Next.js React client components, TypeScript, Tailwind tokens.

**Spec:** `docs/superpowers/specs/2026-12-27-test-suites-redesign.md`

## Global Constraints
- Built-in templates must remain immutable (no edit/delete) and expose an immutable version snapshot.
- Do not change experiment execution/scoring semantics.
- All new UI copy must explain fit in plain language and use existing palette/typography/spacing tokens.
- Do not commit without user confirmation.

## Review Focus
- Older custom suites with no `test_suite_versions` rows must still load/update and gain history on first change.
- Datasets with zero or missing fields must never be marked compatible for suites requiring those fields.
- Experiments using a template directly and experiments using cloned suites must map usage to the correct suite id.
- Suite last-run status must distinguish created/not-run, running, passed, failed, incomplete/needs-review, error, cancelled.
- Benchmark Studio URL prefill must work for built-in template ids and custom suite UUIDs and must not override user changes after initial load.

---

### Task 1: Backend metadata foundation
**Files:** Create `backend/src/modelbench/database/models/suites.py` addition `TestSuiteVersion`; modify `database/models/__init__.py`; create `alembic/versions/0003_suite_versions.py`; update `tests/integration/test_migrations.py`.

- [x] Add model + migration and update expected migration head/table list.
- [x] Run migration test.

### Task 2: Suite requirements, profiles, recommendations, usage and versions
**Files:** Create `backend/src/modelbench/suites/metadata.py`, `backend/src/modelbench/suites/versions.py`; modify `suites/templates.py`, `suites/service.py`, `api/v1/test_suites.py`.

- [x] Add version snapshot helpers and template snapshots.
- [x] Persist versions on create/duplicate/update; lazy legacy snapshot on first update.
- [x] Add derived usage/last-run, data requirements, recommendation and versions responses.
- [x] Add `/recommendations` and `/{identifier}/versions` endpoints (recommendations before `/{identifier}`).

### Task 3: Backend tests
**Files:** Create `backend/tests/api/test_suite_metadata.py`.

- [x] Cover template immutability snapshot, dataset profile/recommendations, custom version history, experiment usage/last-run/report link.
- [x] Run targeted pytest.

### Task 4: Frontend API + Test Suites workspace rewrite
**Files:** Modify `frontend/src/lib/api.ts`; rewrite `frontend/src/features/test-suites/test-suites-screen.tsx`; optionally split helpers into `frontend/src/features/test-suites/suite-view.ts` + `suite-builder.tsx`.

- [x] Add API methods.
- [x] Build Recommended/All/Custom tabs, filters, dataset selector, enriched cards, decision panel, version history, guided builder.
- [x] Add Use in Studio links.

### Task 5: Benchmark Studio prefill + navigation copy
**Files:** Modify `frontend/src/features/benchmark-studio/benchmark-studio-screen.tsx`, `frontend/src/lib/navigation.ts`.

- [x] Read `suite_id` and `dataset_version_id` from URL once after load and apply suite/preset/dataset.
- [x] Update navigation description.

### Task 6: Verification and live smoke
- [x] `pytest` targeted backend tests.
- [x] `npx tsc --noEmit --pretty false`.
- [x] `impeccable detect`.
- [x] Apply migration to live DB, restart/reload backend as needed, curl endpoints and frontend page.
