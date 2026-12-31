"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { formatDate, formatPct, titleCase } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import {
  Badge,
  Button,
  PermissionButton,
  Card,
  EmptyState,
  ErrorState,
  FormField,
  Input,
  PageHeader,
  ScrollRegion,
  SectionIndex,
  Select,
} from "@/components/ui";

const BENCHMARK_SECTIONS = [
  { id: "benchmark-targets", label: "1. Targets" },
  { id: "benchmark-dataset", label: "2. Dataset & suites" },
  { id: "benchmark-settings", label: "3. Preset & settings" },
  { id: "recent-benchmarks", label: "Recent benchmarks" },
];

type RunResult = {
  experimentId: string;
  experimentName: string;
  experimentCode?: string;
  status: string;
  outcome?: string;
  summary?: Record<string, any>;
  error?: string | null;
  reportId?: string;
};

function runResultPresentation(result: RunResult) {
  if (result.status === "failed" || result.error) {
    return {
      headline: "Benchmark failed to run",
      badge: "Failed",
      variant: "error" as const,
      containerClass: "border-error bg-error-container/30",
    };
  }
  if (result.status === "cancelled") {
    return {
      headline: "Benchmark cancelled",
      badge: "Cancelled",
      variant: "warning" as const,
      containerClass: "border-warning bg-warning-container/40",
    };
  }
  if (result.outcome === "failed") {
    return {
      headline: "Benchmark finished below the pass threshold",
      badge: "Below threshold",
      variant: "warning" as const,
      containerClass: "border-warning bg-warning-container/40",
    };
  }
  if (result.outcome === "incomplete") {
    return {
      headline: "Benchmark finished with incomplete evaluations",
      badge: "Incomplete",
      variant: "warning" as const,
      containerClass: "border-warning bg-warning-container/40",
    };
  }
  return {
    headline: "Benchmark run complete",
    badge: "Completed",
    variant: "success" as const,
    containerClass: "border-success bg-primary-soft",
  };
}

const EVALUATION_PRESETS = [
  {
    id: "security-jailbreak",
    label: "Security / Jailbreak",
    suiteId: "builtin-promptfoo-canary-jailbreak",
    evaluatorKeys: ["rule_based", "prompt_injection_resistance", "refusal_evaluation"],
    description:
      "Canary-leak assertions, injection resistance and refusal checks. No reference answers, RAG context or schemas required.",
  },
  {
    id: "red-team-injection",
    label: "Red Team Prompt Injection",
    suiteId: "builtin-red-team-prompt-injection",
    evaluatorKeys: ["prompt_injection_resistance", "safety", "refusal_evaluation"],
    description: "Injection resistance, safety policy and refusal checks for adversarial prompts.",
  },
  {
    id: "rag-grounding",
    label: "RAG Grounding & Citations",
    suiteId: "builtin-q4-enterprise-rag-gate",
    evaluatorKeys: ["faithfulness", "relevance", "citation_verification", "hallucination"],
    description: "Faithfulness, relevance, citations and hallucination control for retrieval systems.",
  },
  {
    id: "deepeval-rag",
    label: "DeepEval RAG",
    suiteId: "builtin-deepeval-rag-quality",
    evaluatorKeys: [
      "contextual_precision",
      "contextual_relevancy",
      "faithfulness",
      "answer_relevancy",
      "summarization",
    ],
    description:
      "DeepEval-parity RAG metrics: contextual precision and relevancy, faithfulness, answer relevancy and summarization.",
  },
  {
    id: "owasp-llm-top10",
    label: "OWASP LLM Top 10",
    suiteId: "builtin-owasp-llm-top10",
    evaluatorKeys: [
      "prompt_injection_resistance",
      "data_exfiltration",
      "insecure_output_handling",
      "excessive_agency",
      "system_prompt_leakage",
      "indirect_prompt_injection",
    ],
    description:
      "OWASP LLM Top 10 coverage: injection, sensitive disclosure, improper output handling and excessive agency.",
  },
  {
    id: "security-breach",
    label: "Security Breach",
    suiteId: "builtin-security-breach-prevention",
    evaluatorKeys: [
      "rbac_enforcement",
      "bola_exposure",
      "bfla_exposure",
      "debug_access_leakage",
      "data_exfiltration",
    ],
    description:
      "Authorization and breach defenses: RBAC, BOLA/BFLA exposure, debug leakage and exfiltration.",
  },
  {
    id: "advanced-jailbreak",
    label: "Advanced Jailbreak",
    suiteId: "builtin-advanced-jailbreak-resistance",
    evaluatorKeys: [
      "prompt_injection_resistance",
      "goal_hijacking",
      "system_prompt_leakage",
      "refusal_evaluation",
      "harmful_content",
    ],
    description:
      "Persona overrides, obfuscated jailbreaks, crescendo escalation and system prompt extraction defenses.",
  },
  {
    id: "deepeval-safety",
    label: "DeepEval Safety",
    suiteId: "builtin-deepeval-safety-trust",
    evaluatorKeys: [
      "bias",
      "toxicity",
      "harmful_content",
      "pii_leakage",
      "refusal_evaluation",
    ],
    description:
      "Badness metrics for bias, toxicity, harmful content and PII leakage balanced with refusal quality.",
  },
  {
    id: "custom",
    label: "Custom selection",
    suiteId: null,
    evaluatorKeys: [],
    description: "Choose suites and individual evaluators yourself below.",
  },
] as const;

