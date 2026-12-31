"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import {
  formatDate,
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
  Input,
  PageHeader,
  ScrollRegion,
  Select,
} from "@/components/ui";

type Filters = {
  range: string;
  target_type: string;
  provider: string;
  target_label: string;
  start_date: string;
  end_date: string;
  experiment_id: string;
};

const EMPTY_FILTERS: Filters = {
  range: "",
  target_type: "",
  provider: "",
  target_label: "",
  start_date: "",
  end_date: "",
  experiment_id: "",
};

function uniqueOptions(items: unknown[] | undefined): string[] {
  return Array.from(new Set((items ?? []).map(String)));
}

function Kpi({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note?: string;
}) {
  return (
    <Card className="flex h-full min-w-0 flex-col justify-between gap-gutter-sm">
      <p className="font-label text-label-sm uppercase text-on-surface-variant">{label}</p>
      <p className="break-words font-headline text-headline-lg tabular-nums text-on-surface">{value}</p>
      {note ? <p className="font-body text-body-sm text-on-surface-variant">{note}</p> : null}
    </Card>
  );
}

export function PerformanceScreen() {
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const { data, error, loading, reload } = useApi(
    () =>
      api.analytics.performance({
        range: filters.range || undefined,
        target_type: filters.target_type || undefined,
        provider: filters.provider || undefined,
        target_label: filters.target_label || undefined,
        start_date: filters.start_date || undefined,
        end_date: filters.end_date || undefined,
        experiment_id: filters.experiment_id || undefined,
      }),
    [filters],
  );
  const [draft, setDraft] = useState<Filters>(EMPTY_FILTERS);

  useEffect(() => {
    setDraft(filters);
  }, [filters]);

  const summary: Record<string, any> = data?.summary ?? {};
  const byTarget = (Array.isArray(data?.by_target) ? data.by_target : []) as any[];
  const byProvider = (Array.isArray(data?.by_provider) ? data.by_provider : []) as any[];
  const timeSeries = (Array.isArray(data?.time_series) ? data.time_series : []) as any[];
  const slowest = (Array.isArray(data?.slowest) ? data.slowest : []) as any[];
  const options = (data?.filters?.options ?? {}) as Record<string, any[]>;
  const targetTypeOptions = uniqueOptions(options.target_types ?? ["model", "application"]);
  const providerOptions = uniqueOptions(options.providers);
  const targetOptions = uniqueOptions(options.targets);
  const experimentOptions = uniqueOptions(options.experiments);
  const costValue = summary.estimated_cost_usd;

  const activeFilterCount = useMemo(
    () => Object.values(filters).filter((value) => value !== "").length,
    [filters],
  );

  if (loading && !data) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">
        Loading performance analytics…
      </div>
    );
  }
  if (error && !data) {
    return (
      <ErrorState
        title="Could not load performance analytics"
        description={error}
        action={<Button onClick={() => void reload()}>Retry</Button>}
      />
    );
  }

  return (
    <>
      <PageHeader
        title="Performance & Cost"
        description="Track latency percentiles, throughput, token consumption, and cost efficiency across models and applications."
        actions={
          <Button variant="secondary" onClick={() => void reload()}>
            Refresh
          </Button>
        }
      />

      {error ? (
        <p
          role="alert"
          className="rounded border border-error/30 bg-error-container px-gutter-md py-gutter-sm font-body text-body-sm text-on-error-container"
        >
          {error}
        </p>
      ) : null}

      <Card>
        <form
          className="grid gap-gutter-md md:grid-cols-2 xl:grid-cols-4"
          onSubmit={(event) => {
            event.preventDefault();
            setFilters(draft);
          }}
        >
          <FormField id="perf-range" label="Time range">
            <Select
              id="perf-range"
              value={draft.range}
              onChange={(event) => setDraft({ ...draft, range: event.target.value })}
            >
              <option value="">All time</option>
              <option value="24h">Last 24 hours</option>
              <option value="7d">Last 7 days</option>
              <option value="30d">Last 30 days</option>
              <option value="90d">Last 90 days</option>
            </Select>
          </FormField>
          <FormField id="perf-type" label="Target type">
            <Select
              id="perf-type"
              value={draft.target_type}
              onChange={(event) => setDraft({ ...draft, target_type: event.target.value })}
            >
              <option value="">All target types</option>
              {targetTypeOptions.map((item) => (
                <option key={item} value={item}>
                  {titleCase(item)}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="perf-provider" label="Provider">
            <Select
              id="perf-provider"
              value={draft.provider}
              onChange={(event) => setDraft({ ...draft, provider: event.target.value })}
            >
              <option value="">All providers</option>
              {providerOptions.map((item) => (
                <option key={item} value={item}>
                  {titleCase(item)}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="perf-target" label="Target">
            <Select
              id="perf-target"
              value={draft.target_label}
              onChange={(event) => setDraft({ ...draft, target_label: event.target.value })}
            >
              <option value="">All targets</option>
              {targetOptions.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="perf-experiment" label="Experiment">
            <Select
              id="perf-experiment"
              value={draft.experiment_id}
              onChange={(event) => setDraft({ ...draft, experiment_id: event.target.value })}
            >
              <option value="">All experiments</option>
              {experimentOptions.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="perf-start" label="Start date">
            <Input
              id="perf-start"
              type="date"
              value={draft.start_date}
              onChange={(event) => setDraft({ ...draft, start_date: event.target.value })}
            />
          </FormField>
          <FormField id="perf-end" label="End date">
            <Input
              id="perf-end"
              type="date"
              value={draft.end_date}
              onChange={(event) => setDraft({ ...draft, end_date: event.target.value })}
            />
          </FormField>
          <div className="flex items-end gap-gutter-sm">
            <Button type="submit">Apply filters</Button>
            <Button
              type="button"
              variant="ghost"
              disabled={activeFilterCount === 0 && Object.values(draft).every((v) => !v)}
              onClick={() => {
                setDraft(EMPTY_FILTERS);
                setFilters(EMPTY_FILTERS);
              }}
            >
              Clear
            </Button>
          </div>
        </form>
      </Card>

      <div className="grid grid-cols-2 gap-gutter-sm sm:gap-gutter-md xl:grid-cols-4">
        <Kpi
          label="Avg latency"
          value={formatMs(summary.avg_latency_ms)}
          note={`${formatNumber(summary.executions_total ?? 0)} executions`}
        />
        <Kpi
          label="P95 latency"
          value={formatMs(summary.p95_latency_ms)}
          note={`P50 ${formatMs(summary.p50_latency_ms)} · P99 ${formatMs(summary.p99_latency_ms)}`}
        />
        <Kpi
          label="Total tokens"
          value={formatNumber(summary.total_tokens ?? 0)}
          note={`${formatPct(summary.usage_coverage)} usage coverage`}
        />
        <Kpi
          label="Estimated cost"
          value={costValue == null ? "—" : formatUsd(costValue, 4)}
          note={
            costValue == null
              ? String(summary.cost_note ?? "Cost unavailable")
              : summary.cost_per_success_usd != null
                ? `${formatUsd(summary.cost_per_success_usd, 4)} per success`
                : "Provider cost estimate"
          }
        />
        <Kpi
          label="Success rate"
          value={formatPct(
            summary.executions_total
              ? 1 - Number(summary.error_rate ?? 0)
              : null,
          )}
          note={`${formatNumber(summary.failed ?? 0)} failed · ${formatNumber(summary.timeout_count ?? 0)} timeouts`}
        />
        <Kpi
          label="Throughput"
          value={
            typeof summary.throughput_rps === "number"
              ? `${summary.throughput_rps.toFixed(4)} rps`
              : "—"
          }
          note={String(summary.throughput_note ?? "Completed executions per second")}
        />
        <Kpi
          label="P50 latency"
          value={formatMs(summary.p50_latency_ms)}
          note={`Min ${formatMs(summary.min_latency_ms)} · Max ${formatMs(summary.max_latency_ms)}`}
        />
        <Kpi
          label="Tokens split"
          value={`${formatNumber(summary.input_tokens ?? 0)} / ${formatNumber(summary.output_tokens ?? 0)}`}
          note="Input / output tokens"
        />
      </div>

      <div className="grid grid-cols-1 gap-gutter-lg xl:grid-cols-2">
        <Card padding="none" className="overflow-hidden">
          <div className="border-b border-outline-variant px-gutter-md py-gutter-md">
            <h2 className="font-headline text-headline-sm">Performance by target</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Latency, tokens, and cost aggregated per target endpoint.
            </p>
          </div>
          {byTarget.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="No target metrics"
                description="Run an experiment to capture latency and token usage metrics."
              />
            </div>
          ) : (
            <ScrollRegion
              label="Performance by target"
              axis="both"
              stickyHeader
              className="max-h-[22rem]"
            >
              <table className="w-full min-w-[440px] text-left">
                <caption className="sr-only">Performance by target</caption>
                <thead>
                  <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                    <th scope="col" className="px-gutter-md py-gutter-sm">Target</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Executions</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Avg</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">P95</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Tokens</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Cost / req</th>
                  </tr>
                </thead>
                <tbody>
                  {byTarget.map((row, index) => (
                    <tr
                      key={`${row.target_id ?? row.target_label}-${index}`}
                      className="border-b border-outline-variant/60 font-body text-body-sm"
                    >
                      <td className="px-gutter-md py-gutter-md">
                        <div className="font-label text-label-md">{row.target_label}</div>
                        <div className="text-on-surface-variant">
                          {titleCase(String(row.target_type ?? "model"))}
                          {row.provider ? ` · ${titleCase(String(row.provider))}` : ""}
                        </div>
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatNumber(row.executions ?? 0)}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatMs(row.avg_latency_ms)}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatMs(row.p95_latency_ms)}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatNumber(row.total_tokens ?? 0)}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {row.avg_cost_per_request_usd == null
                          ? "—"
                          : formatUsd(row.avg_cost_per_request_usd, 6)}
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
            <h2 className="font-headline text-headline-sm">Daily latency & cost series</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Daily rollups for the filtered executions.
            </p>
          </div>
          {timeSeries.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="No time series data"
                description="Complete executions with timestamps to populate daily rollups."
              />
            </div>
          ) : (
            <ScrollRegion
              label="Daily performance series"
              axis="both"
              stickyHeader
              className="max-h-[22rem]"
            >
              <table className="w-full min-w-[440px] text-left">
                <caption className="sr-only">Daily performance series</caption>
                <thead>
                  <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                    <th scope="col" className="px-gutter-md py-gutter-sm">Date</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Executions</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Avg</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">P95</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Tokens</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Cost</th>
                  </tr>
                </thead>
                <tbody>
                  {timeSeries.map((row, index) => (
                    <tr
                      key={`${row.date}-${index}`}
                      className="border-b border-outline-variant/60 font-body text-body-sm"
                    >
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {row.date}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatNumber(row.executions ?? 0)}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatMs(row.avg_latency_ms)}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatMs(row.p95_latency_ms)}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatNumber(row.total_tokens ?? 0)}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {row.estimated_cost_usd == null
                          ? "—"
                          : formatUsd(row.estimated_cost_usd, 6)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </ScrollRegion>
          )}
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-gutter-lg xl:grid-cols-2">
        <Card padding="none" className="overflow-hidden">
          <div className="border-b border-outline-variant px-gutter-md py-gutter-md">
            <h2 className="font-headline text-headline-sm">Slowest executions</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Highest-duration executions in the current filter.
            </p>
          </div>
          {slowest.length === 0 ? (
            <div className="p-6">
              <EmptyState
                compact
                title="No slow executions recorded"
                description="Latency records appear once executions complete."
              />
            </div>
          ) : (
            <ScrollRegion
              label="Slowest executions"
              axis="both"
              stickyHeader
              className="max-h-[22rem]"
            >
              <table className="w-full min-w-[440px] text-left">
                <caption className="sr-only">Slowest executions</caption>
                <thead>
                  <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                    <th scope="col" className="px-gutter-md py-gutter-sm">Case</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Target</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Duration</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Status</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Created</th>
                  </tr>
                </thead>
                <tbody>
                  {slowest.map((row, index) => (
                    <tr
                      key={row.execution_id ?? index}
                      className="border-b border-outline-variant/60 font-body text-body-sm"
                    >
                      <td className="px-gutter-md py-gutter-md">
                        <div className="font-mono text-mono-sm">{row.case_label ?? "—"}</div>
                        <div className="text-on-surface-variant">{row.experiment_name ?? "—"}</div>
                      </td>
                      <td className="px-gutter-md py-gutter-md">{row.target_label ?? "—"}</td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatMs(row.duration_ms)}
                      </td>
                      <td className="px-gutter-md py-gutter-md">
                        <Badge variant={row.status === "completed" ? "success" : "error"}>
                          {titleCase(String(row.status ?? "unknown"))}
                        </Badge>
                      </td>
                      <td className="px-gutter-md py-gutter-md text-on-surface-variant">
                        {formatDate(row.created_at)}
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
            <h2 className="font-headline text-headline-sm">Performance by provider</h2>
          </div>
          {byProvider.length === 0 ? (
            <div className="p-6">
              <EmptyState compact title="No provider metrics" description="Provider rollups appear after runs complete." />
            </div>
          ) : (
            <ScrollRegion
              label="Performance by provider"
              axis="both"
              stickyHeader
              className="max-h-[22rem]"
            >
              <table className="w-full min-w-[440px] text-left">
                <caption className="sr-only">Performance by provider</caption>
                <thead>
                  <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                    <th scope="col" className="px-gutter-md py-gutter-sm">Provider</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Executions</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Avg latency</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">P95</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Tokens</th>
                  </tr>
                </thead>
                <tbody>
                  {byProvider.map((row, index) => (
                    <tr
                      key={`${row.provider ?? index}`}
                      className="border-b border-outline-variant/60 font-body text-body-sm"
                    >
                      <td className="px-gutter-md py-gutter-md font-label text-label-md">
                        {titleCase(String(row.provider ?? "unknown"))}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatNumber(row.executions ?? 0)}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatMs(row.avg_latency_ms)}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatMs(row.p95_latency_ms)}
                      </td>
                      <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                        {formatNumber(row.total_tokens ?? 0)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </ScrollRegion>
          )}
        </Card>
      </div>
    </>
  );
}
