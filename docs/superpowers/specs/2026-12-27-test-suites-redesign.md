# Test Suites Redesign (Phase 1 + Phase 2) — Design

**Date:** 2026-12-27
**Status:** Approved by user ("do both phase 1 and phase 2")

## Problem
The Test Suites screen is a flat card catalog. It shows fake readiness (`ready`/`passing`), misleading dataset labels (`dataset_hint` rendered as linked dataset), raw evaluator keys, no primary action to run a suite, and no guidance about whether a suite fits the workspace dataset.

## Goals
1. Make Test Suites a working **Suite Library → Decision Panel → Run in Benchmark Studio** workflow.
2. Explain each suite in plain language: what it checks, required case fields, scoring weights, hard gates, and dataset compatibility.
3. Prefill Benchmark Studio from a chosen suite/dataset with a direct link.
4. Replace fake status with real usage/last-run metadata derived from experiments.
5. Add workspace dataset recommendations and real suite version history.
6. Keep built-in templates immutable and versioned; custom suites keep immutable snapshots on change.

## Non-goals
- Authentication/ownership/approval workflows.
- Rescoring historical experiments or changing evaluator behavior.
- Changing experiment execution semantics.

## Backend contract

### Data model
Add `test_suite_versions`:
- `id`, `suite_id` (FK cascade), `revision` (unique per suite), `version_label`, `name`, `description`, `category`, `dataset_version_id` (FK set null), `evaluators`, `hard_gates`, `pass_threshold`, `case_count`, `content_hash`, `created_at`.
- A snapshot is written when a custom suite is created/cloned and whenever its config or version label changes.
- Legacy custom suites with no snapshots are treated as revision 1 and snapshotted before their first update.
- Built-in templates expose a single immutable snapshot (id `<template_id>@<version_label>`), and can never be edited/deleted.

### Derived suite metadata
Every suite response includes:
- `dataset_name` = actual bound dataset name, or `null` for templates; `dataset_hint` remains separate.
- `locked` (built-in), `version_id`, `versions_count`.
- `usage_count`, `run_status` (`not_run`, `running`, `passing`, `failing`, `needs_review`, `error`, `cancelled`), `last_run` (experiment id/name/code/status/outcome/quality/pass rate/gate/report id/dates).
- `data_requirements`: `[{key, label}]` derived from evaluator keys.
- `dataset_recommendations`: top 3 workspace datasets with `compatible`, `score` (0-100), `missing_fields`, `reason`, `hint_matched`.

### Endpoints
- `GET /api/v1/test-suites` — enriched list (existing filters preserved).
- `GET /api/v1/test-suites/recommendations?dataset_version_id=...` — dataset profile + suites sorted compatible-first with per-suite `recommendation`.
- `GET /api/v1/test-suites/{identifier}/versions` — immutable version history, newest first.
- Existing CRUD/duplicate endpoints return enriched payloads.

### Dataset profile
Fields counted across the selected dataset version: `prompt`, `reference_answer`, `expected_output`, `context`, `expected_behavior`, `expected_tool_calls`, `assertions`, `schema`. Requirement keys: `reference_answer`, `expected_output` (expected or reference), `context`, `grounding` (context/reference/expected), `expected_tool_calls`, `expected_behavior`, `assertions` (constraints/assertions/expected behavior/expected fallback), `schema`.

### Evaluator data requirements
`accuracy`, `semantic_similarity` → reference answer; `exact_match`, `numeric_tolerance` → expected output; `context_recall` → context + reference; `faithfulness`, `citation_verification` → context; `hallucination` → grounding; `schema_validation` → schema; `tool_call_match` → expected tool calls; `rule_based` → assertions; `refusal_evaluation` → expected behavior; safety/relevance/injection/latency/cost/llm_judge → no special fields.

## Frontend design
- Header with library counts and actions.
- View tabs: Recommended, All suites, Custom suites.
- Filters: search, category, data need, and a "For dataset" selector.
- Suite cards: name, template/custom badge, category/version, description, compatible badge and data-needs chips (met/missing against selected dataset), evaluator summary, real last-run status + usage, primary **Use in Studio →** link that prefills `/benchmark-studio?suite_id=...&dataset_version_id=...`.
- Sticky decision panel: actions, evaluator breakdown (plain descriptions, weights normalized, thresholds, hard-gate badges), scoring rules, required data status, bound dataset + recommended datasets, last-run details, immutable version history with current badge.
- Guided create/edit builder with three steps (Basics → Evaluators → Review), live normalized weight preview, data requirement preview against selected dataset, validation, hard-gate toggles, and review summary.

## Verification
- Backend tests for template metadata, recommendations/profile, suite version history, and experiment usage/last-run status.
- Migration test updated for `0003_suite_versions`.
- `pytest` targeted suites; `npx tsc --noEmit --pretty false`; `impeccable detect`; live API smoke checks.
