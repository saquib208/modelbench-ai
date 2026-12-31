"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ReactNode } from "react";

import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  Skeleton,
  buttonClassName,
} from "@/components/ui";
import { useAuth } from "@/features/auth/auth-provider";
import { api } from "@/lib/api";
import { formatDate, formatMs, formatNumber, shortId, titleCase } from "@/lib/format";
import { useApi } from "@/lib/use-api";

type JsonRecord = Record<string, any>;

type TrendPoint = {
  id: string;
  name: string;
  date: string | null;
  quality: number | null;
  passRate: number | null;
  outcome: string | null;
  gatePassed: boolean | null;
};

type CompareRow = {
  id: string;
  label: string;
  provider: string | null;
  quality: number | null;
  passRate: number | null;
  latency: number | null;
  delta: number | null;
  experiments: number;
};

function asRecord(value: unknown): JsonRecord {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as JsonRecord)
    : {};
}

function asArray<T = JsonRecord>(value: unknown): T[] {
  return Array.isArray(value) ? (value as T[]) : [];
}

function toNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/** Normalize a ratio (0-1) or an already-percent value (0-100) to 0-100. */
function toPct(value: unknown): number | null {
  const numeric = toNumber(value);
  if (numeric == null) return null;
  return numeric >= 0 && numeric <= 1 ? numeric * 100 : numeric;
}

function clampPct(value: number | null): number {
  if (value == null) return 0;
  return Math.max(0, Math.min(100, value));
}

function formatPercent(value: number | null, digits = 1): string {
  if (value == null || Number.isNaN(value)) return "—";
  return `${value.toFixed(digits)}%`;
}

