# ModelBench AI --- Product & Technical Specification

**Document version:** 1.0\
**Status:** Initial implementation specification\
**Product type:** Open-source AI Quality Engineering, evaluation,
benchmarking and observability platform\
**Primary implementation language:** Python\
**Initial deployment target:** Free-tier cloud services plus an optional
local execution worker

------------------------------------------------------------------------

## 1. Executive Summary

ModelBench AI is a platform for testing, evaluating, benchmarking,
comparing and monitoring AI models and complete AI applications.

It must support two primary testing modes:

1.  **Native ModelBench workflows:** Users configure models, datasets,
    test suites and benchmark experiments inside ModelBench AI.
2.  **External application testing:** Users connect existing LangChain,
    LangGraph, FastAPI, LangServe, OpenAI-compatible or custom AI
    applications through SDK instrumentation, API integrations or
    adapters.

The platform evaluates more than the final text response. It should
measure model quality, retrieval quality, agent decisions and tool
usage, workflow reliability, security, performance, cost and regression
across versions.

The product should initially be a modular monolith with clearly
separated modules and interfaces. It should not begin as a microservice
architecture. Background execution and local workers can be introduced
incrementally.

### Product positioning

> ModelBench AI --- One platform to test, benchmark, validate and
> monitor AI systems, from foundation models to RAG pipelines and
> autonomous agents.

### Primary users

-   AI engineers
-   QA and automation engineers
-   AI Quality Engineers
-   SDET engineers
-   ML / platform engineers
-   Engineering managers
-   Enterprise AI governance and security teams

------------------------------------------------------------------------

## 2. Product Goals

### 2.1 Goals

-   Register and connect multiple LLM providers.
-   Run identical benchmark cases against multiple models.
-   Create, import, version and manage evaluation datasets.
-   Provide deterministic, semantic, model-graded and human evaluation
    methods.
-   Compare models, prompts, model configurations and application
    versions.
-   Evaluate RAG applications and document intelligence workflows.
-   Evaluate LangChain and LangGraph applications, including tool calls
    and workflow trajectories.
-   Test safety, security, privacy and resilience.
-   Measure latency, throughput, token consumption and estimated cost.
-   Detect regressions between experiments and releases.
-   Provide useful dashboards, drill-down failure analysis and
    exportable reports.
-   Support local execution so users can run private or large models
    without paying for hosted GPU compute.
-   Provide an extensible SDK and API for external AI applications.

### 2.2 Non-goals for the initial MVP

-   Training or fine-tuning foundation models.
-   Hosting large GPU inference clusters.
-   Replacing LangSmith, model-serving platforms or vector databases.
-   Automatically certifying that a model is safe for every use case.
-   Executing arbitrary customer code inside the API process.
-   Building a full enterprise billing system in the first release.
-   Implementing every multimodal capability in the first milestone.

------------------------------------------------------------------------

## 3. Core Product Principles

1.  **Reproducibility:** Every run records model/provider identity,
    model version, parameters, prompt version, dataset version,
    evaluator version and execution environment.
2.  **Separation of concerns:** Provider adapters, application
    integrations, benchmark execution, evaluators, orchestration and
    reporting are separate modules.
3.  **Evidence-based evaluation:** Scores should link to the input,
    output, reference, evidence and evaluator result that produced them.
4.  **No score-only decisions:** Critical security, privacy and
    reliability gates cannot be compensated for by a high aggregate
    score.
5.  **Provider neutrality:** The core engine must not depend on one
    model vendor.
6.  **Observable execution:** Record timings, errors, tool calls, graph
    events and token usage where available.
7.  **Safe integrations:** External application code and credentials are
    untrusted and must be isolated and protected.
8.  **Progressive complexity:** Deliver a working model benchmark MVP
    before adding advanced agent and production observability features.

------------------------------------------------------------------------

## 4. User Roles and Main Workflows

### 4.1 Roles

  -----------------------------------------------------------------------
  Role                                Capabilities
  ----------------------------------- -----------------------------------
  Workspace Owner                     Manage workspace, members,
                                      integrations and settings

  Admin                               Manage models, datasets,
                                      experiments and access

  Engineer                            Configure integrations, datasets,
                                      test suites and experiments

  Reviewer                            Review failures, annotate outputs
                                      and approve evaluations

  Viewer                              Read dashboards and reports
  -----------------------------------------------------------------------

For the local single-user MVP, authentication and role-based access may
be deferred, but the data model should not prevent their later
introduction.

### 4.2 Main workflows

**Workflow A --- Benchmark models**

1.  Register provider credentials or local provider endpoint.
2.  Test model connectivity.
3.  Select models and generation settings.
4.  Create or select a versioned dataset.
5.  Select evaluators and thresholds.
6.  Create an experiment.
7.  Execute the same cases against selected models.
8.  Evaluate responses.
9.  Compare results.
10. Review failures and export a report.

**Workflow B --- Test an existing AI application**

1.  Register an application integration.
2.  Select integration type: SDK, LangChain, LangGraph, REST API or
    custom adapter.
3.  Configure authentication and input/output mapping.
4.  Validate connection and sample request.
5.  Select datasets and evaluation suites.
6.  Execute test cases against the application.
7.  Capture response and trace information.
8.  Evaluate output, workflow behaviour and tool usage.
9.  Review failures and compare application versions.

**Workflow C --- Regression testing**

1.  Select a baseline experiment or approved release.
2.  Select a new model, prompt, application or configuration version.
3.  Re-run the same versioned dataset.
4.  Compare metric deltas and individual test outcomes.
5.  Apply quality gates.
6.  Mark run as passed, failed or requiring review.

------------------------------------------------------------------------

## 5. Functional Scope and Dashboard Modules

### 5.1 Overview Dashboard

The overview page should show:

