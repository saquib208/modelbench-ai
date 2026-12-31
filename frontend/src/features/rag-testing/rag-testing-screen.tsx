"use client";

import { useMemo, useState } from "react";
import { api } from "@/lib/api";
import { formatDate, formatNumber, formatPct, titleCase } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  FormField,
  Input,
  PageHeader,
  ScrollRegion,
  Select,
} from "@/components/ui";

export function RagTestingScreen() {
  const { data, error, loading, reload } = useApi(() => api.analytics.rag(), []);
  const [search, setSearch] = useState("");
  const [evaluatorFilter, setEvaluatorFilter] = useState("all");

  const failures = useMemo(
    () => (Array.isArray(data?.failures) ? data.failures : []) as any[],
    [data],
  );
  const evaluatorOptions = useMemo(
    () => Array.from(new Set(failures.map((item) => String(item.evaluator_key || "")))).filter(Boolean),
    [failures],
  );
  const filteredFailures = useMemo(() => {
    const query = search.trim().toLowerCase();
    return failures.filter((item) => {
      if (evaluatorFilter !== "all" && item.evaluator_key !== evaluatorFilter) return false;
      if (!query) return true;
      return `${item.case_label ?? ""} ${item.target_label ?? ""} ${item.experiment_name ?? ""} ${item.rationale ?? ""}`
        .toLowerCase()
        .includes(query);
    });
  }, [failures, search, evaluatorFilter]);

  if (loading) {
    return <div className="font-body text-body-md text-on-surface-variant">Loading RAG analytics…</div>;
  }
  if (error) {
    return <ErrorState title="Could not load RAG analytics" description={error} action={<Button onClick={() => void reload()}>Retry</Button>} />;
  }

  const s: any = data?.summary ?? {};
  const byEvaluator = (Array.isArray(data?.by_evaluator) ? data.by_evaluator : []) as any[];
  const byTarget = (Array.isArray(data?.by_target) ? data.by_target : []) as any[];
  const experiments = (Array.isArray(data?.experiments) ? data.experiments : []) as any[];
  const ragSuites = (Array.isArray(data?.rag_suites) ? data.rag_suites : []) as any[];
  const notes = (Array.isArray(s.notes) ? s.notes : []) as string[];
  const hasEvaluations = Number(s.evaluations_total ?? 0) > 0;

  const kpis: Array<{ label: string; value: unknown; note?: string }> = [
    { label: "Faithfulness", value: s.faithfulness_pass_rate ?? s.faithfulness, note: "Pass rate on grounded claims" },
    { label: "Answer relevance", value: s.answer_relevance, note: "Response relevance score" },
    { label: "Citation pass", value: s.citation_pass_rate ?? s.citation_verification, note: "Citation verification pass rate" },
    { label: "Context recall", value: s.context_recall_pass_rate ?? s.context_recall, note: "Retrieved context coverage" },
    { label: "Hallucination rate", value: s.hallucination_rate, note: "Lower is better" },
    { label: "RAG pass rate", value: s.pass_rate, note: `${formatNumber(s.evaluations_total ?? 0)} evaluations` },
  ];

  return (
    <>
      <PageHeader
        title="RAG Evaluation"
        description="Evaluate retrieval quality and grounded generation separately."
        actions={<Button variant="secondary" onClick={() => void reload()}>Refresh</Button>}
      />

      <div className="grid grid-cols-2 gap-gutter-sm sm:gap-gutter-md sm:grid-cols-2 xl:grid-cols-3">
        {kpis.map((kpi) => (
          <Card key={kpi.label} className="min-w-0">
            <p className="font-label text-label-sm uppercase text-on-surface-variant">{kpi.label}</p>
            <p className="mt-2 break-words font-headline text-headline-lg text-on-surface tabular-nums">
              {formatPct(kpi.value)}
            </p>
            <p className="mt-1 font-body text-body-sm text-on-surface-variant">{kpi.note}</p>
          </Card>
        ))}
      </div>

      {notes.length > 0 ? (
        <Card className="border-primary/20 bg-primary-soft">
          <h2 className="font-headline text-headline-sm">Method notes</h2>
          <ul className="mt-gutter-sm list-disc space-y-1 pl-5 font-body text-body-sm text-on-surface-variant">
            {notes.map((note) => <li key={note}>{note}</li>)}
          </ul>
        </Card>
      ) : null}

      <div className="grid grid-cols-1 gap-gutter-lg xl:grid-cols-[minmax(0,1fr)_360px]">
        <div className="flex min-w-0 flex-col gap-gutter-lg">
          <Card padding="none" className="overflow-hidden">
            <div className="flex flex-col gap-gutter-md border-b border-outline-variant p-gutter-md lg:flex-row lg:items-end lg:justify-between">
              <div>
                <h2 className="font-headline text-headline-sm">RAG case evidence</h2>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Lowest-scoring failing RAG evaluations with judge rationale.
                </p>
              </div>
              <div className="flex flex-wrap items-end gap-gutter-sm">
                <FormField id="rag-search" label="Search failures">
                  <Input
                    id="rag-search"
                    type="search"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Case, target, rationale"
                    className="min-w-52"
                  />
                </FormField>
                <FormField id="rag-evaluator" label="Evaluator">
                  <Select id="rag-evaluator" value={evaluatorFilter} onChange={(event) => setEvaluatorFilter(event.target.value)}>
                    <option value="all">All evaluators</option>
                    {evaluatorOptions.map((key) => <option key={key} value={key}>{titleCase(key)}</option>)}
                  </Select>
                </FormField>
              </div>
            </div>
            {failures.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  title={hasEvaluations ? "No failing RAG cases" : "No RAG cases yet"}
                  description={
                    hasEvaluations
                      ? "All recorded RAG evaluations passed their thresholds."
                      : "Run a RAG suite or experiment with retrieval context to populate this view."
                  }
                />
              </div>
            ) : filteredFailures.length === 0 ? (
              <div className="p-6">
                <EmptyState compact title="No matching failures" description="Adjust the search or evaluator filter." />
              </div>
            ) : (
              <ScrollRegion
                label="RAG case evidence"
                axis="both"
                stickyHeader
                className="max-h-[30rem]"
              >
                <table className="w-full min-w-[820px] text-left">
                  <caption className="sr-only">Failing RAG evaluations</caption>
                  <thead>
                    <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                      <th scope="col" className="px-gutter-md py-gutter-sm">Case</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Target</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Evaluator</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Score</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Threshold</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Rationale</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredFailures.map((item: any, index: number) => (
                      <tr key={item.evaluation_id ?? index} className="border-b border-outline-variant/60 align-top font-body text-body-sm">
                        <td className="px-gutter-md py-gutter-md">
                          <div className="font-mono text-mono-sm">{item.case_label ?? "—"}</div>
                          <div className="text-body-sm text-on-surface-variant">{item.experiment_name ?? "—"}</div>
                        </td>
                        <td className="px-gutter-md py-gutter-md">{item.target_label ?? "—"}</td>
                        <td className="px-gutter-md py-gutter-md">{item.evaluator_name ?? titleCase(String(item.evaluator_key ?? "rag"))}</td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm text-error">{formatPct(item.score)}</td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">{formatPct(item.threshold)}</td>
                        <td className="max-w-md px-gutter-md py-gutter-md text-on-surface-variant">
                          {item.rationale || "No rationale recorded."}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </ScrollRegion>
            )}
          </Card>

          <Card padding="none" className="overflow-hidden">
            <div className="border-b border-outline-variant px-gutter-md py-gutter-md">
              <h2 className="font-headline text-headline-sm">Metrics by evaluator</h2>
            </div>
            {byEvaluator.length === 0 ? (
              <div className="p-gutter-md">
                <EmptyState compact title="No RAG evaluator results" description="Faithfulness, relevance, citation and context-recall evaluators appear here once run." />
              </div>
            ) : (
              <ScrollRegion
                label="RAG metrics by evaluator"
                axis="both"
                stickyHeader
                className="max-h-[18rem]"
              >
                <table className="w-full min-w-[700px] text-left">
                  <caption className="sr-only">RAG metrics by evaluator</caption>
                  <thead>
                    <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                      <th scope="col" className="px-gutter-md py-gutter-sm">Evaluator</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Engine</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Avg score</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Pass / fail</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Total</th>
                    </tr>
                  </thead>
                  <tbody>
                    {byEvaluator.map((item: any) => (
                      <tr key={item.evaluator_key} className="border-b border-outline-variant/60 font-body text-body-sm">
                        <td className="px-gutter-md py-gutter-md font-label text-label-md">{item.evaluator_name}</td>
                        <td className="px-gutter-md py-gutter-md">{titleCase(item.engine_type ?? "deterministic")}</td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">{formatPct(item.avg_score)}</td>
                        <td className="px-gutter-md py-gutter-md">
                          <span className="text-success">{formatNumber(item.passed ?? 0)}</span>
                          {" / "}
                          <span className="text-error">{formatNumber(item.failed ?? 0)}</span>
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">{formatNumber(item.total ?? 0)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </ScrollRegion>
            )}
          </Card>
        </div>

        <aside className="flex flex-col gap-gutter-lg">
          <Card>
            <h2 className="mb-gutter-sm font-headline text-headline-sm">RAG targets</h2>
            {byTarget.length === 0 ? (
              <p className="font-body text-body-sm text-on-surface-variant">No RAG target results yet.</p>
            ) : (
              <ScrollRegion label="RAG targets" className="max-h-[16rem] pr-1">
              <div className="flex flex-col gap-gutter-sm">
                {byTarget.map((target: any) => (
                  <div key={target.target_label} className="rounded border border-outline-variant p-gutter-sm">
                    <div className="flex items-center justify-between gap-gutter-sm">
                      <p className="font-label text-label-md">{target.target_label}</p>
                      <Badge variant={target.has_rag_evaluators ? "success" : "neutral"}>
                        {formatPct(target.pass_rate)}
                      </Badge>
                    </div>
                    <p className="mt-1 font-body text-body-sm text-on-surface-variant">
                      {formatNumber(target.evaluations)} evaluations
                    </p>
                  </div>
                ))}
              </div>
              </ScrollRegion>
            )}
          </Card>

          <Card>
            <h2 className="mb-gutter-sm font-headline text-headline-sm">RAG experiments</h2>
            {experiments.length === 0 ? (
              <p className="font-body text-body-sm text-on-surface-variant">No RAG experiments recorded yet.</p>
            ) : (
              <ScrollRegion label="RAG experiments" className="max-h-[16rem] pr-1">
              <div className="flex flex-col gap-gutter-sm">
                {experiments.map((experiment: any) => (
                  <div key={experiment.id} className="rounded border border-outline-variant p-gutter-sm">
                    <p className="font-label text-label-md">{experiment.name}</p>
                    <p className="font-body text-body-sm text-on-surface-variant">
                      {titleCase(experiment.status ?? "unknown")} · Quality {formatPct(experiment.quality_score)}
                    </p>
                    <p className="font-body text-body-sm text-on-surface-variant">
                      {formatDate(experiment.created_at)}
                    </p>
                  </div>
                ))}
              </div>
              </ScrollRegion>
            )}
          </Card>

          <Card>
            <h2 className="mb-gutter-sm font-headline text-headline-sm">RAG suite templates</h2>
            {ragSuites.length === 0 ? (
              <p className="font-body text-body-sm text-on-surface-variant">No RAG suite templates available.</p>
            ) : (
              <ScrollRegion label="RAG suite templates" className="max-h-[18rem] pr-1">
              <div className="flex flex-col gap-gutter-sm">
                {ragSuites.map((suite: any) => (
                  <div key={suite.id} className="rounded border border-outline-variant p-gutter-sm">
                    <p className="font-label text-label-md">{suite.name}</p>
                    <p className="mt-1 font-body text-body-sm text-on-surface-variant">{suite.description}</p>
                    <p className="mt-1 font-mono text-mono-sm text-on-surface-variant">
                      {suite.version_label} · {suite.evaluators.map((e: any) => e.key).join(", ")}
                    </p>
                  </div>
                ))}
              </div>
              </ScrollRegion>
            )}
          </Card>
        </aside>
      </div>
    </>
  );
}
