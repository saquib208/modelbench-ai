# Design references

This directory holds the ModelBench AI design references and design-system
artifacts. It is kept separate from production application code: the Stitch
HTML mockups are visual references only, while the real Next.js implementation
lives under `frontend/src/features/` and the FastAPI implementation lives under
`backend/src/modelbench/`.

## Directory structure

```text
design/
├── design-system/                       # Tokens, component specs, visual language
├── reference-screens/                   # 17 standalone Stitch HTML screens
│   ├── dashboard/overview.html
│   ├── models/models.html
│   ├── applications/applications.html
│   ├── datasets/datasets.html
│   ├── test-suites/test-suites.html
│   ├── benchmark-studio/benchmark-studio.html
│   ├── executions/execution-details.html
│   ├── comparisons/comparisons.html
│   ├── evaluators/evaluators.html
│   ├── rag-testing/rag-testing.html
│   ├── agent-testing/agent-testing.html
│   ├── security-red-team/security-red-team.html
│   ├── performance-cost/performance-cost.html
│   ├── regression-gates/regression-gates.html
│   ├── human-review/human-review.html
│   ├── reports/reports.html
│   └── settings/settings.html
├── assets/
│   └── screens/                         # One PNG screenshot per reference screen
└── screens/                             # Original raw Stitch archive, kept as received
```

`design/screens/` retains the original supplied zip exports and extracted
folders untouched for provenance. The canonical, organized screens live in
`design/reference-screens/`; each HTML file there was copied byte-for-byte from
the complete 17-screen export.

## Screen inventory and folder mapping

All 17 HTML files are standalone, complete documents. Each preserves the
original Stitch HTML, CSS, JavaScript, inline SVGs, Tailwind configuration and
content without visual or functional modification.

| Screen | HTML title | Reference file | Original Stitch folder | Screenshot |
| --- | --- | --- | --- | --- |
| Overview | Overview — ModelBench AI | `design/reference-screens/dashboard/overview.html` | `overview_dashboard` | `design/assets/screens/overview.png` |
| Models | Models Registry — ModelBench AI | `design/reference-screens/models/models.html` | `models_registry` | `design/assets/screens/models.png` |
| Applications | Applications — ModelBench AI | `design/reference-screens/applications/applications.html` | `applications` | `design/assets/screens/applications.png` |
| Datasets | Datasets — ModelBench AI | `design/reference-screens/datasets/datasets.html` | `datasets` | `design/assets/screens/datasets.png` |
| Test Suites | Test Suites — ModelBench AI | `design/reference-screens/test-suites/test-suites.html` | `test_suites` | `design/assets/screens/test-suites.png` |
| Benchmark Studio | Benchmark Studio — ModelBench AI | `design/reference-screens/benchmark-studio/benchmark-studio.html` | `benchmark_studio` | `design/assets/screens/benchmark-studio.png` |
| Execution Details | Execution Details — ModelBench AI | `design/reference-screens/executions/execution-details.html` | `execution_details` | `design/assets/screens/execution-details.png` |
| Comparisons | Comparisons — ModelBench AI | `design/reference-screens/comparisons/comparisons.html` | `comparisons` | `design/assets/screens/comparisons.png` |
| Evaluators | Evaluators — ModelBench AI | `design/reference-screens/evaluators/evaluators.html` | `evaluators` | `design/assets/screens/evaluators.png` |
| RAG Testing | RAG Testing — ModelBench AI | `design/reference-screens/rag-testing/rag-testing.html` | `rag_testing` | `design/assets/screens/rag-testing.png` |
| Agent Testing | Agent Testing — ModelBench AI | `design/reference-screens/agent-testing/agent-testing.html` | `agent_testing` | `design/assets/screens/agent-testing.png` |
| Security & Red Team | Security &amp; Red Team — ModelBench AI | `design/reference-screens/security-red-team/security-red-team.html` | `security_red_team` | `design/assets/screens/security-red-team.png` |
| Performance & Cost | Performance &amp; Cost — ModelBench AI | `design/reference-screens/performance-cost/performance-cost.html` | `performance_cost` | `design/assets/screens/performance-cost.png` |
| Regression & Release Gates | Regression &amp; Release Gates — ModelBench AI | `design/reference-screens/regression-gates/regression-gates.html` | `regression_release_gates` | `design/assets/screens/regression-gates.png` |
| Human Review | Human Review — ModelBench AI | `design/reference-screens/human-review/human-review.html` | `human_review` | `design/assets/screens/human-review.png` |
| Reports | Reports — ModelBench AI | `design/reference-screens/reports/reports.html` | `reports` | `design/assets/screens/reports.png` |
| Settings | Settings — ModelBench AI | `design/reference-screens/settings/settings.html` | `settings` | `design/assets/screens/settings.png` |

## Usage

- Use the HTML references as visual and interaction targets, not as files to
  import into the frontend.
- The mockups reference Tailwind CSS and Google Fonts via CDN, so open them in
  a browser with network access for the intended rendering.
- Implement the frontend one module at a time, starting with the shared
  application shell (sidebar, header, navigation and design tokens), followed by
  Overview and Models, so all screens share one consistent system.
