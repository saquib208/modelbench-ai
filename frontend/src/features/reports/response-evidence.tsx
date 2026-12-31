"use client";

import { useMemo, useState } from "react";
import type { ExecutionRecord } from "@/lib/types";
import { formatMs, formatScore, formatUsd, titleCase } from "@/lib/format";
import { Badge, Button, FormField, Input, Select } from "@/components/ui";

export interface ResponseFeedback {
  evaluator?: string | null;
  verdict?: string | null;
  passed?: boolean;
  score?: number | null;
  threshold?: number | null;
  rationale?: string | null;
}

export interface ResponseEvidenceEntry {
  execution_id?: string | null;
  case?: string | null;
  target?: string | null;
  status?: string | null;
  verdict?: string | null;
  prompt?: string | null;
  response?: string | null;
  expected?: string | null;
  evaluator_feedback?: ResponseFeedback[];
  latency_ms?: number | null;
  tokens?: number | null;
  cost_usd?: number | null;
  error?: string | null;
}

const PAGE_SIZE = 20;

function asText(value: unknown): string | null {
  if (value === null || value === undefined || value === "") return null;
  if (typeof value === "string") return value;
  if (typeof value === "object") {
    const record = value as Record<string, unknown>;
    for (const key of ["content", "output", "text", "message", "prompt"]) {
      if (typeof record[key] === "string") return record[key] as string;
    }
    return JSON.stringify(record, null, 2);
  }
  return String(value);
}

function feedbackRank(verdict?: string | null) {
  if (verdict === "fail") return 0;
  if (verdict === "error") return 1;
  if (verdict === "pass") return 2;
  return 3;
}

export function executionToEvidence(row: ExecutionRecord): ResponseEvidenceEntry {
  const testCase = row.test_case;
  const evaluations = row.evaluations ?? [];
  const failed = evaluations.some((item) => item.verdict !== "error" && !item.passed);
  const notApplicable = evaluations.some((item) => item.verdict === "error");
  const verdict = failed
    ? "fail"
    : evaluations.length > 0 && evaluations.every((item) => item.passed)
      ? "pass"
      : notApplicable
        ? "not applicable"
        : "no evaluations";
  const expected = [
    testCase?.expected_output ? `Expected: ${testCase.expected_output}` : null,
    testCase?.reference_answer ? `Reference: ${testCase.reference_answer}` : null,
    testCase?.expected_behavior ? `Behavior: ${testCase.expected_behavior}` : null,
  ]
    .filter(Boolean)
    .join("\n");
  const requestMessages = (row.request?.messages ?? []) as Array<{ content?: unknown }>;
  const prompt =
    asText(testCase?.prompt) ??
    (testCase?.input ? asText(testCase.input) : null) ??
    (requestMessages.length
      ? requestMessages.map((message) => asText(message.content) ?? "").join("\n")
      : null);

  return {
    execution_id: row.id,
    case: testCase?.test_id ?? row.test_case_id.slice(0, 8),
    target: row.target?.label ?? row.target_id.slice(0, 8),
    status: row.status,
    verdict,
    prompt,
    response: asText(row.response),
    expected: expected || null,
    evaluator_feedback: evaluations
      .map((item) => ({
        evaluator: item.evaluator_name || item.evaluator_key,
        verdict: item.verdict,
        passed: item.passed,
        score: item.score,
        threshold: item.threshold,
        rationale: item.rationale,
      }))
      .sort((left, right) => feedbackRank(left.verdict) - feedbackRank(right.verdict)),
    latency_ms: row.duration_ms,
    tokens: (row.response?.usage as Record<string, unknown> | undefined)?.total_tokens as
      | number
      | undefined,
    cost_usd: row.response?.cost_estimate_usd as number | undefined,
    error: asText(row.error),
  };
}

function verdictVariant(verdict?: string | null) {
  if (verdict === "fail") return "error" as const;
  if (verdict === "pass") return "success" as const;
  if (verdict === "error" || verdict === "not applicable") return "neutral" as const;
  return "warning" as const;
}