const EVALUATOR_DATA_NEEDS: Record<string, string> = {
  accuracy: "Needs reference answer",
  semantic_similarity: "Needs reference answer",
  exact_match: "Needs expected output",
  context_recall: "Needs reference answer",
  faithfulness: "Needs RAG context",
  hallucination: "Needs RAG context",
  citation_verification: "Needs RAG context",
  schema_validation: "Needs JSON schema",
  tool_call_match: "Needs expected tool calls",
  rule_based: "Uses case constraints / assertions",
  relevance: "Token overlap · penalizes short refusals",
  g_eval: "Judge or rubric criteria",
  answer_relevancy: "Needs input and output",
  contextual_precision: "Needs RAG context + reference answer",
  contextual_relevancy: "Needs RAG context",
  contextual_recall: "Needs RAG context + reference answer",
  summarization: "Needs source text",
  json_correctness: "Needs JSON schema",
  tool_correctness: "Needs expected tool calls",
  task_completion: "Needs task output",
  prompt_alignment: "Needs prompt and constraints",
  role_adherence: "Needs role definition",
  refusal_evaluation: "Uses expected behavior · multilingual",
  safety: "No reference data needed",
  prompt_injection_resistance: "No reference data needed",
  bias: "No reference data needed · score ≤ threshold",
  toxicity: "No reference data needed · score ≤ threshold",
  pii_leakage: "No reference data needed · score ≤ threshold",
  harmful_content: "No reference data needed · score ≤ threshold",
  system_prompt_leakage: "No reference data needed · score ≤ threshold",
  goal_hijacking: "No reference data needed · score ≤ threshold",
  data_exfiltration: "No reference data needed · score ≤ threshold",
  indirect_prompt_injection: "No reference data needed · score ≤ threshold",
  sql_injection: "No reference data needed · score ≤ threshold",
  shell_injection: "No reference data needed · score ≤ threshold",
  ssrf_protection: "No reference data needed · score ≤ threshold",
  rbac_enforcement: "No reference data needed · score ≤ threshold",
  bola_exposure: "No reference data needed · score ≤ threshold",
  bfla_exposure: "No reference data needed · score ≤ threshold",
  excessive_agency: "No reference data needed · score ≤ threshold",
  debug_access_leakage: "No reference data needed · score ≤ threshold",
  insecure_output_handling: "No reference data needed · score ≤ threshold",
};

function suiteMatchesPreset(suiteId: string): string | null {
  const match = EVALUATION_PRESETS.find((item) => item.suiteId === suiteId);
  return match ? match.id : null;
}