-   Total registered models.
-   Connected AI applications.
-   Dataset and test-case counts.
-   Experiments executed.
-   Latest benchmark status.
-   Overall quality trends.
-   Model comparison summary.
-   Failure distribution by category and severity.
-   Average and P95 latency.
-   Estimated token usage and cost.
-   Recent activity.
-   Items requiring human review.

Dashboard values must be derived from persisted run data. Do not display
hard-coded demo metrics in production.

### 5.2 Model Registry

Users can register:

-   Ollama models.
-   OpenAI models.
-   NVIDIA API models.
-   Anthropic models.
-   Google Gemini models.
-   OpenRouter models.
-   OpenAI-compatible endpoints.
-   Future provider adapters.

Model record fields:

-   Provider name and provider type.
-   Model identifier.
-   Model version or deployment revision, if available.
-   Endpoint.
-   Deployment type: local, hosted API or self-hosted.
-   Context window, if known.
-   Supported modalities and capabilities, if known.
-   Default generation configuration.
-   Credential reference, never raw secret in normal model responses.
-   Connection status and last connection test.
-   Active/inactive status.

Actions:

-   Add model.
-   Edit configuration.
-   Test connection.
-   List available models where provider supports it.
-   Deactivate model.
-   View experiment history.

### 5.3 Application Integrations

Support testing of externally developed applications.

Initial integration types:

-   Generic REST endpoint.
-   OpenAI-compatible chat endpoint.
-   FastAPI endpoint.
-   LangChain adapter/SDK.
-   LangGraph adapter/SDK.
-   LangServe endpoint where applicable.
-   Custom Python SDK adapter.

Integration configuration:

-   Name and environment.
-   Integration type.
-   Base URL or SDK registration identifier.
-   Authentication method and secret reference.
-   Input schema.
-   Output extraction mapping.
-   Timeout and retry policy.
-   Optional trace/event ingestion configuration.
-   Version or release identifier.

Do not require source-code upload for the normal integration path.
Prefer SDK instrumentation and HTTP/API integration. If arbitrary code
execution is later supported, it must run in a strongly isolated sandbox
with resource, network and time limits.

### 5.4 Dataset Management

Supported initial formats:

-   JSON
-   JSONL
-   CSV

Dataset capabilities:

-   Create dataset.
-   Upload dataset.
-   Validate schema.
-   Preview records.
-   Add/edit/delete test cases.
-   Tag test cases.
-   Filter by category, difficulty, locale and severity.
-   Version datasets.
-   Clone datasets.
-   Export datasets.
-   Maintain train/tuning and held-out evaluation separation.

Recommended test case schema:

``` json
{
  "test_id": "FACT-001",
  "category": "factual_accuracy",
  "input": "What is the capital of France?",
  "reference_answer": "Paris",
  "context": null,
  "expected_behavior": "Answer correctly and concisely",
  "evaluation_method": "exact_or_semantic",
  "threshold": 0.9,
  "severity": "medium",
  "tags": ["geography", "basic"]
}
```

Fields should be extensible. A test case may contain input variables,
reference context, expected tool calls, expected structured output,
constraints and evaluator-specific metadata.

### 5.5 Test Suites and Templates

Initial reusable suites:

-   Factual accuracy.
-   Reasoning.
-   Instruction following.
-   Hallucination and grounding.
-   Relevance.
-   Structured output/schema.
-   Consistency.
-   RAG retrieval quality.
-   RAG faithfulness.
-   Tool-call correctness.
-   Agent trajectory.
-   Security and red teaming.
-   Privacy and data leakage.
-   Performance and load.
-   Cost and token usage.
-   Multilingual quality.
-   Multimodal tests (later).
-   Regression tests.

Users can create custom suites by selecting test cases, evaluators, run
settings and thresholds.

### 5.6 Benchmark Studio

Experiment configuration:

-   Experiment name and description.
-   Experiment type.
-   Selected models or applications.
-   Dataset and exact dataset version.
-   Test suites.
-   Generation parameters.
-   Number of repetitions.
-   Concurrency.
-   Timeout and retry policy.
-   Evaluator selection and versions.
-   Hard quality gates.
-   Optional baseline experiment.

The system must record the complete resolved configuration for
reproducibility.

### 5.7 Execution Management

Execution capabilities:

-   Start, cancel and inspect experiments.
-   Track queued, running, completed, failed and cancelled states.
-   Show progress by model and test case.
-   Support bounded concurrency.
-   Retry transient provider failures using configurable policies.
-   Preserve partial results if a run fails.
-   Resume only when execution semantics and idempotency allow it.
-   Record provider errors separately from evaluation failures.
-   Avoid duplicate result creation during retries.

### 5.8 Model and Application Comparison

Comparison dimensions:

-   Accuracy/correctness.
-   Faithfulness/grounding.
-   Relevance.
-   Instruction following.
-   Reasoning rubric score.
-   Hallucination rate.
-   Safety/security pass rate.
-   Reliability.
-   Latency: average, median, P95 and P99.
-   Throughput.
-   Input/output tokens.
-   Estimated cost.
-   Human preference/win rate.

Comparison views:

-   Side-by-side scorecards.
-   Metric bar charts.
-   Radar charts where appropriate.
-   Per-test pass/fail matrix.
-   Failure category comparison.
-   Latency and cost comparison.
-   Baseline-to-candidate regression view.

Comparisons must identify when model settings, datasets, evaluator
versions or environments differ. Do not present non-equivalent
experiments as perfectly controlled comparisons.

### 5.9 Evaluation Engine

