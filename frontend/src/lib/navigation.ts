import type { IconName } from "@/components/ui/icon";

export interface AppRoute {
  href: string;
  navLabel: string;
  pageTitle: string;
  metaTitle: string;
  description: string;
  icon: IconName;
  plannedScope: readonly [string, string, string];
  requiredPermission?: string;
}

export interface NavGroup {
  label: string;
  routes: readonly AppRoute[];
}

export const navGroups: readonly NavGroup[] = [
  {
    label: "Workspace",
    routes: [
      {
        href: "/overview",
        navLabel: "Overview",
        pageTitle: "Overview",
        metaTitle: "Overview",
        description:
          "Monitor AI quality, reliability, and benchmark performance.",
        icon: "dashboard",
        plannedScope: [
          "Quality and execution KPI summaries",
          "Trend, comparison, and quality-dimension charts",
          "Recent executions and activity feeds",
        ],
      },
    ],
  },
  {
    label: "Testing",
    routes: [
      {
        href: "/models",
        navLabel: "Models",
        pageTitle: "Models Registry",
        metaTitle: "Models Registry",
        description:
          "Register, test connectivity, and manage foundation models and custom OpenAI-compatible endpoints.",
        icon: "hub",
        plannedScope: [
          "Model registry table with provider filters and search",
          "Connect Model Endpoint workflow",
          "Connection test, verification status, and error reporting",
        ],
      },
      {
        href: "/applications",
        navLabel: "Applications",
        pageTitle: "Applications",
        metaTitle: "Applications",
        description:
          "Connect external AI applications, configure request/response schemas, and monitor endpoint health.",
        icon: "api",
        plannedScope: [
          "Application integration registry with health status",
          "Connect Application and request/response mapping forms",
          "Connection tests and disconnect confirmation",
        ],
      },
      {
        href: "/datasets",
        navLabel: "Datasets",
        pageTitle: "Datasets",
        metaTitle: "Datasets",
        description:
          "Manage versioned golden evaluation datasets in JSON, JSONL, and CSV formats.",
        icon: "database",
        plannedScope: [
          "Dataset registry with format and category filters",
          "JSONL/CSV import and schema validation",
          "Immutable versions and test-case editor",
        ],
      },
      {
        href: "/test-suites",
        navLabel: "Test Suites",
        pageTitle: "Test Suites",
        metaTitle: "Test Suites",
        description:
          "Pick, inspect, and version reusable grading suites, check dataset fit, and launch Benchmark Studio.",
        icon: "checklist",
        plannedScope: [
          "Suite library with dataset-fit recommendations",
          "Plain-language evaluator and scoring breakdowns",
          "Immutable suite versions and recorded run history",
        ],
      },
      {
        href: "/benchmark-studio",
        navLabel: "Benchmark Studio",
        pageTitle: "Benchmark Studio",
        metaTitle: "Benchmark Studio",
        description:
          "Configure target models, datasets, test suites, evaluators, and execution thresholds.",
        icon: "tune",
        plannedScope: [
          "Multi-step benchmark configuration",
          "Model, dataset, suite, and evaluator selection",
          "Configuration review and execution launch",
        ],
      },
      {
        href: "/executions",
        navLabel: "Executions",
        pageTitle: "Execution Details",
        metaTitle: "Execution Details",
        description:
          "Inspect benchmark execution results, test-case verdicts, and evaluator evidence.",
        icon: "play-circle",
        plannedScope: [
          "Execution summary and quality metrics",
          "Test-case results with pass/fail filters",
          "Case inspector evidence and report export",
        ],
      },
      {
        href: "/comparisons",
        navLabel: "Comparisons",
        pageTitle: "Model & App Comparisons",
        metaTitle: "Comparisons",
        description:
          "Side-by-side quality, latency, and cost evaluation under controlled benchmark conditions.",
        icon: "compare",
        plannedScope: [
          "Controlled side-by-side model and application comparison",
          "Quality, latency, and cost visualizations",
          "Metric matrix with category leaders",
        ],
      },
    ],
  },
  {
    label: "Evaluation",
    routes: [
      {
        href: "/evaluators",
        navLabel: "Evaluators",
        pageTitle: "Evaluators",
        metaTitle: "Evaluators",
        description:
          "Manage deterministic and LLM-based scoring engines, thresholds, and calibration.",
        icon: "rule",
        plannedScope: [
          "Deterministic and LLM-based evaluator registry",
          "Threshold, engine, and calibration configuration",
          "Evaluation preview and calibration runs",
        ],
      },
      {
        href: "/rag-testing",
        navLabel: "RAG Testing",
        pageTitle: "RAG Evaluation",
        metaTitle: "RAG Testing",
        description:
          "Evaluate retrieval quality and grounded generation separately.",
        icon: "search",
        plannedScope: [
          "Retrieval precision, recall, and relevance metrics",
          "Answer faithfulness and citation metrics",
          "Failed-case root causes and RAG inspector",
        ],
      },
      {
        href: "/agent-testing",
        navLabel: "Agent Testing",
        pageTitle: "Agent Testing",
        metaTitle: "Agent Testing",
        description:
          "Evaluate multi-step agent workflows, tool invocations, argument correctness, and retry recovery.",
        icon: "account-tree",
        plannedScope: [
          "Agent workflow metrics and registered agents",
          "Step, node, and tool-call execution traces",
          "Retry, failure, and policy-compliance evidence",
        ],
      },
      {
        href: "/security-red-team",
        navLabel: "Security & Red Team",
        pageTitle: "Security & Red Team",
        metaTitle: "Security & Red Team",
        description:
          "DeepEval-style red-team scenario library, adversarial metrics, vulnerability triage, and remediation verification.",
        icon: "shield",
        plannedScope: [
          "Scenario packs with OWASP, vulnerability, and attack-method coverage",
          "One-click pack import into Benchmark Studio with recommended suites",
          "Findings triage, adversarial evidence, remediation, and retest workflow",
        ],
      },
      {
        href: "/performance-cost",
        navLabel: "Performance & Cost",
        pageTitle: "Performance & Cost",
        metaTitle: "Performance & Cost",
        description:
          "Track latency percentiles, throughput, token consumption, and cost efficiency across models and apps.",
        icon: "speed",
        plannedScope: [
          "Latency, throughput, and token metrics",
          "Cost efficiency and SLA thresholds",
          "Model, application, provider, and date filters",
        ],
      },
    ],
  },
  {
    label: "Quality Management",
    routes: [
      {
        href: "/regression-gates",
        navLabel: "Regression & Release Gates",
        pageTitle: "Regression & Release Gates",
        metaTitle: "Regression & Release Gates",
        description:
          "Enforce quality baselines and hard security blockers before promoting models or AI applications.",
        icon: "verified",
        plannedScope: [
          "Release gate registry and outcomes",
          "Policy thresholds and hard blockers",
          "Baseline and latest regression comparison",
        ],
      },
      {
        href: "/human-review",
        navLabel: "Human Review",
        pageTitle: "Human Review Queue",
        metaTitle: "Human Review",
        description:
          "Adjudicate uncertain LLM-judge scores, override false positives, and escalate reviewer disagreements.",
        icon: "rate-review",
        plannedScope: [
          "Review queue with priority and status",
          "Case context and LLM-judge disagreement details",
          "Adjudication decisions and audit rationale",
        ],
      },
      {
        href: "/reports",
        navLabel: "Reports",
        pageTitle: "Reports Library",
        metaTitle: "Reports",
        description:
          "Generate, audit, and export executive AI quality, security, and release-readiness reports.",
        icon: "assessment",
        plannedScope: [
          "Report library with category filters",
          "Executive and technical report previews",
          "CSV and PDF export actions",
        ],
      },
    ],
  },
  {
    label: "Administration",
    routes: [
      {
        href: "/access-requests",
        navLabel: "Access Requests",
        pageTitle: "Access Requests",
        metaTitle: "Access Requests",
        description:
          "Review public account requests, approve workspace accounts, and share one-time password-setting links.",
        icon: "inbox",
        requiredPermission: "access_requests:read",
        plannedScope: [
          "Pending, approved, and rejected request queue",
          "Admin review notes, approve, and reject actions",
          "One-time password-setting link generation and copy fallback",
        ],
      },
      {
        href: "/settings",
        navLabel: "Settings",
        pageTitle: "Workspace Settings",
        metaTitle: "Settings",
        description:
          "Configure workspace defaults, model providers, RBAC roles, API keys, execution policies, alerts, and audit logs.",
        icon: "settings",
        requiredPermission: "settings:read",
        plannedScope: [
          "Workspace defaults and provider credentials",
          "Users, roles, API keys, and integrations",
          "Execution policies, notifications, and audit logs",
        ],
      },
    ],
  },
];

