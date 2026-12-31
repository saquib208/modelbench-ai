"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import {
  formatMs,
  formatNumber,
  formatPct,
  formatUsd,
  titleCase,
} from "@/lib/format";
import { useApi } from "@/lib/use-api";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  FormField,
  PageHeader,
  ScrollRegion,
} from "@/components/ui";

const LEADER_METRICS: Array<{
  key: string;
  label: string;
  format: (value: any) => string;
}> = [
  { key: "quality_score", label: "Best quality", format: (value) => formatPct(value) },
  { key: "pass_rate", label: "Best pass rate", format: (value) => formatPct(value) },
  {
    key: "avg_latency_ms",
    label: "Lowest avg latency",
    format: (value) => formatMs(value),
  },
  {
    key: "p95_latency_ms",
    label: "Lowest P95 latency",
    format: (value) => formatMs(value),
  },
  {
    key: "estimated_cost_usd",
    label: "Lowest cost",
    format: (value) => formatUsd(value, 5),
  },
  {
    key: "total_tokens",
    label: "Fewest tokens",
    format: (value) => formatNumber(value),
  },
];

function scoreValue(value: any): string {
  if (value == null || Number.isNaN(Number(value))) return "—";
  return formatPct(Number(value));
}

export function ComparisonsScreen() {
  const experiments = useApi(() => api.experiments.list({ limit: 100 }), []);
  const experimentItems = useMemo(
    () => experiments.data ?? [],
    [experiments.data],
  );

  const [draftIds, setDraftIds] = useState<string[]>([]);
  const [committedIds, setCommittedIds] = useState<string[]>([]);
  const [comparison, setComparison] = useState<Record<string, any> | null>(null);
  const [compareError, setCompareError] = useState<string | null>(null);
  const [comparing, setComparing] = useState(false);

  useEffect(() => {
    if (draftIds.length > 0 || experimentItems.length === 0) return;
    const firstId = experimentItems[0].id;
    setDraftIds([firstId]);
    setCommittedIds([firstId]);
  }, [experimentItems, draftIds.length]);

  useEffect(() => {
    if (committedIds.length === 0) {
      setComparison(null);
      return;
    }
    let cancelled = false;
    (async () => {
      setComparing(true);
      setCompareError(null);
      try {
        const result =
          committedIds.length === 1
            ? await api.experiments.comparison(committedIds[0])
            : await api.comparisons.compare(committedIds);
        if (!cancelled) setComparison(result);
      } catch (err) {
        if (!cancelled) {
          setComparison(null);
          setCompareError(
            err instanceof Error ? err.message : "Failed to load comparison",
          );
        }
      } finally {
        if (!cancelled) setComparing(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [committedIds]);

  function toggleExperiment(id: string) {
    setDraftIds((current) =>
      current.includes(id)
        ? current.filter((item) => item !== id)
        : [...current, id],
    );
  }

  function runComparison() {
    if (draftIds.length === 0) {
      setCompareError("Select at least one experiment to compare.");
      return;
    }
    setCommittedIds([...draftIds]);
  }

  if (experiments.loading && !experiments.data) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">
        Loading experiments…
      </div>
    );
  }
  if (experiments.error && !experiments.data) {
    return (
      <ErrorState
        title="Could not load experiments"
        description={experiments.error}
        action={<Button onClick={() => void experiments.reload()}>Retry</Button>}
      />
    );
  }

  const columns: Record<string, any>[] = Array.isArray(comparison?.columns)
    ? comparison!.columns
    : [];
  const leaders: Record<string, any> = comparison?.leaders ?? {};
  const warnings: Record<string, any>[] = Array.isArray(comparison?.warnings)
    ? comparison!.warnings
    : [];
  const matrix: Record<string, any>[] = Array.isArray(comparison?.matrix)
    ? comparison!.matrix
    : [];
  const deltas: Record<string, any>[] = Array.isArray(comparison?.baseline_deltas)
    ? comparison!.baseline_deltas
    : [];
  const isSingle = Boolean(comparison?.single_experiment) || committedIds.length === 1;

  function leaderFor(metric: string, column: Record<string, any>): boolean {
    const leader = leaders[metric];
    if (!leader) return isSingle && columns.length > 1;
    return leader.target_key === column.target_key;
  }

  return (
    <>
      <PageHeader
        title="Model & App Comparisons"
        description="Side-by-side quality, latency, and cost evaluation under controlled benchmark conditions."
        actions={
          <Button
            variant="secondary"
            disabled={comparing}
            onClick={() => {
              if (committedIds.length > 0) setCommittedIds([...committedIds]);
            }}
          >
            {comparing ? "Comparing…" : "Refresh"}
          </Button>
        }
      />

      <Card>
        <div className="flex flex-wrap items-start justify-between gap-gutter-md">
          <div className="min-w-0">
            <h2 className="font-headline text-headline-sm">Experiments to compare</h2>
            <p className="mt-1 font-body text-body-sm text-on-surface-variant">
              Select one experiment to compare targets side by side, or select multiple
              experiments for controlled cross-experiment comparison.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-gutter-sm">
            {comparison ? (
              comparison.controlled === false ? (
                <Badge variant="warning">Uncontrolled differences</Badge>
              ) : (
                <Badge variant="success">
                  {isSingle ? "Single experiment" : "Controlled"}
                </Badge>
              )
            ) : null}
            <Button onClick={runComparison} disabled={comparing}>
              {comparing ? "Comparing…" : "Run comparison"}
            </Button>
          </div>
        </div>

        {experimentItems.length === 0 ? (
          <div className="mt-gutter-md">
            <EmptyState
              compact
              title="No experiments yet"
              description="Run a benchmark to create experiments that can be compared."
            />
          </div>
        ) : (
          <fieldset className="mt-gutter-md">
            <legend className="sr-only">Select experiments</legend>
            <div className="scrollbar-subtle grid max-h-64 grid-cols-1 gap-gutter-sm overflow-y-auto pr-1 md:grid-cols-2">
              {experimentItems.map((experiment) => {
                const checked = draftIds.includes(experiment.id);
                return (
                  <label
                    key={experiment.id}
                    className={`flex cursor-pointer items-start gap-gutter-sm rounded border p-gutter-sm ${
                      checked
                        ? "border-primary bg-primary-soft"
                        : "border-outline-variant"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleExperiment(experiment.id)}
                      className="mt-1 accent-primary"
                    />
                    <span className="min-w-0">
                      <span className="block font-label text-label-md text-on-surface">
                        {experiment.name}
                      </span>
                      <span className="block font-mono text-mono-sm text-on-surface-variant">
                        {experiment.code} · {titleCase(experiment.status)} ·{" "}
                        {experiment.dataset_name || "No dataset"}
                        {experiment.dataset_version_label
                          ? ` (${experiment.dataset_version_label})`
                          : ""}
                      </span>
                    </span>
                  </label>
                );
              })}
            </div>
          </fieldset>
        )}
        <p className="mt-gutter-md border-t border-outline-variant pt-gutter-sm font-body text-body-sm text-on-surface-variant">
          {draftIds.length} selected
        </p>
      </Card>

      {compareError ? (
        <p
          role="alert"
          className="rounded border border-error/30 bg-error-container px-gutter-md py-gutter-sm font-body text-body-sm text-on-error-container"
        >
          {compareError}
        </p>
      ) : null}

      {warnings.length > 0 ? (
        <Card>
          <h2 className="font-headline text-headline-sm">Uncontrolled differences</h2>
          <p className="mt-1 font-body text-body-sm text-on-surface-variant">
            These differences weaken the validity of the comparison:
          </p>
          <ul className="mt-gutter-sm flex flex-col gap-gutter-sm">
            {warnings.map((warning, index) => (
              <li
                key={`${warning.code ?? "warning"}-${index}`}
                className="rounded border border-warning/30 bg-warning-container px-gutter-md py-gutter-sm font-body text-body-sm text-on-warning-container"
              >
                <span className="font-label text-label-sm uppercase">
                  {titleCase(String(warning.severity ?? "warning"))}
                </span>
                <div>{warning.message || JSON.stringify(warning)}</div>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}

      {Object.keys(leaders).length > 0 ? (
        <div className="grid grid-cols-2 gap-gutter-sm sm:gap-gutter-md sm:grid-cols-2 xl:grid-cols-3">
          {LEADER_METRICS.filter((metric) => leaders[metric.key]).map((metric) => {
            const leader = leaders[metric.key];
            return (
              <Card key={metric.key} className="flex flex-col gap-gutter-sm">
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  {metric.label}
                </p>
                <p className="font-headline text-headline-md tabular-nums text-on-surface">
                  {metric.format(leader.value)}
                </p>
                <p className="font-body text-body-sm text-on-surface-variant">
                  {leader.target_label || leader.target_key}
                </p>
              </Card>
            );
          })}
        </div>
      ) : null}

      <Card padding="none" className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm border-b border-outline-variant px-gutter-md py-gutter-md">
          <div>
            <h2 className="font-headline text-headline-sm">Comparison matrix</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              {columns.length} target result{columns.length === 1 ? "" : "s"} across{" "}
              {committedIds.length} experiment{committedIds.length === 1 ? "" : "s"}.
            </p>
          </div>
        </div>

        {comparing && !comparison ? (
          <div className="p-6 font-body text-body-sm text-on-surface-variant">
            Loading comparison…
          </div>
        ) : columns.length === 0 ? (
          <div className="p-6">
            <EmptyState
              title="No comparison data"
              description="Select an experiment with completed target results, or finish a benchmark run first."
            />
          </div>
        ) : (
          <ScrollRegion
            label="Comparison matrix by target"
            axis="both"
            stickyHeader
            className="max-h-[28rem]"
          >
            <table className="w-full min-w-[1080px] text-left">
              <caption className="sr-only">Comparison matrix by target</caption>
              <thead>
                <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                  <th scope="col" className="px-gutter-md py-gutter-sm">Target</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Executions</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Quality</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Pass rate</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Avg latency</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">P95 latency</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Tokens</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Est. cost</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Gate</th>
                </tr>
              </thead>
              <tbody>
                {columns.map((column) => {
                  const failedHard = Number(column.hard_gate_failures ?? 0);
                  return (
                    <tr
                      key={column.target_key ?? `${column.experiment_id}:${column.target_id}`}
                      className="border-b border-outline-variant/60 align-top font-body text-body-sm"
                    >
                      <td className="px-gutter-md py-gutter-md">
                        <div className="font-label text-label-md text-on-surface">
                          {column.target_label || column.target_id || "—"}
                        </div>
                        <div className="text-on-surface-variant">
                          {column.experiment_name || column.experiment_id}
                        </div>
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {Number(column.executions_completed ?? 0)} completed
                        {Number(column.executions_failed ?? 0) > 0
                          ? ` · ${Number(column.executions_failed)} failed`
                          : ""}
                      </td>
                      <td
                        className={`px-gutter-md py-gutter-md font-mono text-mono-sm ${
                          leaderFor("quality_score", column) && !isSingle
                            ? "bg-primary-soft font-semibold"
                            : ""
                        }`}
                      >
                        {scoreValue(column.quality_score)}
                        {leaderFor("quality_score", column) && !isSingle ? (
                          <Badge variant="primary" className="ml-gutter-xs">
                            Leader
                          </Badge>
                        ) : null}
                      </td>
                      <td
                        className={`px-gutter-md py-gutter-md font-mono text-mono-sm ${
                          leaderFor("pass_rate", column) && !isSingle
                            ? "bg-primary-soft font-semibold"
                            : ""
                        }`}
                      >
                        {scoreValue(column.pass_rate)}
                      </td>
                      <td
                        className={`px-gutter-md py-gutter-md font-mono text-mono-sm ${
                          leaderFor("avg_latency_ms", column) && !isSingle
                            ? "bg-primary-soft font-semibold"
                            : ""
                        }`}
                      >
                        {formatMs(column.avg_latency_ms)}
                      </td>
                      <td
                        className={`px-gutter-md py-gutter-md font-mono text-mono-sm ${
                          leaderFor("p95_latency_ms", column) && !isSingle
                            ? "bg-primary-soft font-semibold"
                            : ""
                        }`}
                      >
                        {formatMs(column.p95_latency_ms)}
                      </td>
                      <td
                        className={`px-gutter-md py-gutter-md font-mono text-mono-sm ${
                          leaderFor("total_tokens", column) && !isSingle
                            ? "bg-primary-soft font-semibold"
                            : ""
                        }`}
                      >
                        {formatNumber(column.total_tokens)}
                      </td>
                      <td
                        className={`px-gutter-md py-gutter-md font-mono text-mono-sm ${
                          leaderFor("estimated_cost_usd", column) && !isSingle
                            ? "bg-primary-soft font-semibold"
                            : ""
                        }`}
                      >
                        {column.estimated_cost_usd == null
                          ? "—"
                          : formatUsd(column.estimated_cost_usd, 5)}
                      </td>
                      <td className="px-gutter-md py-gutter-md">
                        <div className="flex flex-wrap items-center gap-gutter-xs">
                          <Badge
                            variant={
                              column.outcome === "passed"
                                ? "success"
                                : column.outcome === "failed"
                                  ? "error"
                                  : "warning"
                            }
                          >
                            {titleCase(String(column.outcome || (column.gate_passed ? "passed" : "unknown")))}
                          </Badge>
                          {failedHard > 0 ? (
                            <Badge variant="error">{failedHard} hard gate failure(s)</Badge>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </ScrollRegion>
        )}
      </Card>

      {columns.some((column) => Array.isArray(column.by_evaluator) && column.by_evaluator.length > 0) ? (
        <Card padding="none" className="overflow-hidden">
          <div className="border-b border-outline-variant px-gutter-md py-gutter-md">
            <h2 className="font-headline text-headline-sm">Per-evaluator breakdown</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Average score, pass rate, and errors for each evaluator by target.
            </p>
          </div>
          <div className="grid gap-gutter-md p-gutter-md lg:grid-cols-2">
            {columns.map((column) => {
              const rows = Array.isArray(column.by_evaluator) ? column.by_evaluator : [];
              if (rows.length === 0) return null;
              return (
                <div
                  key={`evals-${column.target_key ?? column.target_id}`}
                  className="min-w-0 rounded border border-outline-variant"
                >
                  <div className="border-b border-outline-variant bg-surface px-gutter-sm py-gutter-xs">
                    <p className="font-label text-label-md text-on-surface">
                      {column.target_label || column.target_id}
                    </p>
                    <p className="font-body text-body-sm text-on-surface-variant">
                      {column.experiment_name || column.experiment_id}
                    </p>
                  </div>
                  <ScrollRegion
                    label={`Evaluator breakdown for ${column.target_label || column.target_id}`}
                    axis="x"
                    className="rounded-b"
                  >
                    <table className="w-full min-w-[420px] text-left">
                      <caption className="sr-only">
                        Evaluator breakdown for {column.target_label || column.target_id}
                      </caption>
                      <thead>
                        <tr className="border-b border-outline-variant bg-surface-container-low font-label text-label-sm uppercase text-on-surface-variant">
                          <th scope="col" className="whitespace-nowrap px-gutter-sm py-gutter-sm">Evaluator</th>
                          <th scope="col" className="whitespace-nowrap px-gutter-sm py-gutter-sm">Avg score</th>
                          <th scope="col" className="whitespace-nowrap px-gutter-sm py-gutter-sm">Pass rate</th>
                          <th scope="col" className="whitespace-nowrap px-gutter-sm py-gutter-sm">Failed / errors</th>
                        </tr>
                      </thead>
                      <tbody>
                        {rows.map((row: any) => (
                          <tr
                            key={String(row.evaluator_key)}
                            className="border-b border-outline-variant/50 font-body text-body-sm last:border-b-0 hover:bg-surface-container-low"
                          >
                            <td className="px-gutter-sm py-gutter-sm">
                              {row.evaluator_name || row.evaluator_key}
                            </td>
                            <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm tabular-nums">
                              {scoreValue(row.avg_score)}
                            </td>
                            <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm tabular-nums">
                              {scoreValue(row.pass_rate)}
                            </td>
                            <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm tabular-nums">
                              {Number(row.failed ?? 0)} failed
                              {Number(row.errors ?? 0) > 0
                                ? ` · ${Number(row.errors)} errors`
                                : ""}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </ScrollRegion>
                </div>
              );
            })}
          </div>
        </Card>
      ) : null}

      {deltas.length > 0 ? (
        <Card padding="none" className="overflow-hidden">
          <div className="border-b border-outline-variant px-gutter-md py-gutter-md">
            <h2 className="font-headline text-headline-sm">Baseline deltas</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Candidate metrics relative to the first selected experiment.
            </p>
          </div>
          <ScrollRegion
            label="Baseline deltas"
            axis="both"
            stickyHeader
            className="max-h-[24rem]"
          >
            <table className="w-full min-w-[640px] text-left">
              <caption className="sr-only">Baseline deltas</caption>
              <thead>
                <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                  <th scope="col" className="px-gutter-md py-gutter-sm">Experiment</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Metric</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Baseline</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Candidate</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Delta</th>
                </tr>
              </thead>
              <tbody>
                {deltas.map((delta, index) => (
                  <tr
                    key={`${delta.experiment_id}-${delta.metric}-${index}`}
                    className="border-b border-outline-variant/60 font-body text-body-sm"
                  >
                    <td className="px-gutter-md py-gutter-sm">{delta.experiment_name}</td>
                    <td className="px-gutter-md py-gutter-sm">
                      {titleCase(String(delta.metric).replace(/_/g, " "))}
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-sm">
                      {String(delta.baseline)}
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-sm">
                      {String(delta.candidate)}
                    </td>
                    <td
                      className={`px-gutter-md py-gutter-sm font-mono text-mono-sm ${
                        Number(delta.delta) < 0 ? "text-error" : "text-success"
                      }`}
                    >
                      {Number(delta.delta) > 0 ? "+" : ""}
                      {String(delta.delta)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ScrollRegion>
        </Card>
      ) : null}

      {matrix.length > 0 ? (
        <Card padding="none" className="overflow-hidden">
          <details>
            <summary className="cursor-pointer list-none border-b border-outline-variant px-gutter-md py-gutter-md font-headline text-headline-sm text-on-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary">
              Per-case results matrix ({matrix.length} case{matrix.length === 1 ? "" : "s"})
              <span className="mt-1 block font-body text-body-sm font-normal text-on-surface-variant">
                Expand to inspect pass/fail and score per test case for each target.
              </span>
            </summary>
            <ScrollRegion
              label="Per-case comparison matrix"
              axis="both"
              stickyHeader
              className="max-h-[32rem]"
            >
              <table className="w-full min-w-[720px] text-left">
                <caption className="sr-only">Per-case comparison matrix</caption>
                <thead>
                  <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                    <th scope="col" className="px-gutter-md py-gutter-sm">Case</th>
                    {columns.map((column) => (
                      <th
                        key={`head-${column.target_key}`}
                        scope="col"
                        className="px-gutter-md py-gutter-sm"
                      >
                        {column.target_label || column.target_id}
                        {!isSingle ? (
                          <span className="block font-body text-body-sm normal-case text-on-surface-variant">
                            {column.experiment_name || column.experiment_id}
                          </span>
                        ) : null}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {matrix.map((row) => (
                    <tr
                      key={row.case_key}
                      className="border-b border-outline-variant/60 align-top font-body text-body-sm"
                    >
                      <td className="px-gutter-md py-gutter-sm">
                        <div className="font-mono text-mono-sm">{row.test_id || row.case_key}</div>
                        <div className="max-w-48 truncate text-on-surface-variant">
                          {typeof row.prompt === "string"
                            ? row.prompt
                            : JSON.stringify(row.prompt ?? "")}
                        </div>
                      </td>
                      {columns.map((column) => {
                        const cell = row.cells?.[column.target_key];
                        return (
                          <td
                            key={`${row.case_key}-${column.target_key}`}
                            className="px-gutter-md py-gutter-sm"
                          >
                            {!cell ? (
                              <span className="text-on-surface-variant">—</span>
                            ) : (
                              <div className="flex flex-col gap-1">
                                <div className="flex flex-wrap items-center gap-gutter-xs">
                                  <Badge
                                    variant={
                                      cell.status !== "completed"
                                        ? "warning"
                                        : cell.passed
                                          ? "success"
                                          : "error"
                                    }
                                  >
                                    {cell.status !== "completed"
                                      ? titleCase(String(cell.status))
                                      : cell.passed
                                        ? "Passed"
                                        : "Failed"}
                                  </Badge>
                                  <span className="font-mono text-mono-sm">
                                    {scoreValue(cell.score)}
                                  </span>
                                </div>
                                <span className="text-on-surface-variant">
                                  {formatMs(cell.latency_ms)}
                                </span>
                              </div>
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </ScrollRegion>
          </details>
        </Card>
      ) : null}
    </>
  );
}