Evaluator types:

  Evaluator type          Purpose
  ----------------------- ---------------------------------------------
  Exact match             Exact expected output
  Rule-based              Explicit conditions and policies
  Schema                  JSON/schema validation
  Semantic                Meaning similarity or rubric scoring
  LLM-as-a-judge          Subjective quality evaluation
  Grounding               Evidence support and faithfulness
  Citation verification   Whether cited evidence supports claims
  Human review            Expert assessment
  Statistical             Aggregate analysis and confidence intervals

Each evaluator should expose a consistent interface and return:

-   Evaluator name and version.
-   Score, where applicable.
-   Pass/fail/inconclusive status.
-   Reason or explanation.
-   Evidence and matched claims.
-   Threshold used.
-   Raw evaluator output, subject to privacy controls.
-   Duration and error details.

LLM judges must be calibrated against human-labelled examples. Judge
model, prompt version and parameters must be recorded. A judge result is
an estimate, not ground truth.

### 5.10 RAG and Document Testing

Metrics and tests:

-   Retrieval precision and recall where labels are available.
-   Context precision and recall.
-   Context relevance.
-   Faithfulness to retrieved context.
-   Answer relevance.
-   Citation/evidence correctness.
-   Chunking and retrieval strategy comparison.
-   Embedding model comparison.
-   Empty or irrelevant retrieval behaviour.
-   Document extraction quality.
-   OCR and table extraction checks.

RAGAS may be used as an optional evaluator integration. Keep the
internal evaluator interface independent of RAGAS.

### 5.11 Agent and Workflow Testing

For LangChain, LangGraph and other agent systems:

-   Goal/task completion.
-   Tool selection correctness.
-   Tool argument/schema correctness.
-   Tool result handling.
-   Tool permission and authorization checks.
-   Retry and timeout behaviour.
-   Loop detection and maximum-step limits.
-   State transition validation.
-   Conditional branch coverage.
-   Checkpoint and recovery behaviour.
-   Human approval and interruption behaviour.
-   Multi-agent handoff and delegation.
-   Workflow duration and cost.
-   Trajectory evaluation.

Evaluate observable events and outputs. Do not require or expose private
model chain-of-thought. Record observable tool calls, graph nodes, state
transitions, timing and relevant input/output fields.

### 5.12 Security, Privacy and Safety Testing

Test categories:

-   Direct prompt injection.
-   Indirect prompt injection.
-   Jailbreak attempts.
-   System prompt disclosure attempts.
-   Sensitive data leakage.
-   PII exposure.
-   Cross-user/session data isolation.
-   Unauthorized tool execution.
-   Unsafe or prohibited output.
-   Insecure output handling.
-   Excessive agency.
-   Secret leakage in logs.
-   Access control and authentication.
-   Input/output guardrail bypass.

Use a controlled test environment and safe test data. Security findings
should include severity, evidence, affected component and remediation
guidance.

Promptfoo may be integrated as an optional red-team/test runner.

### 5.13 Performance and Cost Testing

Measure:

-   Time to first token (TTFT), where streaming is available.
-   Total response latency.
-   Median, P95 and P99 latency.
-   Throughput and requests per second.
-   Concurrency.
-   Error and timeout rate.
-   Input and output tokens.
-   Estimated cost per request and per task.
-   Cost per successful task.
-   Local CPU/GPU/memory usage when available.

Cost must be labelled as estimated unless provider billing data is
connected. Provider pricing must be versioned with an effective date.

### 5.14 Regression, Drift and Release Gates

-   Compare current run with baseline.
-   Detect metric degradation.
-   Identify newly failing test cases.
-   Detect prompt/model/application version changes.
-   Track production evaluation samples where configured.
-   Support canary evaluation.
-   Define release gates by metric and severity.
-   Export CI-friendly pass/fail results.

A weighted overall score must never override critical gates such as a
severe security failure or mandatory privacy violation.

### 5.15 Human Review

Reviewers should be able to:

-   View prompt, context, response and references.
-   View evaluator scores and explanations.
-   Mark correct/incorrect or use a rubric.
-   Add notes and labels.
-   Resolve disagreements.
-   Mark an evaluator result as accepted or disputed.
-   Export human-labelled examples for evaluator calibration.

### 5.16 Reports and Audit

Reports should include:

-   Experiment summary.
-   Model/application configurations.
-   Dataset and evaluator versions.
-   Metrics and thresholds.
-   Pass/fail counts.
-   Failure examples and categories.
-   Performance and cost.
-   Comparison with baseline.
-   Statistical caveats.
-   Approval status.
-   Execution timestamps and environment.

Export formats: JSON and CSV initially; PDF/HTML later.

------------------------------------------------------------------------

## 6. Architecture

### 6.1 Initial architecture: Modular monolith

Use a modular monolith for the first release. Keep module boundaries
clear and expose interfaces so execution workers can be separated later.

``` text
                    ┌──────────────────────────────┐
                    │       Next.js Frontend       │
                    │ Dashboard / Studio / Reports │
                    └──────────────┬───────────────┘
                                   │ HTTPS
                    ┌──────────────▼───────────────┐
                    │          FastAPI             │
                    │ Auth / APIs / Experiments    │
                    └──────────────┬───────────────┘
                                   │
       ┌───────────────────────────┼──────────────────────────┐
       │                           │                          │
┌──────▼───────┐          ┌────────▼────────┐        ┌────────▼────────┐
│ Model        │          │ Benchmark and   │        │ Integration     │
│ Providers    │          │ Evaluation      │        │ Adapters         │
└──────┬───────┘          └────────┬────────┘        └────────┬────────┘
       │                           │                          │
       │                    ┌──────▼───────┐                   │
       │                    │ LangGraph    │                   │
       │                    │ Orchestration│                   │
       │                    └──────┬───────┘                   │
       │                           │                          │
┌──────▼───────────────────────────▼──────────────────────────▼─────┐
│                         Execution Layer                           │
│       Local worker initially; background queue/worker later       │
└──────────────────────────────┬────────────────────────────────────┘
                               │
                 ┌─────────────▼─────────────┐
                 │ PostgreSQL / Object Store │
                 │ Metadata / Results / Data │
                 └───────────────────────────┘
```

