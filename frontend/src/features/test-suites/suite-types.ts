export type SuiteRecord = Record<string, any>;

export type EvaluatorSpecForm = {
  key: string;
  weight: string;
  threshold: string;
};

export type SuiteForm = {
  name: string;
  description: string;
  category: string;
  version_label: string;
  status: string;
  pass_threshold: string;
  dataset_version_id: string;
  specs: EvaluatorSpecForm[];
  hard_gate_keys: string[];
};

export const EMPTY_FORM: SuiteForm = {
  name: "",
  description: "",
  category: "General",
  version_label: "v1.0",
  status: "ready",
  pass_threshold: "0.9",
  dataset_version_id: "",
  specs: [],
  hard_gate_keys: [],
};

export type DatasetVersionOption = {
  id: string;
  label: string;
  datasetName: string;
  caseCount: number;
};

export type Requirement = {
  key: string;
  label: string;
};

const REQUIREMENT_LABELS: Record<string, string> = {
  reference_answer: "Reference answer",
  expected_output: "Expected output",
  context: "RAG context",
  grounding: "Context or reference",
  expected_tool_calls: "Expected tool calls",
  expected_behavior: "Expected behavior",
  assertions: "Assertions / constraints",
  schema: "JSON schema",
};

const FALLBACK_REQUIREMENTS: Record<string, string[]> = {
  accuracy: ["reference_answer"],
  semantic_similarity: ["reference_answer"],
  exact_match: ["expected_output"],
  numeric_tolerance: ["expected_output"],
  context_recall: ["context", "reference_answer"],
  faithfulness: ["context"],
  hallucination: ["grounding"],
  citation_verification: ["context"],
  schema_validation: ["schema"],
  tool_call_match: ["expected_tool_calls"],
  rule_based: ["assertions"],
  refusal_evaluation: ["expected_behavior"],
};

export function requirementLabel(key: string): string {
  return REQUIREMENT_LABELS[key] ?? key;
}

export function evaluatorRequirements(
  key: string,
  evaluatorMap: Map<string, SuiteRecord>,
): Requirement[] {
  const evaluator = evaluatorMap.get(key);
  const keys = Array.isArray(evaluator?.requires_data)
    ? (evaluator.requires_data as string[])
    : (FALLBACK_REQUIREMENTS[key] ?? []);
  const labels = Array.isArray(evaluator?.data_needs) ? (evaluator.data_needs as string[]) : [];
  return keys.map((item, index) => ({
    key: item,
    label: labels[index] ?? requirementLabel(item),
  }));
}

export function requirementsForSpecs(
  specs: EvaluatorSpecForm[],
  evaluatorMap: Map<string, SuiteRecord>,
): Requirement[] {
  const result: Requirement[] = [];
  for (const spec of specs) {
    for (const requirement of evaluatorRequirements(spec.key, evaluatorMap)) {
      if (!result.some((item) => item.key === requirement.key)) result.push(requirement);
    }
  }
  return result;
}

export function runStatusPresentation(status: unknown): {
  label: string;
  variant: "neutral" | "primary" | "success" | "warning" | "error" | "outline";
} {
  switch (String(status ?? "not_run")) {
    case "passing":
      return { label: "Passing", variant: "success" };
    case "failing":
      return { label: "Failing", variant: "error" };
    case "needs_review":
      return { label: "Needs review", variant: "warning" };
    case "running":
      return { label: "Running", variant: "primary" };
    case "error":
      return { label: "Run error", variant: "error" };
    case "cancelled":
      return { label: "Cancelled", variant: "neutral" };
    default:
      return { label: "Not run", variant: "outline" };
  }
}

export function buildStudioHref(suiteId: string, datasetVersionId?: string): string {
  const params = new URLSearchParams();
  params.set("suite_id", suiteId);
  if (datasetVersionId) params.set("dataset_version_id", datasetVersionId);
  return `/benchmark-studio?${params.toString()}`;
}

export function evaluatorDisplayName(
  key: string,
  evaluatorMap: Map<string, SuiteRecord>,
): string {
  return String(evaluatorMap.get(key)?.name ?? key);
}

export function normalizedWeightPercent(
  specs: EvaluatorSpecForm[],
  key: string,
): number {
  const total = specs.reduce((sum, spec) => {
    const value = Number(spec.weight);
    return sum + (Number.isFinite(value) && value > 0 ? value : 0);
  }, 0);
  if (total <= 0) return 0;
  const spec = specs.find((item) => item.key === key);
  const value = Number(spec?.weight);
  return Math.round(((Number.isFinite(value) && value > 0 ? value : 0) / total) * 100);
}