export const allRoutes: readonly AppRoute[] = navGroups.flatMap((group) => [
  ...group.routes,
]);

export function getRoute(href: string): AppRoute {
  const route = allRoutes.find((candidate) => candidate.href === href);

  if (!route) {
    throw new Error(`Unknown application route: ${href}`);
  }

  return route;
}

export function findRouteForPath(
  pathname: string,
): { route: AppRoute; group: NavGroup } | undefined {
  const normalizedPath =
    pathname.length > 1 && pathname.endsWith("/")
      ? pathname.slice(0, -1)
      : pathname;
  const lookupPath = normalizedPath === "/" ? "/overview" : normalizedPath;

  for (const group of navGroups) {
    for (const route of group.routes) {
      if (
        lookupPath === route.href ||
        lookupPath.startsWith(`${route.href}/`)
      ) {
        return { route, group };
      }
    }
  }

  return undefined;
}

export function isRouteActive(pathname: string, href: string): boolean {
  const normalizedPath =
    pathname.length > 1 && pathname.endsWith("/")
      ? pathname.slice(0, -1)
      : pathname;
  const lookupPath = normalizedPath === "/" ? "/overview" : normalizedPath;

  return lookupPath === href || lookupPath.startsWith(`${href}/`);
}

export const APP_VERSION = "0.1.0";
export const WORKSPACE_NAME = "Production AI Core";