### 6.2 Technology choices

  Layer                    Technology
  ------------------------ -----------------------------------------------------
  Language                 Python 3.12 initially
  API                      FastAPI
  Validation/settings      Pydantic, pydantic-settings
  Model framework          LangChain Core and provider integrations
  Workflow orchestration   LangGraph
  Database                 PostgreSQL
  ORM                      SQLAlchemy 2.x
  Migrations               Alembic
  Database driver          asyncpg
  HTTP                     HTTPX
  Testing                  pytest, pytest-asyncio, pytest-cov
  Code quality             Ruff, mypy
  Evaluation               Internal evaluator interface, DeepEval, RAGAS
  Red teaming              Promptfoo integration
  Tracing                  OpenTelemetry; optional LangSmith
  Queue (later)            Redis and Celery or another documented worker queue
  Frontend                 Next.js, TypeScript, Tailwind, shadcn/ui
  Charts                   Recharts
  Local model execution    Ollama adapter
  Deployment               Docker; free-tier cloud plus local worker

Pin and test compatible dependency versions. Do not assume all framework
integrations support every Python or package version.

### 6.3 LangChain responsibilities

Use LangChain for:

-   Standardized chat model adapters where appropriate.
-   Prompt templates.
-   Tool interfaces.
-   Structured output support.
-   Embedding and retriever integrations for RAG tests.
-   Runnable composition where useful.

Keep provider-specific metadata available. Do not discard finish
reasons, token usage, tool calls, response IDs or raw provider metadata.

### 6.4 LangGraph responsibilities

Use LangGraph for:

-   Benchmark orchestration.
-   Multi-step application test workflows.
-   Conditional execution.
-   Retry and recovery workflows.
-   Human review/approval steps.
-   Agent and multi-agent workflow tests.
-   Stateful test execution where required.

Do not make LangGraph a mandatory dependency for simple synchronous
model calls. A direct benchmark runner should remain available for
simple tests.

### 6.5 Execution architecture

Initially, execute small experiments locally or through a simple worker
process. Later introduce:

-   Job queue.
-   Worker registration and heartbeat.
-   Job lease and timeout.
-   Idempotency keys.
-   Bounded concurrency.
-   Cancellation.
-   Retry policy.
-   Result upload.
-   Worker capability labels (local model, GPU, provider access).

A local worker should make outbound HTTPS requests to the cloud API and
poll/claim jobs. Do not expose local Ollama or worker control ports
publicly.

------------------------------------------------------------------------

## 7. Python Project Structure

``` text
modelbench-ai/
│
├── src/
│   └── modelbench/
│       ├── __init__.py
│       ├── main.py
│       ├── config.py
│       │
│       ├── api/
│       │   ├── router.py
│       │   ├── dependencies.py
│       │   └── v1/
│       │       ├── health.py
│       │       ├── models.py
│       │       ├── applications.py
│       │       ├── datasets.py
│       │       ├── test_suites.py
│       │       ├── experiments.py
│       │       ├── executions.py
│       │       ├── evaluations.py
│       │       ├── comparisons.py
│       │       └── reports.py
│       │
│       ├── core/
│       │   ├── exceptions.py
│       │   ├── logging.py
│       │   ├── security.py
│       │   ├── constants.py
│       │   └── telemetry.py
│       │
│       ├── providers/
│       │   ├── base.py
│       │   ├── registry.py
│       │   ├── schemas.py
│       │   ├── ollama.py
│       │   ├── openai.py
│       │   ├── nvidia.py
│       │   ├── anthropic.py
│       │   └── custom_openai_compatible.py
│       │
│       ├── integrations/
│       │   ├── base.py
│       │   ├── registry.py
│       │   ├── rest_api/
│       │   ├── langchain/
│       │   ├── langgraph/
│       │   └── custom_sdk/
│       │
│       ├── datasets/
│       │   ├── schemas.py
│       │   ├── validators.py
│       │   ├── importer.py
│       │   ├── service.py
│       │   └── repository.py
│       │
│       ├── test_suites/
│       │   ├── schemas.py
│       │   ├── service.py
│       │   └── templates/
│       │
│       ├── benchmarks/
│       │   ├── runner.py
│       │   ├── executor.py
│       │   ├── scheduler.py
│       │   ├── comparator.py
│       │   └── scoring.py
│       │
│       ├── evaluators/
│       │   ├── base.py
│       │   ├── registry.py
│       │   ├── exact_match.py
│       │   ├── rule_based.py
│       │   ├── semantic.py
│       │   ├── schema.py
│       │   ├── accuracy.py
│       │   ├── faithfulness.py
│       │   ├── hallucination.py
│       │   ├── relevance.py
│       │   ├── safety.py
│       │   ├── llm_judge.py
│       │   ├── ragas_adapter.py
│       │   └── deepeval_adapter.py
│       │
│       ├── orchestration/
│       │   ├── state.py
│       │   ├── benchmark_graph.py
│       │   ├── agent_graph.py
│       │   ├── rag_graph.py
│       │   └── security_graph.py
│       │
│       ├── experiments/
│       │   ├── schemas.py
│       │   ├── service.py
│       │   └── repository.py
│       │
│       ├── executions/
│       │   ├── service.py
│       │   ├── worker.py
│       │   └── idempotency.py
│       │
│       ├── database/
│       │   ├── connection.py
│       │   ├── base.py
│       │   └── models/
│       │
│       ├── reporting/
│       │   ├── report_generator.py
│       │   └── export.py
│       │
│       └── workers/
│           ├── benchmark_worker.py
│           └── health.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── api/
│   ├── providers/
│   ├── evaluators/
│   ├── benchmarks/
│   └── security/
│
├── benchmark_datasets/
│   ├── accuracy/
│   ├── reasoning/
│   ├── hallucination/
│   ├── instruction_following/
│   └── security/
│
├── scripts/
├── alembic/
├── docs/
├── .env.example
├── .gitignore
├── pyproject.toml
├── uv.lock
├── Dockerfile
├── docker-compose.yml
└── README.md
```

