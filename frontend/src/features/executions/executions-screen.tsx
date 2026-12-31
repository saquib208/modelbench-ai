"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import type { ExecutionRecord } from "@/lib/types";
import {
  formatDate,
  formatMs,
  formatNumber,
  formatPct,
  formatUsd,
  titleCase,
} from "@/lib/format";
import { useApi } from "@/lib/use-api";
import { useDetailPanel } from "@/lib/use-detail-panel";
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

function statusVariant(status: string) {
  if (status === "completed") return "success" as const;
  if (status === "error" || status === "failed") return "error" as const;
  if (status === "cancelled") return "neutral" as const;
  return "warning" as const;
}

export function ExecutionsScreen() {
  const experiments = useApi(() => api.experiments.list(), []);
  const [experimentId, setExperimentId] = useState("");
  const [rows, setRows] = useState<ExecutionRecord[]>([]);
  const [listLoading, setListLoading] = useState(false);
  const [listError, setListError] = useState<string | null>(null);
  const [selected, setSelected] = useState<ExecutionRecord | null>(null);
  const detail = useDetailPanel<HTMLDivElement>();
  const [detailError, setDetailError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [targetFilter, setTargetFilter] = useState("");

  useEffect(() => {
    if (experimentId) return;
    const requested = new URLSearchParams(window.location.search).get("experiment_id");
    if (requested && experiments.data?.some((item) => item.id === requested)) {
      setExperimentId(requested);
      return;
    }
    if (experiments.data?.[0]?.id) {
      setExperimentId(experiments.data[0].id);
    }
  }, [experiments.data, experimentId]);

  useEffect(() => {
    if (!experimentId) return;
    let cancelled = false;
    (async () => {
      setListLoading(true);
      setListError(null);
      setSelected(null);
      setTargetFilter("");
      try {
        const data = await api.experiments.executions(experimentId);
        if (!cancelled) setRows(Array.isArray(data) ? data : []);
      } catch (error) {
        if (!cancelled) {
          setRows([]);
          setListError(
            error instanceof Error ? error.message : "Failed to load executions",
          );
        }
      } finally {
        if (!cancelled) setListLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [experimentId]);

  const targets = useMemo(
    () =>
      Array.from(
        new Set(
          rows
            .map((row) => row.target?.label)
            .filter((label): label is string => Boolean(label)),
        ),
      ).sort(),
    [rows],
  );

  const filteredRows = useMemo(() => {
    const query = search.trim().toLowerCase();
    return rows.filter((row) => {
      if (statusFilter && row.status !== statusFilter) return false;
      if (targetFilter && row.target?.label !== targetFilter) return false;
      if (!query) return true;
      const haystack = `${row.test_case?.test_id ?? ""} ${row.test_case?.prompt ?? ""} ${
        row.target?.label ?? ""
      } ${row.response?.content ?? ""}`.toLowerCase();
      return haystack.includes(query);
    });
  }, [rows, statusFilter, targetFilter, search]);

  async function openExecution(row: ExecutionRecord) {
    setSelected(row);
    detail.reveal();
    setDetailError(null);
    try {
      const detail = await api.executions.get(row.id);
      setSelected(detail);
    } catch (error) {
      setDetailError(
        error instanceof Error ? error.message : "Could not load execution detail",
      );
    }
  }

  if (experiments.loading && !experiments.data) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">
        Loading executions…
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

  const experimentList = experiments.data ?? [];

  return (
    <>
      <PageHeader
        title="Execution Details"
        description="Inspect benchmark execution results, test-case verdicts, and evaluator evidence."
        actions={
          <Button
            variant="secondary"
            disabled={listLoading || !experimentId}
            onClick={() => {
              if (!experimentId) return;
              void (async () => {
                setListLoading(true);
                setListError(null);
                try {
                  setRows(await api.experiments.executions(experimentId));
                } catch (error) {
                  setListError(
                    error instanceof Error ? error.message : "Failed to load executions",
                  );
                } finally {
                  setListLoading(false);
                }
              })();
            }}
          >
            Refresh
          </Button>
        }
      />

      {listError ? (
        <p
          role="alert"
          className="rounded border border-error/30 bg-error-container px-gutter-md py-gutter-sm font-body text-body-sm text-on-error-container"
        >
          {listError}
        </p>
      ) : null}

      <Card>
        <div className="grid gap-gutter-md md:grid-cols-2 xl:grid-cols-4">
          <FormField id="exec-experiment" label="Experiment">
            <Select
              id="exec-experiment"
              value={experimentId}
              onChange={(event) => setExperimentId(event.target.value)}
            >
              {experimentList.length === 0 ? (
                <option value="">No experiments available</option>
              ) : null}
              {experimentList.map((experiment) => (
                <option key={experiment.id} value={experiment.id}>
                  {experiment.name} ({experiment.status})
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="exec-target" label="Target">
            <Select
              id="exec-target"
              value={targetFilter}
              onChange={(event) => setTargetFilter(event.target.value)}
            >
              <option value="">All targets</option>
              {targets.map((label) => (
                <option key={label} value={label}>
                  {label}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="exec-status" label="Status">
            <Select
              id="exec-status"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
            >
              <option value="">All statuses</option>
              <option value="completed">Completed</option>
              <option value="error">Error</option>
              <option value="cancelled">Cancelled</option>
              <option value="running">Running</option>
              <option value="queued">Queued</option>
            </Select>
          </FormField>
          <FormField id="exec-search" label="Search cases">
            <Input
              id="exec-search"
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Case, prompt, output"
            />
          </FormField>
        </div>
        <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
          Showing {filteredRows.length} of {rows.length} executions
        </p>
      </Card>

      <div className="grid grid-cols-1 gap-gutter-md xl:grid-cols-[minmax(0,1fr)_420px]">
        <Card padding="none" className="overflow-hidden">
          <div className="border-b border-outline-variant px-gutter-md py-gutter-md">
            <h2 className="font-headline text-headline-sm">Execution results</h2>
          </div>
          {listLoading ? (
            <div className="p-6 font-body text-body-sm text-on-surface-variant">
              Loading execution rows…
            </div>
          ) : rows.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="No executions"
                description="Run an experiment to see case-level execution rows."
              />
            </div>
          ) : filteredRows.length === 0 ? (
            <div className="p-6">
              <EmptyState
                compact
                title="No matching executions"
                description="Adjust the target, status, or search filters."
              />
            </div>
          ) : (
            <ScrollRegion
              label="Execution results"
              axis="both"
              stickyHeader
              className="max-h-[clamp(22rem,calc(100vh-19rem),48rem)]"
            >
              <table className="w-full min-w-[720px] text-left">
                <caption className="sr-only">Execution results</caption>
                <thead>
                  <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                    <th scope="col" className="px-gutter-md py-gutter-sm">Case</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Target</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Status</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Evaluations</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Latency</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Cost</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Created</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredRows.map((row) => {
                    const evaluations = row.evaluations ?? [];
                    const passed = evaluations.filter((item) => item.passed).length;
                    const isSelected = selected?.id === row.id;
                    return (
                      <tr
                        key={row.id}
                        className={`border-b border-outline-variant/60 font-body text-body-sm ${
                          isSelected ? "bg-surface-container-low" : ""
                        }`}
                      >
                        <td className="px-gutter-md py-gutter-md">
                          <button
                            type="button"
                            onClick={() => void openExecution(row)}
                            aria-pressed={isSelected}
                            className="text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                          >
                            <span className="block font-mono text-mono-sm text-on-surface underline-offset-2 hover:underline">
                              {row.test_case?.test_id ?? row.test_case_id.slice(0, 8)}
                            </span>
                            <span className="block max-w-48 truncate text-on-surface-variant">
                              {row.test_case?.prompt || "—"}
                            </span>
                          </button>
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          {row.target?.label ?? row.target_id.slice(0, 8)}
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          <Badge variant={statusVariant(row.status)}>
                            {titleCase(row.status)}
                          </Badge>
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {evaluations.length === 0
                            ? "—"
                            : `${passed}/${evaluations.length} passed`}
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {formatMs(row.duration_ms)}
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {row.response?.cost_estimate_usd == null
                            ? "—"
                            : formatUsd(row.response.cost_estimate_usd, 5)}
                        </td>
                        <td className="px-gutter-md py-gutter-md text-on-surface-variant">
                          {formatDate(row.created_at)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </ScrollRegion>
          )}
        </Card>

        <Card ref={detail.ref} className="scrollbar-subtle scroll-mt-24 xl:sticky xl:top-20 xl:max-h-[calc(100vh-6rem)] xl:self-start xl:overflow-y-auto">
          <div className="mb-gutter-md flex items-start justify-between gap-gutter-sm">
            <h2 className="font-headline text-headline-sm">Execution inspector</h2>
            {selected ? (
              <Button size="sm" variant="ghost" onClick={() => setSelected(null)}>
                Close
              </Button>
            ) : null}
          </div>
          {detailError ? (
            <p
              role="alert"
              className="mb-gutter-sm rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-sm font-body text-body-sm text-on-error-container"
            >
              {detailError}
            </p>
          ) : null}
          {!selected ? (
            <p className="font-body text-body-md text-on-surface-variant">
              Select an execution row to inspect prompts, outputs, and evaluator verdicts.
            </p>
          ) : (
            <div className="flex flex-col gap-gutter-md font-body text-body-sm">
              <div className="flex flex-wrap items-center gap-gutter-sm">
                <Badge variant={statusVariant(selected.status)}>
                  {titleCase(selected.status)}
                </Badge>
                <span className="font-mono text-mono-sm text-on-surface-variant">
                  {selected.test_case?.test_id ?? selected.test_case_id.slice(0, 8)}
                </span>
                <span className="text-on-surface-variant">
                  {selected.target?.label ?? "Unknown target"}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-gutter-sm">
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Duration
                  </p>
                  <p>{formatMs(selected.duration_ms)}</p>
                </div>
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Attempt
                  </p>
                  <p>{selected.attempt ?? 1}</p>
                </div>
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Tokens
                  </p>
                  <p>
                    {formatNumber(
                      selected.response?.usage?.total_tokens ??
                        (selected.response?.usage?.input_tokens != null ||
                        selected.response?.usage?.output_tokens != null
                          ? (selected.response?.usage?.input_tokens ?? 0) +
                            (selected.response?.usage?.output_tokens ?? 0)
                          : undefined),
                    )}
                  </p>
                </div>
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Created
                  </p>
                  <p className="text-on-surface-variant">
                    {formatDate(selected.created_at)}
                  </p>
                </div>
              </div>

              {selected.test_case ? (
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Prompt
                  </p>
                  <pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap rounded border border-outline-variant bg-surface-container-lowest p-gutter-sm font-mono text-mono-sm">
                    {selected.test_case.prompt ||
                      (typeof selected.test_case.input === "string"
                        ? selected.test_case.input
                        : JSON.stringify(selected.test_case.input, null, 2))}
                  </pre>
                </div>
              ) : null}

              <div>
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Output
                </p>
                <pre className="mt-1 max-h-56 overflow-auto whitespace-pre-wrap rounded border border-outline-variant bg-surface-container-lowest p-gutter-sm font-mono text-mono-sm text-on-surface">
                  {selected.response?.content || "No output recorded."}
                </pre>
              </div>

              {selected.error ? (
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Error
                  </p>
                  <p className="mt-1 rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-sm text-on-error-container">
                    {selected.error.message || JSON.stringify(selected.error)}
                  </p>
                </div>
              ) : null}

              <div>
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Evaluations
                </p>
                {(selected.evaluations ?? []).length === 0 ? (
                  <p className="mt-1 text-on-surface-variant">
                    No evaluations recorded for this execution.
                  </p>
                ) : (
                  <ul className="mt-1 flex flex-col gap-gutter-sm">
                    {(selected.evaluations ?? []).map((evaluation) => (
                      <li
                        key={evaluation.id}
                        className="rounded border border-outline-variant p-gutter-sm"
                      >
                        <div className="flex items-center justify-between gap-gutter-sm">
                          <span className="font-label text-label-md">
                            {evaluation.evaluator_name || evaluation.evaluator_key}
                          </span>
                          <Badge variant={evaluation.passed ? "success" : "error"}>
                            {formatPct(evaluation.score)} · {titleCase(evaluation.verdict)}
                          </Badge>
                        </div>
                        <div className="mt-1 text-on-surface-variant">
                          Threshold {formatPct(evaluation.threshold)}
                        </div>
                        {evaluation.rationale ? (
                          <p className="mt-1 text-on-surface-variant">
                            {evaluation.rationale}
                          </p>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}
        </Card>
      </div>
    </>
  );
}
