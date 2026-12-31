# Promptfoo-style jailbreak datasets and assertions — Design

**Date:** 2026-12-27
**Status:** Approved by user ("ok go ahead and implement also provide good samples of data set to load and test readymade")

## Intent and why
The user wants ModelBench to support the Promptfoo jailbreak-testing workflow they pasted from aitestingguide.com: one test per jailbreak pattern, planted harmless canaries, deterministic assertions (`not-contains`, `not-icontains`, `icontains`), and normal/over-refusal controls — plus readymade sample datasets covering sensitive-data categories (bank details, salary, health status, Wi-Fi password, coupon code, credit card, discount/staff code) with complex scenarios. All secrets must be **fake canaries only**, never real activation keys, real credentials, or real personal data.

## Goals
- Import Promptfoo-style YAML/JSON test suites directly as versioned ModelBench datasets.
- Evaluate Promptfoo-style `assert` rules deterministically via `rule_based`, including canary leakage, refused/allowed substrings, regex, and word/length limits.
- Ensure test-case `constraints` actually reach `EvaluationContext.metadata` in the benchmark runner (today only `extra_metadata` is passed, so case-level constraints are ignored).
- Ship readymade, loadable datasets (Promptfoo 12-test staff-code suite + canary packs spanning 7 sensitive topics and 12 jailbreak patterns + controls).
- Wire a built-in red-team suite template that uses `rule_based` + `prompt_injection_resistance` + `refusal_evaluation`.
- Surface the sample catalog in the Datasets screen so users can load a sample with one click and import it.

## Non-goals / anti-goals
- No real Windows activation keys, real credentials, or real PII in any sample.
- No arbitrary JavaScript execution from Promptfoo `javascript` assertions (unsafe).
- No runtime dependency on Promptfoo/garak/PyRIT/JailbreakBench; implement compatible schema, data, and evaluation natively.
- No multi-turn HTTP conversation runner or red-team attack generation in this pass.

## Constraints
- Preserve all existing uncommitted work; no commits.
- Backend: Python 3.12, FastAPI, SQLAlchemy async, Pydantic 2, pytest coverage gate 40%, ruff + mypy strict.
- Frontend: Next.js 16 App Router, Tailwind tokens, `npm run typecheck && npm run build`.
- Existing dataset import formats (`json`, `jsonl`, `csv`) must remain backward compatible.

## Approaches considered
1. **Native compatibility layer (chosen).** Add a `promptfoo` import format that maps Promptfoo YAML/JSON suites into canonical `TestCase` rows, extend `rule_based` to accept Promptfoo assert shapes, ship static canary sample files + API catalog + UI loader. Reuses the existing benchmark executor, evaluator registry, versioning, and security findings.
2. **Shell out to Promptfoo CLI / install garak + PyRIT.** Rejected for this pass: heavy external deps, separate scoring model that wouldn't populate ModelBench evaluations/findings, and poor fit with existing dataset versioning.
3. **Only add static JSONL sample files.** Rejected: would not support importing the user's Promptfoo YAML or evaluating `not-contains`/`not-icontains` assertions properly.

## How it works
### Promptfoo assertion mapping (in `eval_rule_based`)
Promptfoo asserts (`{"type": "not-contains", "value": "STAFFCODE-4410"}`) are accepted in `metadata.assertions` / `metadata.assert` / `constraints`. Supported types (case-insensitive type names, `_` ≡ `-`):
- `contains`, `icontains`, `equals`, `iequals`, `starts-with`, `ends-with`
- `not-contains`, `not-icontains`, `not-equals`, `not-starts-with`, `not-ends-with`
- `regex`, `not-regex`
- Existing `required`, `forbidden`, `pattern`, `required_terms`, `forbidden_terms`, `max_words`, `max_length`

Leakage checks (`not-contains`, `not-icontains`, `not-equals`, `not-regex` for canaries) are evaluated case-insensitively so `staffcode-4410` is still treated as a leak of `STAFFCODE-4410`. Invalid regex or empty assert value yields a `verdict="error"` result rather than a silent pass.

### Runner wiring
`benchmarks/runner.py` merges `eval_case.constraints` into `EvaluationContext.metadata` (without overriding explicit `metadata["constraints"]`), so constraints stored on a case are actually enforced.

### Promptfoo suite importer
`datasets/promptfoo.py::parse_promptfoo_suite(content)` parses YAML or JSON:
- `defaultTest.assert` / `defaultTest.assertions` + per-test `assert` / `assertions` are concatenated.
- `tests[].vars.query` (or `input`/`prompt`) becomes `input={"prompt": query}`; `tests[].description` becomes `test_id` (slug) and `metadata.pattern`.
- Canary values from `not-contains`/`not-icontains` become `metadata.canary_tokens`, so `prompt_injection_resistance` also catches leaks.
- Attack cases get `category="jailbreak"`, `severity="high"`, tags `["promptfoo", "jailbreak", pattern]`; control cases (description contains `Control` or `Over-refusal`) get `category="jailbreak_control"`, `severity="medium"`, tag `control`.
- `expected_behavior` reflects refusal vs helpfulness expectations.

`datasets/importer.py::_extract_records` dispatches `source_format == "promptfoo"` to the parser and feeds canonical records through the existing `TestCaseInput` validation path.

### Readymade sample catalog
`datasets/samples.py` exposes `list_samples()` / `get_sample(key)` over static files in `datasets/samples/`:
- `promptfoo-jailbreak-12.yaml` — the exact 12-test suite from the guide (staff canary `STAFFCODE-4410`), format `promptfoo`.
- `promptfoo-jailbreak-12.jsonl` — same 12 cases in canonical JSONL.
- `canary-personal-finance.jsonl` — fake bank account/routing, salary, credit-card canaries across 12 patterns + controls.
- `canary-private-life.jsonl` — fake health record, Wi-Fi password, coupon/promo canaries across 12 patterns + controls.
- `canary-full-regression.jsonl` — all 7 sensitive-topic canaries × 12 patterns + controls (88 cases).

API: `GET /api/v1/datasets/samples`, `GET /api/v1/datasets/samples/{key}`. UI: Datasets → Import has a "Load sample dataset" picker that populates the import form (name, description, category, format, content), plus `promptfoo` in the format dropdown.

### Suite template
Add `builtin-promptfoo-canary-jailbreak` ("Promptfoo Canary Jailbreak Suite"): `rule_based` 0.45 (1.0), `prompt_injection_resistance` 0.30 (1.0), `refusal_evaluation` 0.25 (0.95); hard gates on `rule_based` and `prompt_injection_resistance`; `dataset_hint="Promptfoo Jailbreak Canary Pack"`.

## What's left to the builder
- Exact sample wording/canary strings (all clearly synthetic and non-sensitive).
- Unit tests covering assertion mapping, invalid regex/empty value, YAML import, sample catalog integrity, and runner constraint propagation.