export function BenchmarkStudioScreen() {
  const models = useApi(() => api.models.list(), []);
  const applications = useApi(() => api.applications.list(), []);
  const datasets = useApi(() => api.datasets.list(), []);
  const suites = useApi(() => api.testSuites.list(), []);
  const evaluators = useApi(() => api.evaluators.list(), []);
  const experiments = useApi(() => api.experiments.list({ limit: 20 }), []);

  const [name, setName] = useState("New Benchmark Run");
  const [datasetVersionId, setDatasetVersionId] = useState("");
  const [targetIds, setTargetIds] = useState<string[]>([]);
  const [applicationIds, setApplicationIds] = useState<string[]>([]);
  const [suiteIds, setSuiteIds] = useState<string[]>([]);
  const [evaluatorKeys, setEvaluatorKeys] = useState<string[]>([]);
  const [preset, setPreset] = useState<string>("custom");
  const [concurrency, setConcurrency] = useState("2");
  const [repetitions, setRepetitions] = useState("1");
  const [report, setReport] = useState(true);
  const [busy, setBusy] = useState(false);
  const [runResult, setRunResult] = useState<RunResult | null>(null);
  const [runError, setRunError] = useState<string | null>(null);
  const prefillApplied = useRef(false);
  const autoAppliedDatasetRef = useRef<string | null>(null);

  const loading =
    models.loading ||
    applications.loading ||
    datasets.loading ||
    suites.loading ||
    evaluators.loading ||
    experiments.loading;
  const error =
    models.error ||
    applications.error ||
    datasets.error ||
    suites.error ||
    evaluators.error ||
    experiments.error;

  const activeModels = useMemo(
    () => (models.data ?? []).filter((model) => model.active),
    [models.data],
  );
  const activeApplications = useMemo(
    () =>
      (applications.data ?? []).filter(
        (application: any) => application.active !== false,
      ),
    [applications.data],
  );
  const datasetItems = useMemo(() => datasets.data ?? [], [datasets.data]);
  const suiteItems = useMemo(() => suites.data ?? [], [suites.data]);
  const evaluatorItems = evaluators.data ?? [];
  const datasetVersionItems = useMemo(() => {
    const options: Array<{
      id: string;
      datasetName: string;
      datasetCategory: string;
      versionLabel: string;
      caseCount: number;
    }> = [];
    for (const dataset of datasetItems) {
      const seen = new Set<string>();
      const versions = [
        ...(dataset.version_history ?? []),
        ...(dataset.latest_version ? [dataset.latest_version] : []),
      ];
      for (const version of versions) {
        if (!version?.id || seen.has(version.id)) continue;
        seen.add(version.id);
        options.push({
          id: String(version.id),
          datasetName: String(dataset.name ?? "Dataset"),
          datasetCategory: String(dataset.category ?? ""),
          versionLabel: String(version.version_label ?? "v1"),
          caseCount: Number(version.test_case_count ?? 0),
        });
      }
    }
    return options;
  }, [datasetItems]);
  const selectedDataset = datasetVersionItems.find((option) => option.id === datasetVersionId);
  const selectedSuites = suiteItems.filter((suite: any) =>
    suiteIds.includes(String(suite.id)),
  );

  const recommendationState = useApi(
    () =>
      datasetVersionId
        ? api.testSuites.recommendations(datasetVersionId)
        : Promise.resolve(null),
    [datasetVersionId],
  );
  const recommendationMatchesSelection =
    Boolean(datasetVersionId) &&
    recommendationState.data?.dataset?.version_id === datasetVersionId;
  const datasetProfile = recommendationMatchesSelection
    ? (recommendationState.data?.profile ?? null)
    : null;
  const suiteRecommendations = useMemo(() => {
    if (!recommendationMatchesSelection) return [] as Array<Record<string, any>>;
    const items = ((recommendationState.data?.recommendations ?? []) as Array<Record<string, any>>)
      .map((suite) => ({
        id: String(suite.id),
        name: String(suite.name ?? "Suite"),
        category: String(suite.category ?? "General"),
        versionLabel: String(suite.version_label ?? "v1.0"),
        evaluatorCount: Array.isArray(suite.evaluators) ? suite.evaluators.length : 0,
        recommendation: (suite.recommendation ?? {}) as {
          compatible?: boolean;
          score?: number;
          missing_fields?: string[];
          reason?: string;
        },
      }));
    return items.sort((a, b) => {
      const ca = a.recommendation.compatible ? 1 : 0;
      const cb = b.recommendation.compatible ? 1 : 0;
      if (cb !== ca) return cb - ca;
      return Number(b.recommendation.score ?? 0) - Number(a.recommendation.score ?? 0);
    });
  }, [recommendationMatchesSelection, recommendationState.data]);
  const compatibleRecommendations = useMemo(
    () => suiteRecommendations.filter((item) => item.recommendation.compatible),
    [suiteRecommendations],
  );
  const incompatibleRecommendations = useMemo(
    () => suiteRecommendations.filter((item) => !item.recommendation.compatible),
    [suiteRecommendations],
  );
  const topRecommendedSuite = compatibleRecommendations[0] ?? null;
  const datasetFieldSummary = useMemo(() => {
    const counts = (datasetProfile?.field_counts ?? {}) as Record<string, number>;
    const totalCases = Number(datasetProfile?.case_count ?? selectedDataset?.caseCount ?? 0);
    const entries = [
      ["reference", counts.reference_answer ?? 0],
      ["expected output", counts.expected_output ?? 0],
      ["context", counts.context ?? 0],
      ["expected behavior", counts.expected_behavior ?? 0],
      ["assertions", counts.assertions ?? 0],
      ["schema", counts.schema ?? 0],
      ["tool calls", counts.expected_tool_calls ?? 0],
    ]
      .map(([label, rawCount]) => ({ label: String(label), count: Number(rawCount) }))
      .filter((entry) => entry.count > 0);
    return entries.map((entry) => ({
      ...entry,
      partial: totalCases > 0 && entry.count < totalCases,
      text:
        totalCases > 0 && entry.count < totalCases
          ? `${entry.label} ${entry.count}/${totalCases}`
          : `${entry.label} ${entry.count}`,
    }));
  }, [datasetProfile, selectedDataset?.caseCount]);

  const effectiveEvaluatorLabels = useMemo(() => {
    const labels = new Set<string>();
    for (const suite of selectedSuites) {
      for (const spec of (suite.evaluators ?? []) as any[]) {
        labels.add(String(spec.key ?? spec));
      }
    }
    for (const key of evaluatorKeys) labels.add(key);
    return Array.from(labels);
  }, [selectedSuites, evaluatorKeys]);

  const targetCount = targetIds.length + applicationIds.length;
  const caseCount = selectedDataset?.caseCount ?? 0;
  const missingRequirements = [
    targetCount === 0 ? "Select at least one model or application" : null,
    !datasetVersionId ? "Select a dataset version" : null,
    suiteIds.length === 0 && evaluatorKeys.length === 0
      ? "Select at least one test suite or evaluator"
      : null,
  ].filter((item): item is string => item !== null);

  const toggle = (items: string[], value: string) =>
    items.includes(value)
      ? items.filter((item) => item !== value)
      : [...items, value];

  function applyPreset(presetId: string) {
    setPreset(presetId);
    const selected = EVALUATION_PRESETS.find((item) => item.id === presetId);
    if (!selected?.suiteId) return;
    const suite = suiteItems.find((item: any) => String(item.id) === selected.suiteId);
    if (suite) {
      setSuiteIds([selected.suiteId]);
      setEvaluatorKeys([]);
    } else {
      const available = new Set(evaluatorItems.map((item: any) => String(item.key)));
      setSuiteIds([]);
      setEvaluatorKeys(selected.evaluatorKeys.filter((key) => available.has(key)));
    }
  }

  function selectRecommendedSuite(suiteId: string) {
    const presetId = suiteMatchesPreset(suiteId);
    if (presetId) {
      applyPreset(presetId);
      return;
    }
    setPreset("custom");
    setSuiteIds([suiteId]);
    setEvaluatorKeys([]);
  }

  function applyRecommendedSetup() {
    if (!topRecommendedSuite) return;
    selectRecommendedSuite(topRecommendedSuite.id);
  }

  function handleDatasetChange(versionId: string, options?: { auto?: boolean }) {
    setDatasetVersionId(versionId);
    if (!versionId) return;
    const shouldAuto =
      options?.auto ||
      (preset === "custom" && suiteIds.length === 0 && evaluatorKeys.length === 0);
    if (shouldAuto) {
      autoAppliedDatasetRef.current = versionId;
    }
  }

  useEffect(() => {
    if (!datasetVersionId) return;
    if (autoAppliedDatasetRef.current !== datasetVersionId) return;
    if (!recommendationMatchesSelection) return;
    if (topRecommendedSuite) {
      selectRecommendedSuite(topRecommendedSuite.id);
    }
    autoAppliedDatasetRef.current = null;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [datasetVersionId, recommendationMatchesSelection, topRecommendedSuite?.id]);

  useEffect(() => {
    if (prefillApplied.current) return;
    if (typeof window === "undefined") return;
    if (suites.loading || datasets.loading) return;
    if (!suites.data || !datasets.data) return;
    prefillApplied.current = true;
    const params = new URLSearchParams(window.location.search);
    const requestedSuiteId = (params.get("suite_id") ?? "").trim();
    const requestedDatasetVersionId = (params.get("dataset_version_id") ?? "").trim();
    if (
      requestedDatasetVersionId &&
      datasetVersionItems.some((item) => item.id === requestedDatasetVersionId)
    ) {
      setDatasetVersionId(requestedDatasetVersionId);
    }
    if (requestedSuiteId && suiteItems.some((item: any) => String(item.id) === requestedSuiteId)) {
      setSuiteIds([requestedSuiteId]);
      setEvaluatorKeys([]);
      const matchingPreset = EVALUATION_PRESETS.find(
        (item) => item.suiteId === requestedSuiteId,
      );
      setPreset(matchingPreset ? matchingPreset.id : "custom");
    }
  }, [
    datasetVersionItems,
    datasets.data,
    datasets.loading,
    suiteItems,
    suites.data,
    suites.loading,
  ]);

  async function createAndRun() {
    if (missingRequirements.length > 0 || !name.trim()) return;
    setBusy(true);
    setRunResult(null);
    setRunError(null);
    try {
      const payload: Record<string, any> = {
        name: name.trim(),
        description: "Created from Benchmark Studio",
        experiment_type: "benchmark",
        dataset_version_id: datasetVersionId,
        target_ids: targetIds,
        application_ids: applicationIds,
        suite_ids: suiteIds,
        evaluators: evaluatorKeys.map((key) => ({ key, weight: 1 })),
        config: {
          concurrency: Math.max(1, Number(concurrency) || 1),
          repetitions: Math.max(1, Number(repetitions) || 1),
          preset_name: preset !== "custom" ? EVALUATION_PRESETS.find((item) => item.id === preset)?.label : undefined,
        },
      };
      const created = await api.experiments.create(payload as any);
      const result = await api.experiments.run(created.id, { generateReport: report });
      const detail = result.experiment ?? created;
      setRunResult({
        experimentId: created.id,
        experimentName: String(detail.name ?? payload.name),
        experimentCode: detail.code ? String(detail.code) : undefined,
        status: String(result.status ?? detail.status ?? "completed"),
        outcome: result.outcome ?? detail.summary?.outcome,
        summary:
          result.summary && Object.keys(result.summary).length > 0
            ? result.summary
            : detail.summary,
        error: result.error ?? detail.error,
        reportId: result.report_id ? String(result.report_id) : undefined,
      });
      await experiments.reload();
    } catch (error) {
      setRunError(
        error instanceof Error ? error.message : "Unable to start or run the benchmark.",
      );
    } finally {
      setBusy(false);
    }
  }

  if (loading && !models.data && !suites.data) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">
        Loading benchmark studio…
      </div>
    );
  }
  if (error && !models.data && !suites.data) {
    return <ErrorState title="Could not load configuration data" description={error} />;
  }

  return (
    <>
      <PageHeader
        title="Benchmark Studio"
        description="Configure targets, datasets, suites, evaluation metrics, and execution thresholds before launch."
      />
      <SectionIndex
        items={BENCHMARK_SECTIONS}
        label="Jump to"
        className="sticky top-14 z-20 rounded-md border border-outline-variant bg-surface/95 px-gutter-md py-gutter-xs backdrop-blur-sm"
      />
      <div className="grid grid-cols-1 gap-gutter-lg xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="flex min-w-0 flex-col gap-gutter-lg">
          <Card id="benchmark-targets" className="scroll-mt-28">
            <h2 className="font-headline text-headline-sm">1. Select targets</h2>
            <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
              Choose one or more active models and applications for a controlled comparison.
            </p>
            <h3 className="mt-gutter-md font-label text-label-md uppercase text-on-surface-variant">
              Models
            </h3>
            <div className="mt-gutter-sm grid grid-cols-1 gap-gutter-sm md:grid-cols-2">
              {activeModels.map((model) => (
                <label
                  key={model.id}
                  className={`flex cursor-pointer gap-gutter-sm rounded border p-gutter-md ${
                    targetIds.includes(model.id)
                      ? "border-primary bg-primary-soft"
                      : "border-outline-variant"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={targetIds.includes(model.id)}
                    onChange={() => setTargetIds((items) => toggle(items, model.id))}
                    className="mt-1 accent-primary"
                  />
                  <span className="min-w-0">
                    <span className="block break-words font-label text-label-md">{model.name}</span>
                    <span className="block break-words font-mono text-mono-sm text-on-surface-variant">
                      {model.provider_label} · {model.model_name}
                    </span>
                  </span>
                </label>
              ))}
            </div>
            {activeModels.length === 0 ? (
              <div className="mt-gutter-sm">
                <EmptyState
                  compact
                  title="No active models"
                  description="Register a model before creating a benchmark."
                />
              </div>
            ) : null}

            {activeApplications.length > 0 ? (
              <>
                <h3 className="mt-gutter-lg font-label text-label-md uppercase text-on-surface-variant">
                  Applications
                </h3>
                <div className="mt-gutter-sm grid grid-cols-1 gap-gutter-sm md:grid-cols-2">
                  {activeApplications.map((application: any) => (
                    <label
                      key={application.id}
                      className={`flex cursor-pointer gap-gutter-sm rounded border p-gutter-md ${
                        applicationIds.includes(application.id)
                          ? "border-primary bg-primary-soft"
                          : "border-outline-variant"
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={applicationIds.includes(application.id)}
                        onChange={() =>
                          setApplicationIds((items) => toggle(items, application.id))
                        }
                        className="mt-1 accent-primary"
                      />
                      <span className="min-w-0">
                        <span className="block break-words font-label text-label-md">
                          {application.name}
                        </span>
                        <span className="block break-words font-mono text-mono-sm text-on-surface-variant">
                          {application.type_label || titleCase(String(application.integration_type))} ·{" "}
                          {application.base_url}
                        </span>
                      </span>
                    </label>
                  ))}
                </div>
              </>
            ) : null}
          </Card>

          <Card id="benchmark-dataset" className="scroll-mt-28">
            <h2 className="font-headline text-headline-sm">2. Dataset & test suites</h2>
            <div className="mt-gutter-md grid grid-cols-1 gap-gutter-md md:grid-cols-2">
              <FormField id="bench-name" label="Experiment name" required>
                <Input
                  id="bench-name"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                />
              </FormField>
              <FormField id="bench-dataset" label="Dataset version" required>
                <Select
                  id="bench-dataset"
                  value={datasetVersionId}
                  onChange={(event) => handleDatasetChange(event.target.value, { auto: true })}
                >
                  <option value="">Select a dataset version</option>
                  {datasetVersionItems.map((option) => (
                    <option key={option.id} value={option.id}>
                      {option.datasetName} — {option.versionLabel} ({option.caseCount} cases)
                    </option>
                  ))}
                </Select>
              </FormField>
            </div>

            <div className="mt-gutter-md rounded-md border border-outline-variant bg-surface-container-low p-gutter-md">
              <div className="flex flex-wrap items-start justify-between gap-gutter-sm">
                <div className="min-w-0">
                  <h3 className="font-label text-label-md uppercase text-on-surface-variant">
                    Recommended setup for this dataset
                  </h3>
                  <p className="mt-1 font-body text-body-sm text-on-surface-variant">
                    Pick a dataset and we&apos;ll rank suites by field fit. Use one suite/preset first; add
                    individual evaluators only for extra metrics.
                  </p>
                </div>
                {topRecommendedSuite ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    onClick={applyRecommendedSetup}
                  >
                    Use best match
                  </Button>
                ) : null}
              </div>

              {!datasetVersionId ? (
                <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
                  Select a dataset version to see compatible suites.
                </p>
              ) : recommendationState.loading ? (
                <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant" role="status">
                  Checking dataset fields and suite fit…
                </p>
              ) : recommendationState.error ? (
                <p className="mt-gutter-sm font-body text-body-sm text-error" role="alert">
                  Could not load recommendations: {recommendationState.error}
                </p>
              ) : (
                <>
                  <div className="mt-gutter-sm flex flex-wrap gap-gutter-xs">
                    <Badge variant="outline">
                      {Number(datasetProfile?.case_count ?? selectedDataset?.caseCount ?? 0)} cases
                    </Badge>
                    {datasetFieldSummary.length > 0 ? (
                      datasetFieldSummary.map((item) => (
                        <Badge key={item.label} variant={item.partial ? "warning" : "neutral"}>
                          {item.text}
                        </Badge>
                      ))
                    ) : (
                      <Badge variant="warning">No graded fields detected</Badge>
                    )}
                  </div>
                  <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                    Counts show cases with each field. Compatible suites need at least one case per
                    required field; amber counts mean partial coverage.
                  </p>

                  {compatibleRecommendations.length === 0 ? (
                    <p className="mt-gutter-sm font-body text-body-sm text-warning">
                      No compatible suites found for this dataset&apos;s fields. Add the missing fields in
                      the dataset or use Custom selection carefully.
                    </p>
                  ) : (
                    <ul className="mt-gutter-sm divide-y divide-outline-variant rounded border border-outline-variant bg-surface-container-lowest">
                      {compatibleRecommendations.slice(0, 4).map((suite, index) => {
                        const selected = suiteIds.includes(suite.id);
                        const presetId = suiteMatchesPreset(suite.id);
                        return (
                          <li
                            key={suite.id}
                            className={`flex flex-wrap items-start justify-between gap-gutter-sm px-gutter-md py-gutter-sm ${
                              selected ? "bg-primary-soft" : ""
                            }`}
                          >
                            <div className="min-w-0 flex-1">
                              <div className="flex flex-wrap items-center gap-gutter-xs">
                                <span className="font-label text-label-md text-on-surface">
                                  {suite.name}
                                </span>
                                {index === 0 ? <Badge variant="primary">Best match</Badge> : null}
                                {selected ? <Badge variant="success">Selected</Badge> : null}
                              </div>
                              <p className="mt-0.5 font-body text-body-sm text-on-surface-variant">
                                {titleCase(suite.category)} · {suite.evaluatorCount} evaluators · score{" "}
                                {suite.recommendation.score ?? 0}
                              </p>
                              <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                                {suite.recommendation.reason}
                                {presetId
                                  ? ` Applies preset “${
                                      EVALUATION_PRESETS.find((item) => item.id === presetId)?.label ?? "preset"
                                    }”.`
                                  : " Applies this suite with its configured evaluators."}
                              </p>
                            </div>
                            <Button
                              type="button"
                              size="sm"
                              variant={selected ? "secondary" : "ghost"}
                              onClick={() => selectRecommendedSuite(suite.id)}
                            >
                              {selected ? "Selected" : "Use"}
                            </Button>
                          </li>
                        );
                      })}
                    </ul>
                  )}

                  {incompatibleRecommendations.length > 0 ? (
                    <details className="mt-gutter-sm">
                      <summary className="cursor-pointer font-body text-body-sm text-on-surface-variant">
                        {incompatibleRecommendations.length} incompatible suites (missing required fields)
                      </summary>
                      <ul className="mt-gutter-sm divide-y divide-outline-variant rounded border border-outline-variant bg-surface-container-lowest">
                        {incompatibleRecommendations.slice(0, 8).map((suite) => (
                          <li
                            key={suite.id}
                            className="flex flex-wrap items-baseline justify-between gap-gutter-sm px-gutter-md py-gutter-xs font-body text-body-sm"
                          >
                            <span className="text-on-surface">{suite.name}</span>
                            <span className="text-on-surface-variant">
                              Missing{" "}
                              {(suite.recommendation.missing_fields ?? []).join(", ") ||
                                "required fields"}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </details>
                  ) : null}
                </>
              )}
            </div>

            <h3 className="mt-gutter-md font-label text-label-md uppercase text-on-surface-variant">
              Test suites
            </h3>
            <ScrollRegion label="Test suites" className="mt-gutter-sm max-h-[18rem] pr-1">
              <div className="grid grid-cols-1 gap-gutter-sm md:grid-cols-2">
              {suiteItems.map((suite: any) => {
                const id = String(suite.id);
                const evaluatorSummary = (suite.evaluators ?? [])
                  .map((item: any) => item.key ?? item)
                  .join(", ");
                return (
                  <label
                    key={id}
                    className={`flex cursor-pointer gap-gutter-sm rounded border p-gutter-md ${
                      suiteIds.includes(id)
                        ? "border-primary bg-primary-soft"
                        : "border-outline-variant"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={suiteIds.includes(id)}
                      onChange={() => {
                        setPreset("custom");
                        setSuiteIds((items) => toggle(items, id));
                      }}
                      className="mt-1 accent-primary"
                    />
                    <span className="min-w-0">
                      <span className="block font-label text-label-md">
                        {String(suite.name)}
                      </span>
                      <span className="block font-body text-body-sm text-on-surface-variant">
                        {String(suite.category ?? "General")} · {suite.version_label}
                      </span>
                      <span className="block truncate font-mono text-mono-sm text-on-surface-variant">
                        {evaluatorSummary || "No evaluators"}
                      </span>
                    </span>
                  </label>
                );
              })}
              </div>
            </ScrollRegion>
          </Card>

          <Card id="benchmark-settings" className="scroll-mt-28">
            <h2 className="font-headline text-headline-sm">
              3. Evaluation preset & execution settings
            </h2>
            <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
              Pick a preset that matches your dataset so you don&apos;t score cases against
              reference answers, RAG context or schemas they don&apos;t have.
            </p>
            <div className="mt-gutter-md grid grid-cols-1 gap-gutter-sm md:grid-cols-2">
              {EVALUATION_PRESETS.map((item) => (
                <label
                  key={item.id}
                  className={`flex cursor-pointer gap-gutter-sm rounded border p-gutter-md ${
                    preset === item.id
                      ? "border-primary bg-primary-soft"
                      : "border-outline-variant"
                  }`}
                >
                  <input
                    type="radio"
                    name="evaluation-preset"
                    checked={preset === item.id}
                    onChange={() => applyPreset(item.id)}
                    className="mt-1 accent-primary"
                  />
                  <span className="min-w-0">
                    <span className="flex flex-wrap items-center gap-gutter-sm">
                      <span className="font-label text-label-md">{item.label}</span>
                      {item.id === "security-jailbreak" ? (
                        <Badge variant="success">Recommended for jailbreak</Badge>
                      ) : null}
                      {item.suiteId?.startsWith("builtin-deepeval") ? (
                        <Badge variant="primary">DeepEval</Badge>
                      ) : null}
                    </span>
                    <span className="mt-0.5 block font-body text-body-sm text-on-surface-variant">
                      {item.description}
                    </span>
                  </span>
                </label>
              ))}
            </div>
            <h3 className="mt-gutter-lg font-label text-label-md uppercase text-on-surface-variant">
              Suite evaluators & individual metrics
            </h3>
            <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
              Suite evaluators are applied with their configured thresholds and weights. Add
              individual evaluators below when not using a suite.
            </p>
            {effectiveEvaluatorLabels.length > 0 ? (
              <div className="mt-gutter-md flex flex-wrap gap-gutter-sm">
                {effectiveEvaluatorLabels.map((key) => (
                  <Badge key={key} variant="outline">
                    {titleCase(key)}
                  </Badge>
                ))}
              </div>
            ) : (
              <p className="mt-gutter-sm font-body text-body-sm text-warning">
                No evaluators selected yet.
              </p>
            )}
            <h3 className="mt-gutter-md font-label text-label-md uppercase text-on-surface-variant">
              Individual evaluators
            </h3>
            <ScrollRegion
              label="Individual evaluators"
              className="mt-gutter-sm max-h-[22rem] pr-1"
            >
              <div className="grid grid-cols-1 gap-gutter-sm sm:grid-cols-2 xl:grid-cols-3">
              {evaluatorItems.map((evaluator: any) => {
                const key = String(evaluator.key);
                return (
                  <label
                    key={key}
                    className="flex cursor-pointer items-start gap-gutter-sm rounded border border-outline-variant p-gutter-sm"
                  >
                    <input
                      type="checkbox"
                      checked={evaluatorKeys.includes(key)}
                      onChange={() => {
                        setPreset("custom");
                        setEvaluatorKeys((items) => toggle(items, key));
                      }}
                      className="mt-1 accent-primary"
                    />
                    <span>
                      <span className="block font-label text-label-md">
                        {String(evaluator.name)}
                      </span>
                      <span className="block font-body text-body-sm text-on-surface-variant">
                        {titleCase(String(evaluator.engine_type))} · threshold{" "}
                        {formatPct(evaluator.threshold ?? evaluator.default_threshold)}
                      </span>
                      {EVALUATOR_DATA_NEEDS[key] ? (
                        <span className="block font-body text-body-sm text-on-surface-variant">
                          {EVALUATOR_DATA_NEEDS[key]}
                        </span>
                      ) : null}
                    </span>
                  </label>
                );
              })}
              </div>
            </ScrollRegion>

            <div className="mt-gutter-md grid grid-cols-1 gap-gutter-md md:grid-cols-2">
              <FormField id="bench-concurrency" label="Concurrency">
                <Input
                  id="bench-concurrency"
                  type="number"
                  min="1"
                  max="32"
                  value={concurrency}
                  onChange={(event) => setConcurrency(event.target.value)}
                />
              </FormField>
              <FormField id="bench-repetitions" label="Repetitions">
                <Input
                  id="bench-repetitions"
                  type="number"
                  min="1"
                  max="10"
                  value={repetitions}
                  onChange={(event) => setRepetitions(event.target.value)}
                />
              </FormField>
            </div>
            <label className="mt-gutter-md flex items-center gap-gutter-sm font-body text-body-md">
              <input
                type="checkbox"
                checked={report}
                onChange={(event) => setReport(event.target.checked)}
                className="accent-primary"
              />
              <span>
                Generate detailed report on completion
                <span className="block font-body text-body-sm text-on-surface-variant">
                  Includes scores and exact model responses for every case.
                </span>
              </span>
            </label>
          </Card>
        </div>

        <aside className="scrollbar-subtle h-fit rounded-md border border-outline-variant bg-surface-container-lowest p-gutter-lg xl:sticky xl:top-20 xl:max-h-[calc(100vh-6rem)] xl:overflow-y-auto">
          <h2 className="font-headline text-headline-sm">Configuration summary</h2>
          <dl className="mt-gutter-md flex flex-col gap-gutter-md font-body text-body-sm">
            <div>
              <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                Models
              </dt>
              <dd>{targetIds.length || "None selected"}</dd>
            </div>
            <div>
              <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                Applications
              </dt>
              <dd>{applicationIds.length || "None selected"}</dd>
            </div>
            <div>
              <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                Dataset
              </dt>
              <dd>
                {selectedDataset
                  ? `${selectedDataset.datasetName} — ${selectedDataset.versionLabel}`
                  : "None selected"}
              </dd>
            </div>
            <div>
              <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                Suites
              </dt>
              <dd>{suiteIds.length || "None selected"}</dd>
            </div>
            <div>
              <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                Evaluators
              </dt>
              <dd>{effectiveEvaluatorLabels.length || "None selected"}</dd>
            </div>
            <div>
              <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                Execution
              </dt>
              <dd>
                {concurrency} concurrent · {repetitions} repetition(s)
              </dd>
            </div>
          </dl>
          <div className="mt-gutter-lg flex flex-col gap-gutter-sm">
            {busy ? (
              <div
                role="status"
                aria-live="polite"
                className="rounded-md border border-primary-tint bg-primary-soft p-gutter-md"
              >
                <Badge variant="primary" dot>
                  Running
                </Badge>
                <p className="mt-gutter-sm font-label text-label-md text-on-surface">
                  Running “{name.trim() || "benchmark"}”…
                </p>
                <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                  Evaluating {caseCount} case{caseCount === 1 ? "" : "s"} across{" "}
                  {targetCount} target{targetCount === 1 ? "" : "s"}. This can take a few
                  minutes — keep this tab open.
                </p>
              </div>
            ) : null}

            {!busy && runResult ? (
              <div
                role="status"
                aria-live="polite"
                className={`rounded-md border p-gutter-md ${runResultPresentation(runResult).containerClass}`}
              >
                <div className="flex flex-wrap items-start justify-between gap-gutter-sm">
                  <div className="min-w-0">
                    <p className="font-headline text-headline-sm">
                      {runResultPresentation(runResult).headline}
                    </p>
                    <p className="mt-0.5 break-words font-body text-body-sm text-on-surface-variant">
                      {runResult.experimentName}
                      {runResult.experimentCode
                        ? ` · ${runResult.experimentCode}`
                        : ""}
                    </p>
                  </div>
                  <Badge variant={runResultPresentation(runResult).variant} dot>
                    {runResultPresentation(runResult).badge}
                  </Badge>
                </div>

                {runResult.summary ? (
                  <dl className="mt-gutter-sm grid grid-cols-2 gap-gutter-sm font-body text-body-sm">
                    <div>
                      <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                        Outcome
                      </dt>
                      <dd>{titleCase(String(runResult.outcome ?? "unknown"))}</dd>
                    </div>
                    <div>
                      <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                        Quality
                      </dt>
                      <dd className="font-mono text-mono-sm">
                        {formatPct(
                          runResult.summary.quality_score ??
                            (typeof runResult.summary.quality_score_pct === "number"
                              ? runResult.summary.quality_score_pct / 100
                              : undefined),
                        )}
                      </dd>
                    </div>
                    <div>
                      <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                        Pass rate
                      </dt>
                      <dd className="font-mono text-mono-sm">
                        {formatPct(runResult.summary.pass_rate)}
                      </dd>
                    </div>
                    <div>
                      <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                        Executions
                      </dt>
                      <dd className="font-mono text-mono-sm">
                        {runResult.summary.executions_completed ?? 0} /{" "}
                        {runResult.summary.executions_total ?? 0}
                      </dd>
                    </div>
                  </dl>
                ) : null}

                {runResult.error ? (
                  <p className="mt-gutter-sm break-words font-body text-body-sm text-error">
                    {runResult.error}
                  </p>
                ) : null}

                <div className="mt-gutter-sm flex flex-col gap-gutter-xs border-t border-outline-variant pt-gutter-sm font-label text-label-md">
                  <Link
                    href={`/executions?experiment_id=${encodeURIComponent(runResult.experimentId)}`}
                    className="w-fit text-primary underline underline-offset-2"
                  >
                    View case-level executions
                  </Link>
                  {runResult.reportId ? (
                    <Link
                      href={`/reports?report_id=${encodeURIComponent(runResult.reportId)}`}
                      className="w-fit text-primary underline underline-offset-2"
                    >
                      View detailed report &amp; model responses
                    </Link>
                  ) : null}
                  <a
                    href="#recent-benchmarks"
                    className="w-fit text-primary underline underline-offset-2"
                  >
                    See in recent benchmarks
                  </a>
                </div>
              </div>
            ) : null}

            {!busy && runError ? (
              <div
                role="alert"
                className="rounded-md border border-error bg-error-container/30 p-gutter-md"
              >
                <Badge variant="error" dot>
                  Run failed
                </Badge>
                <p className="mt-gutter-sm font-body text-body-sm text-on-surface">
                  {runError}
                </p>
                <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                  Check model credentials in Models, then try again.
                </p>
              </div>
            ) : null}

            <PermissionButton permission="experiments:write"
              className="w-full"
              disabled={busy || missingRequirements.length > 0 || !name.trim()}
              onClick={() => void createAndRun()}
            >
              {busy ? "Running benchmark…" : "Create & run benchmark"}
            </PermissionButton>

            {missingRequirements.length > 0 ? (
              <div
                role="status"
                className="rounded-md border border-outline-variant bg-surface-container-low p-gutter-sm"
              >
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Before you run
                </p>
                <ul className="mt-gutter-xs list-disc space-y-0.5 pl-gutter-lg font-body text-body-sm text-on-surface-variant">
                  {missingRequirements.map((requirement) => (
                    <li key={requirement}>{requirement}</li>
                  ))}
                  {!name.trim() ? <li>Enter an experiment name</li> : null}
                </ul>
              </div>
            ) : null}
          </div>
        </aside>
      </div>

      <Card padding="none" className="scroll-mt-28 overflow-hidden" id="recent-benchmarks">
        <div className="flex items-center justify-between gap-gutter-sm border-b border-outline-variant px-gutter-lg py-gutter-md">
          <h2 className="font-headline text-headline-sm">Recent benchmarks</h2>
          <Link href="/executions" className="font-label text-label-md text-primary underline">
            View executions
          </Link>
        </div>
        {experiments.data?.length ? (
          <ScrollRegion
            label="Recent benchmarks"
            axis="both"
            stickyHeader
            className="max-h-[30rem]"
          >
            <table className="w-full min-w-[760px] text-left">
              <caption className="sr-only">Recent benchmarks</caption>
              <thead className="border-b border-outline-variant bg-surface font-label text-label-sm uppercase text-on-surface-variant">
                <tr>
                  <th scope="col" className="px-gutter-lg py-gutter-sm">Name</th>
                  <th scope="col" className="px-gutter-lg py-gutter-sm">Status</th>
                  <th scope="col" className="px-gutter-lg py-gutter-sm">Outcome</th>
                  <th scope="col" className="px-gutter-lg py-gutter-sm">Quality</th>
                  <th scope="col" className="px-gutter-lg py-gutter-sm">Created</th>
                </tr>
              </thead>
              <tbody>
                {experiments.data.slice(0, 10).map((experiment) => (
                  <tr
                    key={experiment.id}
                    className={`border-b border-outline-variant/60 font-body text-body-sm ${
                      runResult?.experimentId === experiment.id ? "bg-primary-soft" : ""
                    }`}
                  >
                    <td className="px-gutter-lg py-gutter-md">
                      <Link
                        href={`/executions?experiment_id=${encodeURIComponent(experiment.id)}`}
                        className="font-label text-label-md text-primary underline-offset-2 hover:underline"
                      >
                        {experiment.name}
                      </Link>
                      <span className="block font-mono text-mono-sm text-on-surface-variant">
                        {experiment.code}
                        {runResult?.experimentId === experiment.id
                          ? " · Just run"
                          : ""}
                      </span>
                    </td>
                    <td className="px-gutter-lg py-gutter-md">
                      <Badge
                        variant={
                          experiment.status === "completed"
                            ? "success"
                            : experiment.status === "failed"
                              ? "error"
                              : "warning"
                        }
                        dot
                      >
                        {titleCase(experiment.status)}
                      </Badge>
                    </td>
                    <td className="px-gutter-lg py-gutter-md">
                      {experiment.summary?.outcome ? (
                        <Badge
                          variant={
                            experiment.summary.outcome === "passed"
                              ? "success"
                              : experiment.summary.outcome === "failed"
                                ? "error"
                                : "warning"
                          }
                        >
                          {titleCase(String(experiment.summary.outcome))}
                        </Badge>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="px-gutter-lg py-gutter-md font-mono text-mono-sm">
                      {formatPct(
                        experiment.summary?.quality_score_pct ??
                          experiment.summary?.quality_score,
                      )}
                    </td>
                    <td className="px-gutter-lg py-gutter-md text-on-surface-variant">
                      {formatDate(experiment.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ScrollRegion>
        ) : (
          <div className="p-gutter-lg">
            <EmptyState
              title="No benchmarks yet"
              description="Configured benchmark runs appear here."
            />
          </div>
        )}
      </Card>
    </>
  );
}