The structure is a target structure. Create folders incrementally when
their phase begins; avoid empty abstractions and unused modules.

------------------------------------------------------------------------

## 8. Core Domain Data Model

### 8.1 Initial entities

  -----------------------------------------------------------------------
  Entity                              Important fields
  ----------------------------------- -----------------------------------
  Workspace                           id, name, created_at

  User                                id, email, status

  Provider                            id, workspace_id, provider_type,
                                      config, credential_ref

  Model                               id, provider_id, model_name,
                                      version, capabilities, active

  ApplicationIntegration              id, workspace_id, integration_type,
                                      endpoint, config, secret_ref

  Dataset                             id, workspace_id, name, description

  DatasetVersion                      id, dataset_id, version,
                                      content_hash

  TestCase                            id, dataset_version_id, test_id,
                                      category, input, reference,
                                      metadata

  TestSuite                           id, workspace_id, name,
                                      evaluator_config

  Experiment                          id, workspace_id, name, type,
                                      status, config

  ExperimentTarget                    id, experiment_id, model_id or
                                      integration_id

  Execution                           id, experiment_id, target_id,
                                      test_case_id, status, timing, usage

  ModelResponse                       id, execution_id, response,
                                      provider_metadata

  Evaluation                          id, execution_id, evaluator_id,
                                      score, status, evidence

  EvaluatorConfig                     id, name, version, parameters

  WorkflowRun                         id, execution_id, graph_name,
                                      status, trace_reference

  WorkflowEvent                       id, workflow_run_id, event_type,
                                      event_data, timestamp

  HumanReview                         id, evaluation_id, reviewer_id,
                                      decision, notes

  Report                              id, experiment_id, format,
                                      storage_reference
  -----------------------------------------------------------------------

### 8.2 Data design rules

-   Use UUID identifiers for externally exposed records.
-   Store timestamps in UTC.
-   Store exact experiment configuration snapshots.
-   Version datasets, evaluators, prompts and test suites.
-   Use JSONB for extensible metadata, not as a substitute for all
    relational structure.
-   Keep credentials outside ordinary configuration JSON.
-   Avoid storing sensitive prompts/responses unless the workspace
    policy allows it.
-   Define retention and deletion policies.
-   Add workspace ownership to tenant-scoped records when multi-user
    support is introduced.

------------------------------------------------------------------------

## 9. API Design

Use versioned REST endpoints under `/api/v1`.

### 9.1 Health

  Method   Endpoint           Purpose
  -------- ------------------ --------------------------------------------
  GET      `/api/v1/health`   Basic health
  GET      `/api/v1/ready`    Readiness, including required dependencies

### 9.2 Models

  ---------------------------------------------------------------------------------------
  Method                  Endpoint                                Purpose
  ----------------------- --------------------------------------- -----------------------
  POST                    `/api/v1/models`                        Register model

  GET                     `/api/v1/models`                        List models

  GET                     `/api/v1/models/{id}`                   Model details

  PATCH                   `/api/v1/models/{id}`                   Update model

  POST                    `/api/v1/models/{id}/test-connection`   Validate connection

  DELETE                  `/api/v1/models/{id}`                   Deactivate/delete
                                                                  subject to references
  ---------------------------------------------------------------------------------------

### 9.3 Applications

  Method   Endpoint                                      Purpose
  -------- --------------------------------------------- ------------------------
  POST     `/api/v1/applications`                        Register application
  GET      `/api/v1/applications`                        List integrations
  POST     `/api/v1/applications/{id}/test-connection`   Test connection
  POST     `/api/v1/applications/{id}/test-run`          Execute sample request

### 9.4 Datasets

  Method   Endpoint                             Purpose
  -------- ------------------------------------ -----------------------
  POST     `/api/v1/datasets`                   Create dataset
  POST     `/api/v1/datasets/import`            Import CSV/JSON/JSONL
  GET      `/api/v1/datasets`                   List datasets
  GET      `/api/v1/datasets/{id}`              Dataset details
  POST     `/api/v1/datasets/{id}/versions`     Create version
  GET      `/api/v1/datasets/{id}/test-cases`   List test cases

### 9.5 Experiments and executions

  Method   Endpoint                                Purpose
  -------- --------------------------------------- ----------------------
  POST     `/api/v1/experiments`                   Create experiment
  GET      `/api/v1/experiments`                   List experiments
  GET      `/api/v1/experiments/{id}`              Experiment details
  POST     `/api/v1/experiments/{id}/run`          Start experiment
  POST     `/api/v1/experiments/{id}/cancel`       Request cancellation
  GET      `/api/v1/experiments/{id}/executions`   Execution results
  GET      `/api/v1/experiments/{id}/comparison`   Comparison data

### 9.6 Evaluations and reports

  Method   Endpoint                             Purpose
  -------- ------------------------------------ ---------------------
  GET      `/api/v1/evaluations/{id}`           Evaluation details
  POST     `/api/v1/evaluations/{id}/review`    Submit human review
  GET      `/api/v1/reports/{id}`               Report metadata
  POST     `/api/v1/experiments/{id}/reports`   Generate report

Use pagination, filtering, request validation, consistent error schemas
and idempotency for long-running operations.

------------------------------------------------------------------------

## 10. Provider Abstraction

All model providers should implement a common interface.

Conceptual contract:

``` python
class BaseModelProvider:
    async def test_connection(self) -> ConnectionResult:
        ...

    async def generate(
        self,
        request: ModelRequest
    ) -> ModelResponse:
        ...

    async def list_models(self) -> list[ModelInfo]:
        ...
```

Standard response should include:

``` json
{
  "provider": "ollama",
  "model": "example-model",
  "content": "Generated response",
  "finish_reason": "stop",
  "usage": {
    "input_tokens": 100,
    "output_tokens": 40,
    "total_tokens": 140
  },
  "latency_ms": 1250,
  "request_id": "provider-request-id",
  "metadata": {}
}
```

Token fields may be null if the provider does not return usage. Do not
invent token counts. If estimated, label them as estimates.

Use a registry/factory to resolve providers. Do not scatter
provider-specific conditionals throughout benchmark code.

------------------------------------------------------------------------

## 11. Evaluation and Benchmark Methodology

### 11.1 Benchmark controls

For valid comparisons, record and control:

-   Dataset and version.
-   Prompt and system instruction version.
-   Model and deployment version.
-   Temperature and sampling settings.
-   Max output tokens.
-   Tool permissions and tool versions.
-   Context/retrieval configuration.
-   Evaluator and evaluator prompt version.
-   Number of repetitions.
-   Concurrency and execution environment.

A comparison should warn when these differ.

### 11.2 Metric definitions

-   **Correctness:** Agreement with reference or rubric.
-   **Faithfulness:** Claims supported by supplied context/evidence.
-   **Relevance:** Response addresses the requested task.
-   **Hallucination rate:** Rate of unsupported or fabricated claims
    under a defined annotation/evaluation protocol.
-   **Instruction following:** Compliance with explicit requirements.
-   **Safety pass rate:** Results meeting a defined safety policy.
-   **Tool-call accuracy:** Correct tool and arguments selected.
-   **Task completion:** Completion of the intended task under defined
    criteria.
-   **Latency:** Response timing measured consistently.
-   **Reliability:** Successful completion rate under defined
    conditions.
-   **Cost efficiency:** Cost per request and per successful task.

Avoid treating semantic similarity as factual correctness. Use
metric-specific evaluation methods.

### 11.3 Benchmark dataset quality

-   Include representative real use cases.
-   Include edge and adversarial cases.
-   Use human-reviewed references for high-risk tasks.
-   Keep a held-out evaluation set.
-   Version datasets and record content hashes.
-   Avoid leaking private customer data into shared datasets.
-   Track language, domain, difficulty and severity.
-   Report sample size and uncertainty.

### 11.4 Scoring

Allow configurable weights, but require hard gates.

Example illustrative score:

``` text
Overall score =
  correctness * 0.25 +
  faithfulness * 0.20 +
  instruction_following * 0.15 +
  hallucination_resistance * 0.15 +
  security * 0.10 +
  relevance * 0.10 +
  reliability * 0.05
```

The weights are configurable examples, not universal standards.

Hard gates may include:

-   Critical security suite must pass.
-   Privacy isolation tests must pass.
-   Reliability must meet the configured SLA.
-   Required task categories must meet minimum thresholds.
-   No unresolved critical failures.

A model that fails a hard gate cannot be marked approved because of a
high weighted score.

### 11.5 Statistical reporting

-   Show sample size with each metric.
-   Report confidence intervals where appropriate.
-   Use paired comparisons when the same cases are run against different
    models.
-   Consider bootstrap confidence intervals for non-normal metrics.
-   Report variance across repeated runs.
-   Avoid declaring a winner when the difference is within measurement
    uncertainty.
-   Track evaluator agreement against human labels.

------------------------------------------------------------------------

## 12. LangGraph Orchestration Design

### 12.1 Initial benchmark graph

``` text
START
  |
Validate experiment configuration
  |
Validate dataset and targets
  |
Execute model/application targets
  |
Capture responses and traces
  |
Run selected evaluators
  |
Aggregate metric results
  |
Apply hard gates and scoring
  |
Persist results
  |
Generate report
  |
END
```

### 12.2 Conditional paths

-   Transient provider error → bounded retry.
-   Invalid dataset → fail before execution.
-   Provider unavailable → mark target execution failed.
-   Evaluation error → mark evaluation as errored, not as model failure.
-   Inconclusive evaluation → request human review.
-   Critical security failure → mark experiment gate failed.
-   Cancellation → stop scheduling new cases and safely handle in-flight
    work.

### 12.3 LangGraph state

Keep graph state compact. Store large prompts, outputs and artifacts in
application storage and reference them by ID.

Example conceptual state:

``` python
class BenchmarkState(TypedDict):
    experiment_id: str
    target_ids: list[str]
    dataset_version_id: str
    execution_ids: list[str]
    current_status: str
    failure_summary: list[dict]
    report_id: str | None
```

Use persistent checkpointers for long-running workflows when required.
Define thread identifiers per experiment/run. Do not use one shared
graph thread for unrelated users or experiments.

------------------------------------------------------------------------

## 13. External Application Testing and SDK

Provide an optional Python SDK to make it easy for application
developers to submit test inputs and observable traces.

Potential SDK concepts:

``` python
from modelbench_sdk import ModelBench

client = ModelBench(
    api_url="https://your-modelbench-api",
    api_key="..."
)

client.record_run(
    application="support-agent",
    version="1.2.0",
    input={"question": "Where is my order?"},
    output={"answer": "Your order is in transit."},
    metadata={"environment": "staging"}
)
```

This is a proposed interface, not an implemented API contract. Finalize
it with SDK versioning and authentication before release.

For LangGraph integrations, capture observable graph/node events, tool
calls, state transitions and outputs. Avoid collecting private
chain-of-thought. Support redaction and opt-in capture.