function formatShortDate(value: unknown): string {
  if (typeof value !== "string" || !value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function toneForPct(value: number | null, good = 90, warn = 75): string {
  if (value == null) return "text-on-surface";
  if (value >= good) return "text-on-surface";
  if (value >= warn) return "text-warning";
  return "text-error";
}

function useElementWidth() {
  const ref = useRef<HTMLDivElement | null>(null);
  const [width, setWidth] = useState(0);

  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const update = () => setWidth(Math.round(element.clientWidth));
    update();
    if (typeof ResizeObserver === "undefined") {
      window.addEventListener("resize", update);
      return () => window.removeEventListener("resize", update);
    }
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  return { ref, width };
}

function KpiCard({
  label,
  value,
  note,
  valueClass = "text-on-surface",
  title,
}: {
  label: string;
  value: string;
  note: ReactNode;
  valueClass?: string;
  title?: string;
}) {
  return (
    <article
      className="flex h-full min-w-0 flex-col justify-between gap-gutter-sm rounded-md border border-outline-variant bg-surface-container-lowest p-gutter-md sm:p-gutter-lg"
      title={title}
    >
      <h2 className="break-words font-label text-label-md text-on-surface-variant">
        {label}
      </h2>
      <div className="flex flex-wrap items-end justify-between gap-x-gutter-sm gap-y-gutter-xs">
        <p
          className={`font-headline text-headline-lg leading-tight tabular-nums ${valueClass}`}
        >
          {value}
        </p>
        <div className="min-w-0 text-right font-body text-body-sm tabular-nums text-on-surface-variant">
          {note}
        </div>
      </div>
    </article>
  );
}

function TrendLegend() {
  return (
    <div className="flex flex-wrap items-center gap-x-gutter-md gap-y-gutter-xs font-body text-body-sm text-on-surface-variant">
      <span className="inline-flex items-center gap-gutter-xs">
        <span className="h-2 w-2 rounded-sm bg-success" aria-hidden="true" />
        Passed
      </span>
      <span className="inline-flex items-center gap-gutter-xs">
        <span className="h-2 w-2 rounded-sm bg-warning" aria-hidden="true" />
        Review
      </span>
      <span className="inline-flex items-center gap-gutter-xs">
        <span className="h-2 w-2 rounded-sm bg-error" aria-hidden="true" />
        Failed
      </span>
    </div>
  );
}

function QualityTrendChart({ points }: { points: TrendPoint[] }) {
  const { ref, width } = useElementWidth();
  const chartHeight = 260;
  const left = 44;
  const right = 16;
  const top = 20;
  const bottom = 34;
  const plotWidth = Math.max(width, points.length * 48 + left + right);
  const innerW = plotWidth - left - right;
  const innerH = chartHeight - top - bottom;

  const values = points
    .map((point) => point.quality)
    .filter((value): value is number => value != null);
  const dataMin = values.length > 0 ? Math.min(...values) : 0;
  const dataMax = values.length > 0 ? Math.max(...values) : 100;
  let low = Math.max(0, Math.floor((dataMin - 5) / 5) * 5);
  let high = Math.min(100, Math.ceil((dataMax + 5) / 5) * 5);
  if (high - low < 20) {
    high = Math.min(100, low + 20);
    if (high - low < 20) low = Math.max(0, high - 20);
  }
  if (high === low) high = Math.min(100, low + 10);
  const ticks = Array.from({ length: 5 }, (_, index) => low + ((high - low) * index) / 4);

  const xFor = (index: number) =>
    left + (points.length <= 1 ? innerW / 2 : (index / (points.length - 1)) * innerW);
  const yFor = (value: number) =>
    top + ((high - Math.min(high, Math.max(low, value))) / (high - low)) * innerH;

  let linePath = "";
  let penDown = false;
  points.forEach((point, index) => {
    if (point.quality == null) {
      penDown = false;
      return;
    }
    const command = penDown ? "L" : "M";
    linePath += `${command}${xFor(index).toFixed(1)} ${yFor(point.quality).toFixed(1)} `;
    penDown = true;
  });

  const lastWithValue = [...points].reverse().find((point) => point.quality != null);

  return (
    <div
      ref={ref}
      className="scrollbar-subtle w-full min-w-0 overflow-x-auto overflow-y-hidden pb-1"
    >
      {width > 0 ? (
        <svg
          width={plotWidth}
          height={chartHeight}
          viewBox={`0 0 ${plotWidth} ${chartHeight}`}
          role="img"
          aria-label={`Quality score trend for ${points.length} recent benchmark runs`}
          className="block"
        >
          {ticks.map((tick) => {
            const y = yFor(tick);
            return (
              <g key={tick}>
                <line
                  x1={left}
                  y1={y}
                  x2={plotWidth - right}
                  y2={y}
                  stroke="#E3E7E3"
                  strokeWidth="1"
                />
                <text
                  x={left - 8}
                  y={y + 4}
                  textAnchor="end"
                  fontSize="11"
                  fill="#626C65"
                  fontFamily="Source Code Pro, monospace"
                >
                  {Math.round(tick)}%
                </text>
              </g>
            );
          })}

          {linePath ? (
            <path
              d={linePath}
              fill="none"
              stroke="#166534"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          ) : null}

          {points.map((point, index) => {
            const x = xFor(index);
            const label = formatShortDate(point.date);
            if (point.quality == null) {
              return (
                <text
                  key={`${point.id}-${index}`}
                  x={x}
                  y={chartHeight - 10}
                  textAnchor="middle"
                  fontSize="10.5"
                  fill="#626C65"
                >
                  {label}
                </text>
              );
            }
            const y = yFor(point.quality);
            const isLast = point === lastWithValue;
            return (
              <g key={`${point.id}-${index}`}>
                <circle
                  cx={x}
                  cy={y}
                  r={isLast ? 4.5 : 3.5}
                  fill={isLast ? "#166534" : "#FFFFFF"}
                  stroke="#166534"
                  strokeWidth="2"
                >
                  <title>
                    {`${point.name} · ${formatPercent(point.quality)} quality${
                      point.date ? ` · ${formatShortDate(point.date)}` : ""
                    }`}
                  </title>
                </circle>
                {isLast ? (
                  <text
                    x={Math.min(x, plotWidth - right - 28)}
                    y={Math.max(top + 10, y - 10)}
                    textAnchor="middle"
                    fontSize="11"
                    fontWeight="700"
                    fill="#14532D"
                    fontFamily="Lato, sans-serif"
                  >
                    {formatPercent(point.quality)}
                  </text>
                ) : null}
                <text
                  x={x}
                  y={chartHeight - 10}
                  textAnchor="middle"
                  fontSize="10.5"
                  fill="#626C65"
                  fontFamily="Lato, sans-serif"
                >
                  {label}
                </text>
              </g>
            );
          })}
        </svg>
      ) : (
        <div className="h-[260px]" aria-hidden="true" />
      )}
    </div>
  );
}

function PassRateChart({ points }: { points: TrendPoint[] }) {
  const { ref, width } = useElementWidth();
  const chartHeight = 260;
  const left = 40;
  const right = 16;
  const top = 20;
  const bottom = 34;
  const plotWidth = Math.max(width, points.length * 44 + left + right);
  const innerW = plotWidth - left - right;
  const innerH = chartHeight - top - bottom;
  const slot = innerW / Math.max(points.length, 1);
  const barWidth = Math.max(10, Math.min(26, slot * 0.46));
  const ticks = [0, 25, 50, 75, 100];
  const yFor = (value: number) => top + ((100 - clampPct(value)) / 100) * innerH;

  return (
    <div
      ref={ref}
      className="scrollbar-subtle w-full min-w-0 overflow-x-auto overflow-y-hidden pb-1"
    >
      {width > 0 ? (
        <svg
          width={plotWidth}
          height={chartHeight}
          viewBox={`0 0 ${plotWidth} ${chartHeight}`}
          role="img"
          aria-label={`Pass rate by run for ${points.length} recent benchmark runs`}
          className="block"
        >
          {ticks.map((tick) => {
            const y = yFor(tick);
            return (
              <g key={tick}>
                <line
                  x1={left}
                  y1={y}
                  x2={plotWidth - right}
                  y2={y}
                  stroke="#E3E7E3"
                  strokeWidth="1"
                />
                <text
                  x={left - 8}
                  y={y + 4}
                  textAnchor="end"
                  fontSize="11"
                  fill="#626C65"
                  fontFamily="Source Code Pro, monospace"
                >
                  {tick}%
                </text>
              </g>
            );
          })}

          {points.map((point, index) => {
            const x = left + index * slot + (slot - barWidth) / 2;
            const barHeight =
              point.passRate != null ? (clampPct(point.passRate) / 100) * innerH : 0;
            const passed =
              point.gatePassed === true || point.outcome === "passed";
            const failed =
              point.gatePassed === false || point.outcome === "failed";
            const fill = passed ? "#15803D" : failed ? "#B91C1C" : "#B45309";
            const statusLabel = passed ? "Passed" : failed ? "Failed" : "Needs review";
            return (
              <g key={`${point.id}-${index}`}>
                <rect
                  x={x}
                  y={top}
                  width={barWidth}
                  height={innerH}
                  rx="3"
                  fill="#F0F2EF"
                />
                {point.passRate != null ? (
                  <rect
                    x={x}
                    y={top + innerH - barHeight}
                    width={barWidth}
                    height={Math.max(barHeight, 2)}
                    rx="3"
                    fill={fill}
                  />
                ) : null}
                <title>
                  {`${point.name} · Pass rate ${formatPercent(point.passRate)} · ${statusLabel}${
                    point.date ? ` · ${formatShortDate(point.date)}` : ""
                  }`}
                </title>
                <text
                  x={x + barWidth / 2}
                  y={chartHeight - 10}
                  textAnchor="middle"
                  fontSize="10.5"
                  fill="#626C65"
                  fontFamily="Lato, sans-serif"
                >
                  {formatShortDate(point.date)}
                </text>
              </g>
            );
          })}
        </svg>
      ) : (
        <div className="h-[260px]" aria-hidden="true" />
      )}
    </div>
  );
}

function ModelComparisonPanel({ rows }: { rows: CompareRow[] }) {
  return (
    <Card className="flex h-full min-w-0 flex-col gap-gutter-md lg:col-span-7">
      <header className="flex flex-wrap items-start justify-between gap-gutter-sm">
        <div className="min-w-0">
          <h2 className="font-headline text-headline-sm text-on-surface">
            Model Performance Comparison
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Latest quality score and pass rate per target
          </p>
        </div>
        <div className="flex items-center gap-gutter-md font-body text-body-sm text-on-surface-variant">
          <span className="inline-flex items-center gap-gutter-xs">
            <span className="h-2 w-2 rounded-sm bg-primary" aria-hidden="true" />
            Quality
          </span>
          <span className="inline-flex items-center gap-gutter-xs">
            <span
              className="h-2 w-2 rounded-sm bg-tertiary"
              aria-hidden="true"
            />
            Pass rate
          </span>
        </div>
      </header>

      {rows.length === 0 ? (
        <EmptyState
          title="No comparison data"
          description="Run an experiment with targets to compare performance."
        />
      ) : (
        <div className="scrollbar-subtle flex max-h-[292px] min-w-0 flex-col divide-y divide-outline-variant overflow-y-auto pr-1">
          {rows.map((row) => (
            <div
              key={row.id}
              className="flex min-w-0 flex-col gap-gutter-xs py-gutter-md first:pt-0 last:pb-0"
            >
              <div className="flex items-center justify-between gap-gutter-sm">
                <div className="min-w-0">
                  <p
                    className="truncate font-label text-label-md text-on-surface"
                    title={row.label}
                  >
                    {row.label}
                  </p>
                  <p className="truncate font-body text-body-sm text-on-surface-variant">
                    {[
                      row.provider ? titleCase(row.provider) : null,
                      `${formatNumber(row.experiments)} run${row.experiments === 1 ? "" : "s"}`,
                      row.latency != null ? `${formatMs(row.latency)} avg` : null,
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-gutter-xs">
                  {row.delta != null ? (
                    <Badge
                      variant={row.delta > 0 ? "success" : row.delta < 0 ? "error" : "neutral"}
                    >
                      {row.delta > 0 ? "+" : ""}
                      {(row.delta * 100).toFixed(1)}%
                    </Badge>
                  ) : null}
                  <span className="font-mono text-mono-md tabular-nums text-on-surface">
                    {formatPercent(row.quality)}
                  </span>
                </div>
              </div>
              <div className="flex items-center gap-gutter-sm">
                <span className="w-10 shrink-0 font-body text-[11px] text-on-surface-variant">
                  Quality
                </span>
                <div className="h-1.5 min-w-0 flex-1 overflow-hidden rounded-full bg-surface-container">
                  <div
                    className="h-full rounded-full bg-primary"
                    style={{ width: `${clampPct(row.quality)}%` }}
                  />
                </div>
              </div>
              <div className="flex items-center gap-gutter-sm">
                <span className="w-10 shrink-0 font-body text-[11px] text-on-surface-variant">
                  Pass
                </span>
                <div className="h-1.5 min-w-0 flex-1 overflow-hidden rounded-full bg-surface-container">
                  <div
                    className="h-full rounded-full bg-tertiary"
                    style={{ width: `${clampPct(row.passRate)}%` }}
                  />
                </div>
                <span className="w-12 shrink-0 text-right font-mono text-[11px] tabular-nums text-on-surface-variant">
                  {formatPercent(row.passRate)}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

type Dimension = {
  label: string;
  value: number | null;
  colorClass: string;
  detail?: string;
};

function QualityPanel({
  dimensions,
  failureCategories,
  failureLabel,
  totalFailures,
}: {
  dimensions: Dimension[];
  failureCategories: { category: string; count: number }[];
  failureLabel: string | null;
  totalFailures: number;
}) {
  const maxCategoryCount = Math.max(
    1,
    ...failureCategories.map((category) => category.count),
  );

  return (
    <Card className="flex h-full min-w-0 flex-col gap-gutter-md lg:col-span-5">
      <header>
        <h2 className="font-headline text-headline-sm text-on-surface">
          Quality Dimensions
        </h2>
        <p className="font-body text-body-sm text-on-surface-variant">
          Real metrics from the latest persisted results
        </p>
      </header>

      <div className="scrollbar-subtle flex min-w-0 flex-col gap-gutter-md overflow-y-auto pr-1">
        {dimensions.length === 0 ? (
          <p className="font-body text-body-sm text-on-surface-variant">
            No quality data yet. Run a benchmark to populate dimensions.
          </p>
        ) : (
          dimensions.map((dimension) => (
            <div key={dimension.label} className="flex flex-col gap-gutter-xs">
              <div className="flex items-center justify-between gap-gutter-sm">
                <span className="min-w-0 truncate font-label text-label-md text-on-surface">
                  {dimension.label}
                </span>
                <span className="shrink-0 font-mono text-mono-sm tabular-nums text-on-surface">
                  {formatPercent(dimension.value)}
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-surface-container">
                <div
                  className={`h-full rounded-full ${dimension.colorClass}`}
                  style={{ width: `${clampPct(dimension.value)}%` }}
                />
              </div>
              {dimension.detail ? (
                <span className="font-body text-[11px] text-on-surface-variant">
                  {dimension.detail}
                </span>
              ) : null}
            </div>
          ))
        )}

        {failureCategories.length > 0 ? (
          <div className="flex flex-col gap-gutter-sm border-t border-outline-variant pt-gutter-md">
            <div className="flex items-baseline justify-between gap-gutter-sm">
              <h3 className="font-label text-label-md text-on-surface">
                Failure categories
              </h3>
              <span className="truncate font-body text-body-sm text-on-surface-variant">
                {failureLabel
                  ? `${formatNumber(totalFailures)} in ${failureLabel}`
                  : `${formatNumber(totalFailures)} failed`}
              </span>
            </div>
            <div className="scrollbar-subtle flex max-h-[150px] flex-col gap-gutter-sm overflow-y-auto pr-1">
              {failureCategories.map((item) => (
                <div key={item.category} className="flex flex-col gap-1">
                  <div className="flex items-center justify-between gap-gutter-sm">
                    <span
                      className="truncate font-body text-body-sm text-on-surface"
                      title={item.category}
                    >
                      {titleCase(String(item.category))}
                    </span>
                    <span className="shrink-0 font-mono text-mono-sm tabular-nums text-on-surface-variant">
                      {formatNumber(item.count)}
                    </span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-container">
                    <div
                      className="h-full rounded-full bg-warning"
                      style={{
                        width: `${Math.max(4, (item.count / maxCategoryCount) * 100)}%`,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : null}
      </div>
    </Card>
  );
}

function OverviewSkeleton() {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex flex-col gap-gutter-xl"
    >
      <span className="sr-only">Loading overview…</span>
      <div className="flex flex-wrap items-start justify-between gap-gutter-lg">
        <div className="flex flex-col gap-gutter-sm">
          <Skeleton className="h-8 w-40" />
          <Skeleton className="h-4 w-72 max-w-full" />
        </div>
        <div className="flex gap-gutter-sm">
          <Skeleton className="h-9 w-24" />
          <Skeleton className="h-9 w-28" />
          <Skeleton className="h-9 w-36" />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-gutter-md md:grid-cols-3 xl:grid-cols-6">
        {Array.from({ length: 6 }).map((_, index) => (
          <Skeleton key={index} className="h-[92px] rounded-md" />
        ))}
      </div>
      <div className="grid grid-cols-1 gap-gutter-lg lg:grid-cols-12">
        <Skeleton className="h-[360px] rounded-md lg:col-span-7" />
        <Skeleton className="h-[360px] rounded-md lg:col-span-5" />
      </div>
      <div className="grid grid-cols-1 gap-gutter-lg lg:grid-cols-12">
        <Skeleton className="h-[340px] rounded-md lg:col-span-7" />
        <Skeleton className="h-[340px] rounded-md lg:col-span-5" />
      </div>
      <div className="grid grid-cols-1 gap-gutter-lg lg:grid-cols-12">
        <Skeleton className="h-[420px] rounded-md lg:col-span-8" />
        <Skeleton className="h-[420px] rounded-md lg:col-span-4" />
      </div>
    </div>
  );
}

export function OverviewScreen() {
  const { data, error, loading, reload } = useApi(() => api.overview(), []);
  const { can } = useAuth();

  if (loading && !data) return <OverviewSkeleton />;
  if (error && !data) {
    return (
      <ErrorState
        title="Could not load overview"
        description={error}
        action={<Button onClick={() => void reload()}>Retry</Button>}
      />
    );
  }
  if (!data) {
    return (
      <ErrorState
        title="Could not load overview"
        description="Overview data is unavailable."
        action={<Button onClick={() => void reload()}>Retry</Button>}
      />
    );
  }

  const totals = asRecord(data.totals);
  const kpis = asRecord(data.kpis);
  const gateSummary = asRecord(data.release_gate_summary);
  const security = asRecord(data.security_summary);
  const failureDist = asRecord(data.failure_distribution);

  const rawTrend = asArray(data.quality_trend).slice(-12);
  const trendPoints: TrendPoint[] = rawTrend.map((point, index) => ({
    id: String(point.experiment_id ?? index),
    name: String(point.name ?? point.label ?? `Run ${index + 1}`),
    date: typeof point.date === "string" ? point.date : null,
    quality: toPct(point.quality_score),
    passRate: toPct(point.pass_rate),
    outcome: typeof point.outcome === "string" ? point.outcome : null,
    gatePassed:
      typeof point.gate_passed === "boolean" ? point.gate_passed : null,
  }));

  const compareRows: CompareRow[] = asArray(data.model_comparison).map(
    (row, index) => ({
      id: String(row.target_id ?? row.target_label ?? index),
      label: String(row.target_label ?? "Target"),
      provider:
        typeof row.provider === "string" && row.provider ? row.provider : null,
      quality: toPct(row.quality_score ?? row.quality_score_pct),
      passRate: toPct(row.pass_rate ?? row.pass_rate_pct),
      latency: toNumber(row.avg_latency_ms),
      delta:
        typeof row.quality_delta === "number" &&
        Number.isFinite(row.quality_delta)
          ? row.quality_delta
          : null,
      experiments: toNumber(row.experiments) ?? 0,
    }),
  );

  const recentExecutions = asArray(data.recent_executions);
  const recentActivity = asArray(data.recent_activity);
  const failureCategories = asArray(failureDist.by_category)
    .map((item) => ({
      category: String(item.category ?? "General"),
      count: toNumber(item.count) ?? 0,
    }))
    .filter((item) => item.count > 0);

  const qualityPct = toPct(kpis.quality_score_pct ?? kpis.quality_score);
  const passPct = toPct(kpis.pass_rate_pct ?? kpis.pass_rate);
  const criticalFindings = toNumber(totals.critical_security_findings) ?? 0;
  const openFindings = toNumber(totals.open_security_findings) ?? 0;
  const gateFailures = toNumber(gateSummary.failed) ?? 0;
  const pendingReviews =
    toNumber(totals.pending_reviews) ?? asArray(data.pending_reviews).length;

  const trendQualityValues = trendPoints
    .map((point) => point.quality)
    .filter((value): value is number => value != null);
  const trendAverage =
    trendQualityValues.length > 0
      ? trendQualityValues.reduce((sum, value) => sum + value, 0) /
        trendQualityValues.length
      : null;
  const hasTrend = trendQualityValues.length > 0;
  const passRatePoints = trendPoints.filter(
    (point) => point.passRate != null,
  );
  const hasPassRate = passRatePoints.length > 0;

  const dimensions: Dimension[] = [];
  if (qualityPct != null) {
    dimensions.push({
      label: "Quality score",
      value: qualityPct,
      colorClass: "bg-primary",
    });
  }
  if (passPct != null) {
    dimensions.push({
      label: "Pass rate",
      value: passPct,
      colorClass: "bg-primary",
    });
  }
  const usageCoverage = toPct(kpis.usage_coverage);
  if (usageCoverage != null) {
    dimensions.push({
      label: "Usage coverage",
      value: usageCoverage,
      colorClass: "bg-secondary",
    });
  }
  const securityTotal = toNumber(security.total) ?? 0;
  const securityOpen = toNumber(security.open) ?? 0;
  if (securityTotal > 0) {
    dimensions.push({
      label: "Security findings resolved",
      value: Math.max(0, ((securityTotal - securityOpen) / securityTotal) * 100),
      colorClass: "bg-success",
      detail: `${formatNumber(securityTotal - securityOpen)} of ${formatNumber(
        securityTotal,
      )} findings resolved`,
    });
  }

  const totalMakers = {
    modelsNote:
      toNumber(totals.active_models) && (toNumber(totals.active_models) ?? 0) > 0
        ? `${formatNumber(totals.active_models)} active`
        : "None active",
    applicationsNote:
      toNumber(totals.active_applications) && (toNumber(totals.active_applications) ?? 0) > 0
        ? `${formatNumber(totals.active_applications)} active`
        : "None active",
  };

  const attentionItems = [
    criticalFindings > 0
      ? `${formatNumber(criticalFindings)} critical/high security finding${
          criticalFindings === 1 ? "" : "s"
        }`
      : null,
    gateFailures > 0
      ? `${formatNumber(gateFailures)} failed release gate${gateFailures === 1 ? "" : "s"}`
      : null,
    pendingReviews > 0
      ? `${formatNumber(pendingReviews)} pending human review${pendingReviews === 1 ? "" : "s"}`
      : null,
  ].filter(Boolean) as string[];

  const hasAttention = attentionItems.length > 0;

  return (
    <>
      <PageHeader
        title="Overview"
        description="Monitor AI quality, reliability, and benchmark performance."
        actions={
          <div className="flex flex-wrap items-center gap-gutter-sm">
            <Button
              variant="secondary"
              size="md"
              onClick={() => void reload()}
              disabled={loading}
              aria-busy={loading}
              title={
                data.generated_at
                  ? `Last generated ${formatDate(data.generated_at)}`
                  : undefined
              }
            >
              {loading ? "Refreshing…" : "Refresh"}
            </Button>
            <Link
              href="/executions"
              className={buttonClassName({ variant: "secondary", size: "md" })}
            >
              Latest runs
            </Link>
            <Link
              href="/benchmark-studio"
              className={buttonClassName({ variant: "primary", size: "md" })}
            >
              <span aria-hidden="true">▶</span>
              <span>Run Benchmark</span>
            </Link>
          </div>
        }
      />

      {hasAttention ? (
        <section
          aria-label="Attention needed"
          className="flex flex-wrap items-center justify-between gap-gutter-md rounded-md border border-warning/40 bg-warning-container px-gutter-lg py-gutter-md"
        >
          <div className="min-w-0">
            <h2 className="font-headline text-headline-sm text-on-warning-container">
              Attention needed
            </h2>
            <p className="font-body text-body-sm text-on-warning-container">
              {attentionItems.join(" · ")}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-gutter-sm">
            {criticalFindings > 0 || openFindings > 0 ? (
              <Link
                href="/security-red-team"
                className={buttonClassName({ variant: "secondary", size: "sm" })}
              >
                Review security
              </Link>
            ) : null}
            {gateFailures > 0 ? (
              <Link
                href="/regression-gates"
                className={buttonClassName({ variant: "secondary", size: "sm" })}
              >
                Release gates
              </Link>
            ) : null}
            {pendingReviews > 0 ? (
              <Link
                href="/human-review"
                className={buttonClassName({ variant: "secondary", size: "sm" })}
              >
                Human review
              </Link>
            ) : null}
          </div>
        </section>
      ) : null}

      <section
        aria-label="Summary Metrics"
        className="grid grid-cols-2 gap-gutter-md md:grid-cols-3 sm:gap-gutter-lg xl:grid-cols-6"
      >
        <KpiCard
          label="Total Models"
          value={formatNumber(toNumber(totals.models) ?? 0)}
          note={
            (toNumber(totals.active_models) ?? 0) > 0 ? (
              <Badge variant="success">{totalMakers.modelsNote}</Badge>
            ) : (
              <Badge variant="neutral">{totalMakers.modelsNote}</Badge>
            )
          }
          title={`${formatNumber(toNumber(totals.active_models) ?? 0)} active of ${formatNumber(
            toNumber(totals.models) ?? 0,
          )} registered models`}
        />
        <KpiCard
          label="Applications Connected"
          value={formatNumber(toNumber(totals.applications) ?? 0)}
          note={totalMakers.applicationsNote}
          title={`${formatNumber(
            toNumber(totals.active_applications) ?? 0,
          )} active of ${formatNumber(
            toNumber(totals.applications) ?? 0,
          )} integrated applications`}
        />
        <KpiCard
          label="Benchmark Executions"
          value={formatNumber(toNumber(totals.executions) ?? 0)}
          note={
            (toNumber(totals.experiments) ?? 0) > 0 ? (
              <Badge variant="success">
                {formatNumber(toNumber(totals.experiments) ?? 0)} experiments
              </Badge>
            ) : (
              <Badge variant="neutral">0 experiments</Badge>
            )
          }
          title={`${formatNumber(
            toNumber(totals.running_experiments) ?? 0,
          )} running experiments`}
        />
        <KpiCard
          label="Average Quality Score"
          value={formatPercent(qualityPct)}
          note={
            kpis.outcome
              ? titleCase(String(kpis.outcome))
              : "No completed run"
          }
          valueClass={toneForPct(qualityPct)}
          title={
            kpis.experiment_name
              ? `Latest completed experiment: ${String(kpis.experiment_name)}`
              : undefined
          }
        />
        <KpiCard
          label="Pass Rate"
          value={formatPercent(passPct)}
          note={`${formatNumber(
            toNumber(totals.completed_experiments) ?? 0,
          )} completed`}
          valueClass={toneForPct(passPct)}
        />
        <KpiCard
          label="Critical Security Findings"
          value={formatNumber(criticalFindings)}
          valueClass={criticalFindings > 0 ? "text-error" : "text-on-surface"}
          note={
            criticalFindings > 0 ? (
              <Badge variant="error">Needs triage</Badge>
            ) : (
              <Badge variant="neutral">None open</Badge>
            )
          }
          title={`${formatNumber(criticalFindings)} critical/high open findings of ${formatNumber(
            openFindings,
          )} open security findings · ${formatNumber(gateFailures)} failed release gates`}
        />
      </section>

      <section
        aria-label="Quality and Execution Trends"
        className="grid grid-cols-1 gap-gutter-lg lg:grid-cols-12"
      >
        <Card className="flex h-full min-w-0 flex-col gap-gutter-md lg:col-span-7">
          <header className="flex flex-wrap items-start justify-between gap-gutter-sm">
            <div className="min-w-0">
              <h2 className="font-headline text-headline-sm text-on-surface">
                Quality Score Trend
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                {hasTrend
                  ? `Quality score across the last ${trendPoints.length} completed runs`
                  : "Quality score across recent completed benchmark runs"}
              </p>
            </div>
            <span className="shrink-0 rounded bg-primary-soft px-gutter-sm py-gutter-xs font-mono text-mono-sm text-primary tabular-nums">
              {trendAverage != null
                ? `${formatPercent(trendAverage)} avg`
                : "— avg"}
            </span>
          </header>
          {!hasTrend ? (
            <div className="flex h-[260px] items-center justify-center">
              <EmptyState
                title="No trend data yet"
                description="Run a benchmark to see quality score history."
              />
            </div>
          ) : (
            <QualityTrendChart points={trendPoints} />
          )}
        </Card>

        <Card className="flex h-full min-w-0 flex-col gap-gutter-md lg:col-span-5">
          <header className="flex flex-wrap items-start justify-between gap-gutter-sm">
            <div className="min-w-0">
              <h2 className="font-headline text-headline-sm text-on-surface">
                Pass Rate by Run
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Recent run pass rates and gate outcomes
              </p>
            </div>
            <TrendLegend />
          </header>
          {!hasPassRate ? (
            <div className="flex h-[260px] items-center justify-center">
              <EmptyState
                title="No pass-rate history"
                description="Complete a benchmark run to see outcomes."
              />
            </div>
          ) : (
            <PassRateChart points={passRatePoints} />
          )}
        </Card>
      </section>

      <section
        aria-label="Model Comparison and Quality Dimensions"
        className="grid grid-cols-1 gap-gutter-lg lg:grid-cols-12"
      >
        <ModelComparisonPanel rows={compareRows} />
        <QualityPanel
          dimensions={dimensions}
          failureCategories={failureCategories}
          failureLabel={
            typeof failureDist.experiment_name === "string"
              ? failureDist.experiment_name
              : null
          }
          totalFailures={toNumber(failureDist.total_failures) ?? 0}
        />
      </section>

      <section
        aria-label="Recent Executions and Activity"
        className="grid grid-cols-1 gap-gutter-lg lg:grid-cols-12"
      >
        <div className="flex h-full min-w-0 flex-col rounded-md border border-outline-variant bg-surface-container-lowest lg:col-span-8">
          <header className="flex shrink-0 items-center justify-between gap-gutter-sm border-b border-outline-variant px-gutter-lg py-gutter-md">
            <div className="min-w-0">
              <h2 className="font-headline text-headline-sm text-on-surface">
                Recent Executions
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                {recentExecutions.length > 0
                  ? `Latest ${recentExecutions.length} execution${recentExecutions.length === 1 ? "" : "s"}`
                  : "No executions recorded yet"}
              </p>
            </div>
            <Link
              href="/executions"
              className="shrink-0 font-label text-label-md text-primary hover:underline"
            >
              Inspect latest
            </Link>
          </header>
          {recentExecutions.length === 0 ? (
            <div className="p-gutter-lg">
              <EmptyState
                title="No executions yet"
                description="Run a benchmark to populate execution history."
              />
            </div>
          ) : (
            <div className="scrollbar-subtle max-h-[420px] w-full min-w-0 overflow-auto">
              <table className="w-full min-w-[660px] border-collapse text-left">
                <thead className="sticky top-0 z-10 bg-surface">
                  <tr className="border-b border-outline-variant">
                    <th
                      scope="col"
                      className="whitespace-nowrap px-gutter-lg py-gutter-sm font-label text-label-md text-on-surface-variant"
                    >
                      Execution
                    </th>
                    <th
                      scope="col"
                      className="whitespace-nowrap px-gutter-lg py-gutter-sm font-label text-label-md text-on-surface-variant"
                    >
                      Experiment
                    </th>
                    <th
                      scope="col"
                      className="whitespace-nowrap px-gutter-lg py-gutter-sm font-label text-label-md text-on-surface-variant"
                    >
                      Target
                    </th>
                    <th
                      scope="col"
                      className="whitespace-nowrap px-gutter-lg py-gutter-sm text-right font-label text-label-md text-on-surface-variant"
                    >
                      Latency
                    </th>
                    <th
                      scope="col"
                      className="whitespace-nowrap px-gutter-lg py-gutter-sm font-label text-label-md text-on-surface-variant"
                    >
                      Status
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline-variant">
                  {recentExecutions.map((row) => {
                    const status = String(row.status ?? "unknown");
                    const ok = status === "completed" || status === "passed";
                    const failed = status === "failed" || status === "error";
                    const executionId = String(row.id ?? "");
                    return (
                      <tr
                        key={executionId}
                        className="transition-colors duration-state-change hover:bg-surface-container-low"
                      >
                        <td className="whitespace-nowrap px-gutter-lg py-gutter-md font-mono text-mono-md text-primary tabular-nums">
                          <Link
                            href="/executions"
                            className="hover:underline"
                            title={executionId}
                          >
                            {shortId(executionId)}
                          </Link>
                        </td>
                        <td className="px-gutter-lg py-gutter-md">
                          <span
                            className="block max-w-[220px] truncate font-body text-body-md text-on-surface"
                            title={String(row.experiment_name ?? "")}
                          >
                            {row.experiment_name || "—"}
                          </span>
                        </td>
                        <td className="px-gutter-lg py-gutter-md">
                          <span
                            className="block max-w-[180px] truncate font-mono text-mono-sm text-on-surface-variant"
                            title={String(row.target_label ?? "")}
                          >
                            {row.target_label || "—"}
                          </span>
                          {row.case_label ? (
                            <span className="block max-w-[180px] truncate font-mono text-[11px] text-on-surface-variant/80">
                              {row.case_label}
                            </span>
                          ) : null}
                        </td>
                        <td className="whitespace-nowrap px-gutter-lg py-gutter-md text-right font-body text-body-md text-on-surface tabular-nums">
                          {formatMs(row.duration_ms)}
                        </td>
                        <td className="whitespace-nowrap px-gutter-lg py-gutter-md">
                          <Badge
                            variant={ok ? "success" : failed ? "error" : "warning"}
                            dot
                          >
                            {titleCase(status)}
                          </Badge>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <Card
          className="flex h-full min-w-0 flex-col lg:col-span-4"
          padding="none"
        >
          <header className="flex shrink-0 items-center justify-between gap-gutter-sm border-b border-outline-variant px-gutter-lg py-gutter-md">
            <div className="min-w-0">
              <h2 className="font-headline text-headline-sm text-on-surface">
                Recent Activity
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Workspace audit events
              </p>
            </div>
            {can("settings:read") ? (
              <Link
                href="/settings"
                className="shrink-0 font-label text-label-md text-primary hover:underline"
              >
                Audit log
              </Link>
            ) : null}
          </header>
          <ul className="scrollbar-subtle max-h-[420px] flex-1 divide-y divide-outline-variant overflow-y-auto">
            {recentActivity.length === 0 ? (
              <li className="px-gutter-lg py-gutter-md font-body text-body-sm text-on-surface-variant">
                No activity recorded yet.
              </li>
            ) : (
              recentActivity.map((item, index) => {
                const action = String(item.action ?? "");
                const tone =
                  action.includes("fail") || action.includes("error")
                    ? "bg-error"
                    : action.includes("pass") || action.includes("complet")
                      ? "bg-success"
                      : action.includes("warn")
                        ? "bg-warning"
                        : "bg-primary";
                return (
                  <li
                    key={String(item.id ?? index)}
                    className="flex min-w-0 items-start gap-gutter-sm px-gutter-lg py-gutter-md"
                  >
                    <span
                      className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${tone}`}
                      aria-hidden="true"
                    />
                    <div className="min-w-0 flex-1">
                      <p className="break-words font-body text-body-md text-on-surface">
                        {item.detail || item.action}
                      </p>
                      <p className="mt-gutter-xs flex flex-wrap gap-x-gutter-sm font-body text-body-sm text-on-surface-variant">
                        <span className="tabular-nums">
                          {formatDate(item.created_at)}
                        </span>
                        {item.actor ? <span>{String(item.actor)}</span> : null}
                      </p>
                    </div>
                  </li>
                );
              })
            )}
          </ul>
        </Card>
      </section>
    </>
  );
}