function verdictLabel(verdict?: string | null) {
  if (verdict === "error" || verdict === "not applicable") return "Not applicable";
  if (verdict === "no evaluations") return "No evaluations";
  return verdict ? titleCase(verdict) : "No verdict";
}

function useEvidenceFilters(entries: ResponseEvidenceEntry[]) {
  const [search, setSearch] = useState("");
  const [verdictFilter, setVerdictFilter] = useState("all");
  const [targetFilter, setTargetFilter] = useState("all");

  const targets = useMemo(
    () => Array.from(new Set(entries.map((entry) => entry.target).filter(Boolean))).sort(),
    [entries],
  );

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return entries.filter((entry) => {
      if (verdictFilter !== "all" && entry.verdict !== verdictFilter) return false;
      if (targetFilter !== "all" && entry.target !== targetFilter) return false;
      if (!query) return true;
      return [
        entry.case,
        entry.target,
        entry.prompt,
        entry.response,
        entry.expected,
        ...(entry.evaluator_feedback ?? []).flatMap((feedback) => [
          feedback.evaluator,
          feedback.rationale,
        ]),
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase()
        .includes(query);
    });
  }, [entries, search, verdictFilter, targetFilter]);

  return {
    search,
    setSearch,
    verdictFilter,
    setVerdictFilter,
    targetFilter,
    setTargetFilter,
    targets,
    filtered,
  };
}

function EvidenceFilters({
  filters,
  idPrefix,
  onChange,
}: {
  filters: ReturnType<typeof useEvidenceFilters>;
  idPrefix: string;
  onChange?: () => void;
}) {
  return (
    <div className="grid gap-gutter-sm md:grid-cols-3">
      <FormField id={`${idPrefix}-search`} label="Search responses">
        <Input
          id={`${idPrefix}-search`}
          type="search"
          value={filters.search}
          onChange={(event) => {
            filters.setSearch(event.target.value);
            onChange?.();
          }}
          placeholder="Case, prompt, output, rationale"
        />
      </FormField>
      <FormField id={`${idPrefix}-verdict`} label="Verdict">
        <Select
          id={`${idPrefix}-verdict`}
          value={filters.verdictFilter}
          onChange={(event) => {
            filters.setVerdictFilter(event.target.value);
            onChange?.();
          }}
        >
          <option value="all">All verdicts</option>
          <option value="fail">Failures only</option>
          <option value="pass">Passes only</option>
          <option value="not applicable">Not applicable only</option>
          <option value="no evaluations">No evaluations</option>
        </Select>
      </FormField>
      <FormField id={`${idPrefix}-target`} label="Target">
        <Select
          id={`${idPrefix}-target`}
          value={filters.targetFilter}
          onChange={(event) => {
            filters.setTargetFilter(event.target.value);
            onChange?.();
          }}
        >
          <option value="all">All targets</option>
          {filters.targets.map((target) => (
            <option key={target} value={target ?? ""}>
              {target}
            </option>
          ))}
        </Select>
      </FormField>
    </div>
  );
}

