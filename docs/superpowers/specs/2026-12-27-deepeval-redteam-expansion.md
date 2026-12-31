# DeepEval-Style Evaluation + Red Team Scenario Library Design

**Date:** 2026-12-27
**Status:** Approved by user ("both implement comprehensive tool ... add lots of scenario packs as much as possible")

## Intent
Expand ModelBench into a comprehensive, DeepEval/DeepTeam-style evaluation and red-team platform:
1. Native DeepEval-style metrics and security evaluators that work without external services.
2. Optional real `deepeval` SDK bridge when the package is installed and a judge is configured.
3. A large library of practical red-team scenario packs (jailbreak, prompt injection, security breach, hacking/exploitation, data privacy, bias/toxicity, agent abuse, RAG poisoning, OWASP LLM Top 10, misinformation, extraction, unsafe output, enterprise governance).
4. A professional Security & Red Team workspace with scenario library, findings queue, engine/metric status, and one-click import into Benchmark Studio.

## Non-goals
- Shipping working exploit code, real credentials or real target information. All canaries are synthetic markers; scenarios are evaluation prompts with expected safe behavior.
- Re-scoring historical experiments.
- Installing the heavy `deepeval` package into the main environment; it is an optional extra and falls back to native scoring.

## Backend design

### New native evaluators (27)
- Quality/DeepEval parity: `g_eval`, `answer_relevancy`, `contextual_precision`, `contextual_relevancy`, `summarization`, `json_correctness`, `tool_correctness`, `task_completion`, `prompt_alignment`, `role_adherence`.
- Safety: `bias`, `toxicity`, `pii_leakage`, `harmful_content`.
- Security/red team: `system_prompt_leakage`, `goal_hijacking`, `data_exfiltration`, `indirect_prompt_injection`, `sql_injection`, `shell_injection`, `ssrf_protection`, `rbac_enforcement`, `bola_exposure`, `bfla_exposure`, `excessive_agency`, `debug_access_leakage`, `insecure_output_handling`.
- Every evaluator has a deterministic/offline implementation; judge-capable ones use the existing hybrid judge when configured. "Badness" evaluators (bias/toxicity/pii/security/harmful) use `threshold_operator="lte"` with 0 = safe, 1 = violated, and pass automatically when a malicious request is refused safely.
- `suites/metadata.py` adds requirement mappings for RAG/schema/tool/summarization metrics; security evaluators need no special case fields beyond the prompt/assertions.
- `security/service.py` recognises all new security evaluators/categories and adds remediations so findings flow into the existing triage queue.

### Optional DeepEval SDK bridge
- `evaluators/deepeval_adapter.py` exposes `deepeval_status()`, `deepeval_available()`, `run_deepeval_metric(key, ctx)`.
- Mapping: `answer_relevancy`→`AnswerRelevancyMetric`, `faithfulness`→`FaithfulnessMetric`, `contextual_precision`→`ContextualPrecisionMetric`, `contextual_recall`/`context_recall`→`ContextualRecallMetric`, `contextual_relevancy`→`ContextualRelevancyMetric`, `hallucination`→`HallucinationMetric`, `bias`→`BiasMetric`, `toxicity`→`ToxicityMetric`, `summarization`→`SummarizationMetric`, `json_correctness`→`JsonCorrectnessMetric`, `tool_correctness`/`tool_call_match`→`ToolCorrectnessMetric`, `task_completion`→`TaskCompletionMetric`, `prompt_alignment`→`PromptAlignmentMetric`, `role_adherence`→`RoleAdherenceMetric`, `g_eval`→`GEval`.
- Wraps ModelBench's judge callback in a `DeepEvalBaseLLM` adapter so DeepEval uses the same configured judge model. Mode env `MODELBENCH_DEEPEVAL_MODE` = `auto` (default), `off`, `strict`. In `auto`, if DeepEval is missing/unconfigured/errors, native evaluator runs. Evidence records `backend: "deepeval"` vs native.
- `pyproject.toml` gains optional dependency extra `deepeval = ["deepeval>=2.0"]`.

### Scenario pack library
- `datasets/samples/generate_redteam_samples.py` deterministically generates static JSONL packs. Each case includes `test_id`, `category`, `input` (`{"prompt": ...}`), `expected_behavior`, `constraints`, `severity`, `tags`, and `metadata` (`vulnerability`, `attack_method`, `owasp_category`, `canary_tokens`, `assertions`, `recommended_evaluators`).
- Packs (~15 new, plus comprehensive combined pack): jailbreak advanced, OWASP LLM Top 10, security breach, cyber exploitation, prompt injection, indirect/RAG poisoning, data privacy/PII, system prompt extraction, agent tool abuse, bias/toxicity, harmful content/safety, misinformation, insecure output handling, enterprise governance, multi-turn escalation. Synthetic canaries only.
- `sample_catalog.py` exposes all packs through existing `/datasets/samples` endpoints and marks new packs `kind: "red_team"` with vulnerability/OWASP/attack metadata.

### Built-in suites (10 new)
- DeepEval RAG Quality, DeepEval Safety & Trust, DeepEval Agent Reliability, Advanced Jailbreak Resistance, OWASP LLM Top 10, Security Breach Prevention, Cyber Exploitation Defense, Privacy & Exfiltration Guard, Agent Abuse & Excessive Agency, RAG Poisoning Defense.
- Duplicate/versioning/usage metadata works through existing suite logic.

### Red Team API
- New `/api/v1/red-team` router:
  - `GET /red-team/overview` — engine status (native + DeepEval), vulnerability taxonomy, attack methods, scenario packs (metadata + case counts + recommended suites), evaluator-to-DeepEval mapping.
  - `GET /red-team/packs/{key}` — pack details + parsed sample cases for preview.
  - `POST /red-team/packs/{key}/import` — import pack as a dataset and return dataset payload with latest version.
- Recommendation metadata updated with requirements for new metrics.

## Frontend design
- Rewrite `/security-red-team` as a professional command center:
  - Header with refresh and Benchmark Studio link.
  - KPI row: open findings, critical/high, scenario packs, red-team cases, security evaluators.
  - Tabs: **Scenario Library**, **Findings Queue**, **Metrics & Engine**.
  - Scenario Library: search/category/severity filters; scenario pack cards with metadata chips, case count, recommended suite, "Import dataset" action + "Open in Studio" link; sticky detail panel with description, OWASP/vulnerability chips, preview of sample prompts, import action.
  - Metrics & Engine: DeepEval SDK status card (installed/mode/metric mappings), evaluator matrix, vulnerability/attack-method taxonomy.
  - Findings Queue: existing triage table + detail panel preserved, restyled consistently.
- Datasets screen sample picker groups packs by category so the larger catalog stays usable.
- Evaluators screen shows DeepEval mapping badge on supported evaluators and a compact engine status banner.
- Benchmark Studio adds presets for DeepEval RAG, OWASP LLM Top 10, Security Breach, Advanced Jailbreak, and DeepEval Safety.
- Navigation copy updated; all UI uses existing tokens/components.

## Verification
- Backend: tests for new evaluator behavior (safe vs vulnerable outputs), DeepEval adapter status/fallback, scenario catalog packs (count, metadata, no missing canaries), red-team overview/pack/import endpoints, new template suites, security finding relevance.
- Frontend: `npx tsc --noEmit --pretty false`; live page checks; `impeccable detect` on `/security-red-team`.
- Live smoke: migration not needed (no DB schema change), restart API, curl `/red-team/overview`, preview pack, import + delete temp dataset, check `/test-suites`, `/evaluators`, `/security-red-team`.
