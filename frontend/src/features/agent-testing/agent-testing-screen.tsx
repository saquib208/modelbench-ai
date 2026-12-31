"use client";

import { useState } from "react";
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
  PageHeader,
  ScrollRegion,
} from "@/components/ui";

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

export function AgentTestingScreen() {
  const { data, error, loading, reload } = useApi(() => api.analytics.agents(), []);
  const [selectedTrace, setSelectedTrace] = useState<any | null>(null);

  if (loading) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">
        Loading agent analytics…
      </div>
    );
  }
  if (error || !data) {
    return (
      <ErrorState
        title="Could not load agent analytics"
        description={error ?? "Agent analytics unavailable"}
        action={<Button onClick={() => void reload()}>Retry</Button>}
      />
    );
  }

  const s = (data.summary ?? {}) as Record<string, any>;
  const byTarget = (Array.isArray(data.by_target) ? data.by_target : []) as any[];
  const traces = (Array.isArray(data.traces) ? data.traces : []) as any[];
  const failures = (Array.isArray(data.failures) ? data.failures : []) as any[];
  const applications = (Array.isArray(data.applications) ? data.applications : []) as any[];
  const workflowRuns = (Array.isArray(data.workflow_runs) ? data.workflow_runs : []) as any[];
  const hasAgentData =
    Number(s.executions_total ?? 0) > 0 ||
    Number(s.tool_call_evaluations ?? 0) > 0 ||
    traces.length > 0 ||
    byTarget.length > 0;

  return (
    <>
      <PageHeader
        title="Agent Testing"
        description="Evaluate multi-step agent workflows, tool invocations, argument correctness, and retry recovery."
        actions={
          <Button variant="secondary" onClick={() => void reload()}>
            Refresh
          </Button>
        }
      />

      <div className="grid grid-cols-2 gap-gutter-sm sm:gap-gutter-md xl:grid-cols-4">
        <Kpi
          label="Tool call score"
          value={s.tool_call_score == null ? "—" : formatPct(s.tool_call_score)}
          note={`${formatNumber(s.tool_call_evaluations ?? 0)} tool-call evaluations`}
        />
        <Kpi
          label="Tool call pass rate"
          value={s.tool_call_pass_rate == null ? "—" : formatPct(s.tool_call_pass_rate)}
          note={`${formatNumber(s.tool_calls_observed ?? 0)} tool calls observed`}
        />
        <Kpi
          label="Completed executions"
          value={formatNumber(s.completed_executions ?? 0)}
          note={`${formatNumber(s.executions_total ?? 0)} total executions`}
        />
        <Kpi
          label="Agent evaluations"
          value={formatNumber(s.agent_evaluations ?? 0)}
          note={`${formatNumber(s.executions_with_tool_calls ?? 0)} executions with tool calls`}
        />
        <Kpi
          label="Avg latency"
          value={formatMs(s.avg_latency_ms)}
          note={`P95 ${formatMs(s.p95_latency_ms)}`}
        />
        <Kpi
          label="Total tokens"
          value={formatNumber(s.total_tokens ?? 0)}
          note={`Estimated cost ${
            s.estimated_cost_usd == null ? "—" : formatUsd(s.estimated_cost_usd, 4)
          }`}
        />
        <Kpi
          label="Policy compliance"
          value={s.policy_compliance_rate == null ? "—" : formatPct(s.policy_compliance_rate)}
          note={`${formatNumber(s.safety_evaluations ?? 0)} safety evaluations`}
        />
        <Kpi
          label="Retries"
          value={formatNumber(s.retry_attempts ?? 0)}
          note={`${formatNumber(s.repeated_tool_call_executions ?? 0)} executions with repeated calls`}
        />
      </div>

      {!hasAgentData ? (
        <Card>
          <EmptyState
            title="No agent executions yet"
            description="Connect an application or run an agent-focused suite to capture tool calls, steps, and trace evidence."
          />
        </Card>
      ) : null}

      <div className="grid grid-cols-1 gap-gutter-lg xl:grid-cols-[minmax(0,1fr)_360px]">
        <div className="flex min-w-0 flex-col gap-gutter-lg">
          <Card padding="none" className="overflow-hidden">
            <div className="border-b border-outline-variant px-gutter-md py-gutter-md">
              <h2 className="font-headline text-headline-sm">Agent traces</h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Application and tool-calling executions with step and evaluation detail.
              </p>
            </div>
            {traces.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  compact
                  title="No traces captured"
                  description="Run an application experiment or include tool calls in responses to populate traces."
                />
              </div>
            ) : (
              <ScrollRegion
                label="Agent traces"
                axis="both"
                stickyHeader
                className="max-h-[clamp(20rem,calc(100vh-24rem),34rem)]"
              >
                <table className="w-full min-w-[860px] text-left">
                  <caption className="sr-only">Agent traces</caption>
                  <thead>
                    <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                      <th scope="col" className="px-gutter-md py-gutter-sm">Target / case</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Status</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Steps</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Tool calls</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Evaluations</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Latency</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Cost</th>
                    </tr>
                  </thead>
                  <tbody>
                    {traces.map((trace) => (
                      <tr
                        key={trace.execution_id}
                        className="border-b border-outline-variant/60 align-top font-body text-body-sm"
                      >
                        <td className="px-gutter-md py-gutter-md">
                          <button
                            type="button"
                            onClick={() => setSelectedTrace(trace)}
                            aria-pressed={selectedTrace?.execution_id === trace.execution_id}
                            className="text-left font-label text-label-md text-on-surface underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                          >
                            {trace.case_label || "—"}
                          </button>
                          <div className="text-on-surface-variant">
                            {trace.target_label || "—"} · {trace.experiment_name || "—"}
                          </div>
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          <Badge
                            variant={
                              trace.status === "completed"
                                ? "success"
                                : trace.status === "error"
                                  ? "error"
                                  : "warning"
                            }
                          >
                            {titleCase(String(trace.status ?? "unknown"))}
                          </Badge>
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {formatNumber((trace.steps ?? []).length)}
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {formatNumber((trace.tool_calls ?? []).length)}
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          <div className="flex flex-wrap gap-gutter-xs">
                            {(trace.evaluations ?? []).map((ev: any) => (
                              <Badge key={ev.id} variant={ev.passed ? "success" : "error"}>
                                {ev.evaluator_name} {formatPct(ev.score)}
                              </Badge>
                            ))}
                            {(trace.evaluations ?? []).length === 0 ? (
                              <span className="text-on-surface-variant">—</span>
                            ) : null}
                          </div>
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {formatMs(trace.duration_ms)}
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {trace.estimated_cost_usd == null
                            ? "—"
                            : formatUsd(trace.estimated_cost_usd, 6)}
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
              <h2 className="font-headline text-headline-sm">Failing agent evaluations</h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Lowest-scoring tool-call, policy, and workflow judgments.
              </p>
            </div>
            {failures.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  compact
                  title="No failing agent evaluations"
                  description="Failures appear here once agent evaluators score responses below threshold."
                />
              </div>
            ) : (
              <ScrollRegion
                label="Failing agent evaluations"
                axis="both"
                stickyHeader
                className="max-h-[20rem]"
              >
                <table className="w-full min-w-[760px] text-left">
                  <caption className="sr-only">Failing agent evaluations</caption>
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
                    {failures.map((row) => (
                      <tr
                        key={row.evaluation_id}
                        className="border-b border-outline-variant/60 align-top font-body text-body-sm"
                      >
                        <td className="px-gutter-md py-gutter-md">
                          <div className="font-mono text-mono-sm">{row.case_label ?? "—"}</div>
                          <div className="text-on-surface-variant">{row.experiment_name ?? "—"}</div>
                        </td>
                        <td className="px-gutter-md py-gutter-md">{row.target_label ?? "—"}</td>
                        <td className="px-gutter-md py-gutter-md">{row.evaluator_name}</td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm text-error">
                          {formatPct(row.score)}
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {formatPct(row.threshold)}
                        </td>
                        <td className="max-w-md px-gutter-md py-gutter-md text-on-surface-variant">
                          {row.rationale || "No rationale recorded."}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </ScrollRegion>
            )}
          </Card>
        </div>

        <aside className="flex flex-col gap-gutter-lg">
          {selectedTrace ? (
            <Card>
              <div className="flex items-start justify-between gap-gutter-sm">
                <h2 className="font-headline text-headline-sm">Trace inspector</h2>
                <Button size="sm" variant="ghost" onClick={() => setSelectedTrace(null)}>
                  Close
                </Button>
              </div>
              <div className="mt-gutter-md flex flex-col gap-gutter-sm font-body text-body-sm">
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Output
                  </p>
                  <pre className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap rounded border border-outline-variant bg-surface-container-lowest p-gutter-sm font-mono text-mono-sm">
                    {selectedTrace.output || "No output recorded."}
                  </pre>
                </div>
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Steps / tool calls
                  </p>
                  {(selectedTrace.steps ?? []).length === 0 ? (
                    <p className="text-on-surface-variant">No tool calls recorded.</p>
                  ) : (
                    <ol className="mt-1 flex list-decimal flex-col gap-gutter-xs pl-5">
                      {(selectedTrace.steps ?? []).map((step: any) => (
                        <li key={step.index}>
                          <span className="font-label text-label-md">
                            {step.name || `Step ${step.index}`}
                          </span>
                          <pre className="mt-1 whitespace-pre-wrap break-all rounded border border-outline-variant bg-surface-container-lowest p-2 font-mono text-mono-sm">
                            {typeof step.arguments === "string"
                              ? step.arguments
                              : JSON.stringify(step.arguments ?? {}, null, 2)}
                          </pre>
                        </li>
                      ))}
                    </ol>
                  )}
                </div>
                {selectedTrace.error ? (
                  <p
                    role="alert"
                    className="rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-sm text-on-error-container"
                  >
                    {selectedTrace.error.message || JSON.stringify(selectedTrace.error)}
                  </p>
                ) : null}
              </div>
            </Card>
          ) : null}

          <Card padding="none" className="overflow-hidden">
            <div className="border-b border-outline-variant px-gutter-md py-gutter-md">
              <h2 className="font-headline text-headline-sm">Targets</h2>
            </div>
            {byTarget.length === 0 ? (
              <div className="p-gutter-md">
                <p className="font-body text-body-sm text-on-surface-variant">
                  No agent target results yet.
                </p>
              </div>
            ) : (
              <ScrollRegion
                label="Agent target results"
                axis="both"
                stickyHeader
                className="max-h-[16rem]"
              >
                <table className="w-full min-w-[300px] text-left">
                  <thead>
                    <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                      <th scope="col" className="px-gutter-md py-gutter-sm">Target</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Exec</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Calls</th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">Tool score</th>
                    </tr>
                  </thead>
                  <tbody>
                    {byTarget.map((row) => (
                      <tr
                        key={row.target_label}
                        className="border-b border-outline-variant/60 font-body text-body-sm"
                      >
                        <td className="px-gutter-md py-gutter-md">
                          <div className="font-label text-label-md">{row.target_label}</div>
                          <div className="text-on-surface-variant">
                            {titleCase(String(row.target_type ?? "model"))}
                            {row.framework ? ` · ${row.framework}` : ""}
                          </div>
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {formatNumber(row.executions ?? 0)}
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {formatNumber(row.tool_calls ?? 0)}
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {row.tool_call_score == null ? "—" : formatPct(row.tool_call_score)}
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
              <h2 className="font-headline text-headline-sm">Applications</h2>
            </div>
            {applications.length === 0 ? (
              <div className="p-gutter-md">
                <p className="font-body text-body-sm text-on-surface-variant">
                  No applications registered yet.
                </p>
              </div>
            ) : (
              <ul className="divide-y divide-outline-variant">
                {applications.map((app) => (
                  <li key={app.id} className="flex flex-col gap-1 p-gutter-md font-body text-body-sm">
                    <div className="flex items-center justify-between gap-gutter-sm">
                      <span className="font-label text-label-md">{app.name}</span>
                      <Badge
                        variant={
                          app.status === "connected" || app.status === "healthy"
                            ? "success"
                            : app.status === "error"
                              ? "error"
                              : "neutral"
                        }
                      >
                        {titleCase(String(app.status ?? "unknown"))}
                      </Badge>
                    </div>
                    <span className="text-on-surface-variant">
                      {app.framework || titleCase(String(app.integration_type ?? "rest"))} ·{" "}
                      {formatNumber(app.executions ?? 0)} exec ·{" "}
                      {formatNumber(app.tool_calls ?? 0)} tool calls
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card padding="none" className="overflow-hidden">
            <div className="border-b border-outline-variant px-gutter-md py-gutter-md">
              <h2 className="font-headline text-headline-sm">Workflow runs</h2>
            </div>
            {workflowRuns.length === 0 ? (
              <div className="p-gutter-md">
                <p className="font-body text-body-sm text-on-surface-variant">
                  No benchmark workflow runs recorded.
                </p>
              </div>
            ) : (
              <ul className="divide-y divide-outline-variant">
                {workflowRuns.slice(0, 6).map((run) => (
                  <li key={run.id} className="flex flex-col gap-1 p-gutter-md font-body text-body-sm">
                    <div className="flex items-center justify-between gap-gutter-sm">
                      <span className="font-label text-label-md">
                        {run.experiment_name || run.experiment_id.slice(0, 8)}
                      </span>
                      <Badge
                        variant={
                          run.status === "completed"
                            ? "success"
                            : run.status === "failed"
                              ? "error"
                              : "warning"
                        }
                      >
                        {titleCase(String(run.status ?? "unknown"))}
                      </Badge>
                    </div>
                    <span className="text-on-surface-variant">
                      {formatDate(run.started_at)} · {formatNumber((run.nodes ?? []).length)} node events
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </aside>
      </div>
    </>
  );
}