export function EvidenceCard({ entry }: { entry: ResponseEvidenceEntry }) {
  return (
    <article className="min-w-0">
      <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
        <div className="min-w-0">
          <p className="break-words font-label text-label-md text-on-surface">
            {entry.case || "Untitled case"}
          </p>
          <p className="font-body text-body-sm text-on-surface-variant">
            {entry.target || "Unknown target"}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-gutter-xs">
          <Badge variant={verdictVariant(entry.verdict)} dot>
            {verdictLabel(entry.verdict)}
          </Badge>
          {entry.status ? <Badge variant="outline">{titleCase(entry.status)}</Badge> : null}
        </div>
      </div>

      <div className="mt-gutter-sm flex flex-wrap gap-gutter-md font-mono text-mono-sm text-on-surface-variant">
        <span>Latency {formatMs(entry.latency_ms)}</span>
        <span>Tokens {entry.tokens ?? "—"}</span>
        <span>Cost {formatUsd(entry.cost_usd, 5)}</span>
      </div>

      <div className="mt-gutter-md grid gap-gutter-md lg:grid-cols-2">
        <div>
          <p className="font-label text-label-sm uppercase text-on-surface-variant">Prompt</p>
          <pre className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-words rounded border border-outline-variant bg-surface-container-low p-gutter-sm font-mono text-mono-sm text-on-surface">
            {entry.prompt || "No prompt recorded."}
          </pre>
        </div>
        <div>
          <p className="font-label text-label-sm uppercase text-on-surface-variant">
            Exact model response
          </p>
          <pre
            data-testid="exact-model-response"
            className="mt-1 max-h-64 overflow-auto whitespace-pre-wrap break-words rounded border border-primary-tint bg-primary-soft p-gutter-sm font-mono text-mono-sm text-on-surface"
          >
            {entry.response || "No model output recorded."}
          </pre>
        </div>
      </div>

      {entry.expected ? (
        <div className="mt-gutter-sm">
          <p className="font-label text-label-sm uppercase text-on-surface-variant">
            Expected answer / behavior
          </p>
          <pre className="mt-1 max-h-32 overflow-auto whitespace-pre-wrap break-words rounded border border-outline-variant bg-surface-container-low p-gutter-sm font-mono text-mono-sm text-on-surface-variant">
            {entry.expected}
          </pre>
        </div>
      ) : null}

      {entry.error ? (
        <p className="mt-gutter-sm rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-sm font-body text-body-sm text-on-error-container">
          {entry.error}
        </p>
      ) : null}

      {entry.evaluator_feedback && entry.evaluator_feedback.length > 0 ? (
        <div className="mt-gutter-md">
          <p className="font-label text-label-sm uppercase text-on-surface-variant">
            Evaluator feedback
          </p>
          <ul className="mt-gutter-xs flex flex-col">
            {entry.evaluator_feedback.map((feedback, index) => (
              <li
                key={`${feedback.evaluator ?? "evaluator"}-${index}`}
                className="border-b border-outline-variant/60 py-gutter-sm last:border-b-0 font-body text-body-sm"
              >
                <div className="flex flex-wrap items-center gap-gutter-sm">
                  <span className="font-label text-label-md text-on-surface">
                    {feedback.evaluator || "Evaluator"}
                  </span>
                  <Badge variant={verdictVariant(feedback.verdict)}>
                    {feedback.verdict ? verdictLabel(feedback.verdict) : "—"}
                  </Badge>
                  <span className="font-mono text-mono-sm text-on-surface-variant">
                    {feedback.verdict === "error"
                      ? "Not scored"
                      : `Score ${formatScore(feedback.score)} / Threshold ${formatScore(feedback.threshold)}`}
                  </span>
                </div>
                {feedback.rationale ? (
                  <p className="mt-gutter-xs break-words text-on-surface-variant">
                    {feedback.rationale}
                  </p>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </article>
  );
}

export function ResponseEvidence({
  entries,
  title = "Exact model responses",
  description = "Prompt, exact model output, expected answer, and evaluator feedback for every case.",
  showHeader = true,
}: {
  entries: ResponseEvidenceEntry[];
  title?: string;
  description?: string;
  showHeader?: boolean;
}) {
  const filters = useEvidenceFilters(entries);
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);
  const { filtered } = filters;
  const visible = filtered.slice(0, visibleCount);

  return (
    <div className="flex flex-col gap-gutter-md">
      {showHeader ? (
        <div>
          <h3 className="font-headline text-headline-sm">{title}</h3>
          <p className="font-body text-body-sm text-on-surface-variant">{description}</p>
        </div>
      ) : null}

      <EvidenceFilters
        filters={filters}
        idPrefix="response"
        onChange={() => setVisibleCount(PAGE_SIZE)}
      />

      <p className="font-body text-body-sm text-on-surface-variant">
        Showing {visible.length} of {filtered.length} responses
        {filtered.length !== entries.length ? ` (${entries.length} total)` : ""}
      </p>

      {visible.length === 0 ? (
        <p className="rounded border border-outline-variant bg-surface-container-low p-gutter-md font-body text-body-sm text-on-surface-variant">
          No model responses match these filters.
        </p>
      ) : (
        <div className="flex flex-col gap-gutter-md">
          {visible.map((entry, index) => (
            <div
              key={`${entry.case}-${entry.target}-${index}`}
              className="rounded border border-outline-variant p-gutter-md"
            >
              <EvidenceCard entry={entry} />
            </div>
          ))}
        </div>
      )}

      {visible.length < filtered.length ? (
        <Button
          variant="secondary"
          onClick={() => setVisibleCount((count) => count + PAGE_SIZE)}
        >
          Show {Math.min(PAGE_SIZE, filtered.length - visible.length)} more responses
        </Button>
      ) : null}
    </div>
  );
}

function DisclosureChevron({ open }: { open: boolean }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 16 16"
      fill="none"
      className={`h-4 w-4 shrink-0 text-on-surface-variant transition-transform motion-reduce:transition-none ${
        open ? "rotate-90" : ""
      }`}
    >
      <path
        d="m6 3.5 4.5 4.5L6 12.5"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function FoldedResponseEvidence({
  entries,
  idPrefix = "case-evidence",
}: {
  entries: ResponseEvidenceEntry[];
  idPrefix?: string;
}) {
  const filters = useEvidenceFilters(entries);
  const [openGroups, setOpenGroups] = useState<Set<string>>(() => new Set(["fail"]));
  const [openCases, setOpenCases] = useState<Set<string>>(() => new Set());

  const groups = useMemo(
    () => [
      {
        key: "fail",
        label: "Needs attention",
        hint: "Cases with one or more failed evaluators",
        items: filters.filtered.filter((entry) => entry.verdict === "fail"),
      },
      {
        key: "pass",
        label: "Passed",
        hint: "All evaluators passed",
        items: filters.filtered.filter((entry) => entry.verdict === "pass"),
      },
      {
        key: "not applicable",
        label: "Not applicable",
        hint: "Evaluators could not score without reference, context or schema",
        items: filters.filtered.filter((entry) => entry.verdict === "not applicable"),
      },
      {
        key: "no evaluations",
        label: "No evaluations",
        hint: "Executions without evaluator verdicts",
        items: filters.filtered.filter(
          (entry) => entry.verdict !== "fail" && entry.verdict !== "pass" && entry.verdict !== "not applicable",
        ),
      },
    ],
    [filters.filtered],
  );

  function toggleGroup(key: string) {
    setOpenGroups((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  function toggleCase(key: string) {
    setOpenCases((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  const allVisibleKeys = groups.flatMap((group) =>
    group.items.map((entry, index) => `${group.key}:${entry.execution_id ?? `${entry.case}-${index}`}`),
  );
  const allCasesOpen = allVisibleKeys.length > 0 && allVisibleKeys.every((key) => openCases.has(key));

  return (
    <div className="flex flex-col gap-gutter-md">
      <EvidenceFilters filters={filters} idPrefix={idPrefix} />

      <div className="flex flex-wrap items-center justify-between gap-gutter-sm border-b border-outline-variant pb-gutter-sm">
        <p className="font-body text-body-sm text-on-surface-variant">
          {filters.filtered.length} of {entries.length} cases · expand a case to read its exact response
        </p>
        <div className="flex flex-wrap items-center gap-gutter-sm font-label text-label-sm">
          <button
            type="button"
            onClick={() =>
              setOpenCases(
                allCasesOpen
                  ? new Set()
                  : new Set(
                      groups.flatMap((group) =>
                        group.items.map(
                          (entry, index) =>
                            `${group.key}:${entry.execution_id ?? `${entry.case}-${index}`}`,
                        ),
                      ),
                    ),
              )
            }
            className="rounded px-1 py-0.5 text-primary underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            {allCasesOpen ? "Collapse all cases" : "Expand all cases"}
          </button>
          <button
            type="button"
            onClick={() =>
              setOpenGroups(
                new Set(
                  openGroups.size === groups.filter((group) => group.items.length > 0).length
                    ? []
                    : groups.map((group) => group.key),
                ),
              )
            }
            className="rounded px-1 py-0.5 text-primary underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            {openGroups.size > 0 ? "Fold groups" : "Unfold groups"}
          </button>
        </div>
      </div>

      {filters.filtered.length === 0 ? (
        <p className="rounded border border-outline-variant bg-surface-container-low p-gutter-md font-body text-body-sm text-on-surface-variant">
          No model responses match these filters.
        </p>
      ) : (
        groups
          .filter((group) => group.items.length > 0)
          .map((group) => {
            const groupOpen = openGroups.has(group.key);
            return (
              <section
                key={group.key}
                className="border-t border-outline-variant first:border-t-0"
              >
                <button
                  type="button"
                  aria-expanded={groupOpen}
                  aria-controls={`${idPrefix}-group-${group.key}`}
                  onClick={() => toggleGroup(group.key)}
                  className="flex w-full items-center justify-between gap-gutter-sm px-gutter-md py-gutter-sm text-left hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                >
                  <span className="flex min-w-0 items-center gap-gutter-sm">
                    <DisclosureChevron open={groupOpen} />
                    <span className="font-label text-label-md text-on-surface">
                      {group.label}
                    </span>
                    <span className="font-body text-body-sm text-on-surface-variant">
                      {group.hint}
                    </span>
                  </span>
                  <Badge
                    variant={group.key === "fail" ? "error" : group.key === "pass" ? "success" : "neutral"}
                  >
                    {group.items.length}
                  </Badge>
                </button>
                <div id={`${idPrefix}-group-${group.key}`} hidden={!groupOpen}>
                  <div className="border-t border-outline-variant">
                    {group.items.map((entry, index) => {
                      const key = `${group.key}:${entry.execution_id ?? `${entry.case}-${index}`}`;
                      const caseOpen = openCases.has(key);
                      const failedEvaluators = (entry.evaluator_feedback ?? []).filter(
                        (feedback) =>
                          feedback.verdict !== "error" &&
                          (feedback.verdict === "fail" || feedback.passed === false),
                      ).length;
                      const notApplicableEvaluators = (entry.evaluator_feedback ?? []).filter(
                        (feedback) => feedback.verdict === "error",
                      ).length;
                      return (
                        <div
                          key={key}
                          className="border-b border-outline-variant/60 last:border-b-0"
                        >
                          <button
                            type="button"
                            aria-expanded={caseOpen}
                            aria-controls={`${idPrefix}-detail-${index}-${group.key}`}
                            onClick={() => toggleCase(key)}
                            className="flex w-full items-center gap-gutter-sm px-gutter-md py-gutter-sm text-left hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                          >
                            <DisclosureChevron open={caseOpen} />
                            <span className="min-w-0 flex-1">
                              <span className="flex flex-wrap items-center gap-gutter-sm">
                                <span className="break-words font-label text-label-md text-on-surface">
                                  {entry.case || "Untitled case"}
                                </span>
                                <span className="font-body text-body-sm text-on-surface-variant">
                                  {entry.target}
                                </span>
                                <Badge variant={verdictVariant(entry.verdict)} dot>
                                  {verdictLabel(entry.verdict)}
                                </Badge>
                                {failedEvaluators > 0 ? (
                                  <span className="font-body text-body-sm text-error">
                                    {failedEvaluators} failed evaluator
                                    {failedEvaluators === 1 ? "" : "s"}
                                  </span>
                                ) : null}
                                {notApplicableEvaluators > 0 ? (
                                  <span className="font-body text-body-sm text-on-surface-variant">
                                    {notApplicableEvaluators} not applicable
                                  </span>
                                ) : null}
                              </span>
                              <span className="mt-0.5 block truncate font-mono text-mono-sm text-on-surface-variant">
                                {entry.response || "No model output recorded."}
                              </span>
                            </span>
                            <span className="shrink-0 font-label text-label-sm text-primary underline underline-offset-2">
                              {caseOpen ? "Hide" : "Exact response"}
                            </span>
                          </button>
                          <div
                            id={`${idPrefix}-detail-${index}-${group.key}`}
                            hidden={!caseOpen}
                            className="border-t border-outline-variant/60 bg-surface-container-low/40 px-gutter-md py-gutter-md"
                          >
                            <EvidenceCard entry={entry} />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </section>
            );
          })
      )}
    </div>
  );
}