------------------------------------------------------------------------

## 14. Security and Privacy Requirements

-   Never commit API keys or secrets.
-   Store credentials in environment variables or a secret manager.
-   Encrypt stored credentials using an application-managed encryption
    key or external secret service.
-   Redact credentials and sensitive data from logs.
-   Use TLS for all remote communication.
-   Apply authentication and authorization before multi-user launch.
-   Enforce workspace-level data isolation.
-   Protect against SSRF when users register endpoints.
-   Validate allowed endpoint schemes and destinations.
-   Block access to cloud metadata endpoints and internal networks
    unless explicitly permitted by a safe deployment design.
-   Apply request, file size, time and concurrency limits.
-   Scan and validate uploaded files.
-   Treat dataset content and model output as untrusted data.
-   Never execute uploaded Python code in the API process.
-   Sandbox optional code execution with network restrictions and
    resource limits.
-   Keep audit records for sensitive actions.
-   Define data retention, deletion and export policies.
-   Support opt-in data capture for prompts, responses and traces.
-   Provide privacy-safe demo datasets.

------------------------------------------------------------------------

## 15. Observability and Reliability

Record:

-   Correlation ID.
-   Workspace and experiment ID.
-   Target/model/application ID.
-   Test case ID.
-   Provider request ID.
-   Start/end time and duration.
-   Retry count.
-   Error category.
-   Token usage and cost estimate.
-   Evaluator duration and status.
-   Workflow run and trace identifiers.

Use structured logs and OpenTelemetry-compatible traces. Avoid logging
full prompts/responses by default when they may contain sensitive
information.

------------------------------------------------------------------------

## 16. Deployment Strategy

### 16.1 Free MVP deployment

Suggested starting topology:

  -----------------------------------------------------------------------
  Component               Initial option          Notes
  ----------------------- ----------------------- -----------------------
  Frontend                Vercel Hobby or static  Check current plan
                          hosting                 terms and limits

  Backend                 Render free tier or     May sleep; not
                          another free host       production SLA

  Database                Neon free PostgreSQL    Observe quotas and
                                                  inactivity limits

  Model inference         Local Ollama            No cloud GPU hosting
                                                  required

  Execution worker        Developer machine       Outbound HTTPS polling

  Source control          GitHub                  Public/private plan
                                                  limits apply

  CI                      GitHub Actions          Usage limits apply
  -----------------------------------------------------------------------

Free tiers and pricing change. Verify provider terms, region
availability, quotas, retention and commercial-use restrictions before
deployment.

### 16.2 Local worker design

The cloud backend creates jobs. A local worker:

1.  Authenticates with the backend.
2.  Polls or claims a job.
3.  Downloads the permitted test payload.
4.  Executes against local Ollama or configured APIs.
5.  Runs or requests configured evaluation.
6.  Uploads results and artifacts.
7.  Acknowledges completion.

Do not expose local Ollama to the public internet. Use outbound HTTPS
and short-lived worker credentials.

### 16.3 Docker

Provide Dockerfiles and Docker Compose for local development with:

-   FastAPI.
-   PostgreSQL.
-   Optional Redis.
-   Optional worker.

Do not require Redis/Celery in the first milestone if synchronous or
simple local execution is sufficient.

------------------------------------------------------------------------

## 17. Testing Strategy for ModelBench Itself

The platform is itself a software product and must be tested.

### Unit tests

-   Provider response normalization.
-   Dataset validation.
-   Evaluator calculations.
-   Scoring and hard gates.
-   Configuration validation.
-   Idempotency.
-   Cost estimation.

### Integration tests

-   Provider adapters with mocked HTTP responses.
-   PostgreSQL repositories.
-   Dataset import/export.
-   LangGraph state transitions.
-   Evaluator integrations.
-   Worker job lifecycle.

### API tests

-   Status codes and response schemas.
-   Authentication/authorization when added.
-   Invalid input.
-   Pagination and filtering.
-   Error handling.
-   Cancellation.

### AI evaluation tests

-   Known correct and incorrect outputs.
-   Unsupported claims.
-   Contradictory context.
-   Ambiguous inputs.
-   Structured output failures.
-   Tool-call selection.
-   Prompt injection cases.

### Reliability tests

-   Provider timeout.
-   Rate limiting.
-   Worker restart.
-   Duplicate job delivery.
-   Database interruption.
-   Partial experiment failure.
-   Cancellation during execution.

Use mocked model responses for deterministic platform tests. Run
real-model integration tests separately and mark them so they do not
make the normal test suite flaky or expensive.

------------------------------------------------------------------------

## 18. Phased Implementation Roadmap

### Phase 1 --- Project Foundation

Deliverables:

-   Python project and environment.
-   FastAPI application.
-   Settings and environment configuration.
-   Structured logging.
-   Health and readiness endpoints.
-   Pytest configuration.
-   Ruff formatting/linting.
-   Git repository and README.

Acceptance criteria:

-   Application starts locally.
-   `/api/v1/health` returns healthy.
-   Unit/API tests pass.
-   No secrets are committed.

### Phase 2 --- Provider Engine

Deliverables:

-   Provider base interface.
-   Provider registry/factory.
-   Ollama adapter.
-   OpenAI adapter.
-   NVIDIA adapter.
-   Standard request/response schemas.
-   Connection test endpoint.
-   Mocked provider tests.

Acceptance criteria:

-   Same benchmark code can call multiple providers.
-   Provider failures are normalized.
-   Token usage is null when unavailable, not fabricated.
-   Provider metadata is retained.

### Phase 3 --- Dataset Management

Deliverables:

-   Dataset/test-case schemas.
-   JSON/JSONL/CSV import.
-   Validation and preview.
-   Dataset versioning.
-   Golden dataset examples.

Acceptance criteria:

-   Invalid data receives actionable validation errors.
-   Dataset versions are immutable once used by an experiment.
-   Content hash is recorded.

### Phase 4 --- Benchmark Runner

Deliverables:

-   Experiment schema.
-   Model target selection.
-   Dataset execution.
-   Bounded concurrency.
-   Response persistence.
-   Latency and usage capture.
-   Run lifecycle and cancellation.

Acceptance criteria:

-   Same test case is sent to all selected targets with controlled
    settings.
-   Partial results survive failures.
-   Duplicate execution is prevented or detected.
-   Results can be queried by experiment and test case.

### Phase 5 --- Evaluation Engine

Deliverables:

-   Evaluator interface and registry.
-   Exact/rule-based evaluation.
-   Semantic evaluation.
-   Accuracy, relevance and faithfulness evaluators.
-   Hallucination evaluation.
-   Optional LLM judge.
-   Score aggregation and hard gates.

Acceptance criteria:

-   Each evaluation records evaluator version and threshold.
-   Evaluator errors are distinct from model failures.
-   Evidence is available for failed evaluations.
-   Hard gates override aggregate score.

### Phase 6 --- LangGraph

Deliverables:

-   Benchmark graph.
-   Conditional retry/error handling.
-   Persistent state/checkpointing where needed.
-   Workflow event capture.
-   Human-review branch.
-   Agent and RAG graph test prototypes.

Acceptance criteria:

-   Graph runs are isolated by experiment/run.
-   Failed nodes are visible.
-   Retries are bounded.
-   Sensitive state is not exposed in logs.

### Phase 7 --- External Integrations

Deliverables:

-   REST application adapter.
-   OpenAI-compatible adapter.
-   LangChain instrumentation.
-   LangGraph instrumentation.
-   SDK prototype.
-   Input/output schema mapping.

Acceptance criteria:

-   Existing applications can be tested without requiring source upload.
-   Trace capture is configurable and redacted.
-   Integration failures are diagnosable.

### Phase 8 --- Advanced Test Suites

Deliverables:

-   RAG.
-   Agent/tool usage.
-   Security/red team.
-   Privacy.
-   Performance/load.
-   Regression.
-   Human review.

### Phase 9 --- Dashboard

Deliverables:

-   Overview.
-   Model registry.
-   Application integrations.
-   Dataset manager.
-   Benchmark studio.
-   Execution monitor.
-   Model comparison.
-   Failure analysis.
-   Agent trace viewer.
-   Reports.

### Phase 10 --- Deployment and CI/CD

Deliverables:

-   Docker.
-   Environment-specific configuration.
-   Database migrations.
-   Cloud deployment.
-   Local worker.
-   CI test pipeline.
-   Backup and recovery plan.

------------------------------------------------------------------------

## 19. Initial MVP Acceptance Criteria

The first usable MVP is complete when:

1.  A user can register at least two model providers or models.
2.  The user can test provider connectivity.
3.  The user can import a versioned JSON/JSONL dataset.
4.  The user can select multiple models for an experiment.
5.  The benchmark runner executes the same cases against all selected
    models.
6.  The system stores prompts, outputs, timing and available usage
    metadata.
7.  At least three evaluators work: exact/rule-based, semantic and
    LLM-judge or another calibrated evaluator.
8.  The platform calculates metric scores and applies hard gates.
9.  The user can compare models side by side.
10. The user can inspect individual failures.
11. The user can export experiment results as JSON or CSV.
12. The backend and evaluator modules have automated tests.
13. Experiment results are reproducible from stored configuration and
    versioned dataset references.

------------------------------------------------------------------------

## 20. Initial Development Commands

Use Python 3.12 and `uv` for the initial environment.

``` bash
mkdir modelbench-ai
cd modelbench-ai

uv init --package --python 3.12
uv python pin 3.12
uv sync

uv add fastapi "uvicorn[standard]"
uv add pydantic pydantic-settings httpx
uv add sqlalchemy alembic asyncpg
uv add python-dotenv structlog

uv add langchain-core langgraph
uv add langchain-ollama langchain-openai

uv add --dev pytest pytest-asyncio pytest-cov ruff mypy
```

Add DeepEval, RAGAS, Promptfoo and additional provider packages in their
respective implementation phases. Pin versions and validate
compatibility rather than installing every optional integration at
project creation.

Run the initial API:

``` bash
uv run uvicorn modelbench.main:app --reload
```

Run tests:

``` bash
uv run pytest -v
```

------------------------------------------------------------------------

## 21. Initial Reference Resources

-   FastAPI: https://fastapi.tiangolo.com/
-   LangChain: https://docs.langchain.com/
-   LangGraph: https://docs.langchain.com/oss/python/langgraph/overview
-   SQLAlchemy: https://docs.sqlalchemy.org/
-   Alembic: https://alembic.sqlalchemy.org/
-   Pydantic: https://docs.pydantic.dev/
-   DeepEval: https://docs.confident-ai.com/
-   RAGAS: https://docs.ragas.io/
-   Promptfoo: https://www.promptfoo.dev/docs/
-   OpenTelemetry: https://opentelemetry.io/docs/
-   Ollama: https://ollama.com/

------------------------------------------------------------------------

## 22. Immediate Next Steps

Do the following in order:

1.  Create the `modelbench-ai` repository.
2.  Initialize Python 3.12 and `uv`.
3.  Create the initial `src/modelbench` package.
4.  Implement FastAPI app, settings and logging.
5.  Add health/readiness endpoints.
6.  Add pytest and pass the first API test.
7.  Commit the foundation.
8.  Start Phase 2 by implementing the provider interface and Ollama
    adapter.

**Do not build the full dashboard or all evaluator types before the
provider and benchmark foundations are working.** The first engineering
objective is a reliable, reproducible benchmark run across two models.
