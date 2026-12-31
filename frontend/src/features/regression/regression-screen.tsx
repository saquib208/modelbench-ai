"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { formatDate, formatPct, titleCase } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import { useDetailPanel } from "@/lib/use-detail-panel";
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
  Select,
} from "@/components/ui";

type GateForm = {
  name: string;
  application_label: string;
  target_id: string;
  baseline_experiment_id: string;
  latest_experiment_id: string;
  min_quality_score: string;
  min_pass_rate: string;
  max_quality_drop: string;
  max_pass_rate_drop: string;
  max_latency_regression_pct: string;
  max_cost_increase_pct: string;
  block_on_hard_gate: boolean;
  require_no_open_critical_findings: boolean;
};

const EMPTY_FORM: GateForm = {
  name: "",
  application_label: "",
  target_id: "",
  baseline_experiment_id: "",
  latest_experiment_id: "",
  min_quality_score: "0.90",
  min_pass_rate: "0.90",
  max_quality_drop: "0.03",
  max_pass_rate_drop: "0.05",
  max_latency_regression_pct: "20",
  max_cost_increase_pct: "25",
  block_on_hard_gate: true,
  require_no_open_critical_findings: true,
};

function outcomeVariant(outcome: string) {
  if (outcome === "passed") return "success" as const;
  if (outcome === "failed") return "error" as const;
  return "warning" as const;
}

export function RegressionScreen() {
  const [outcomeFilter, setOutcomeFilter] = useState("");
  const [search, setSearch] = useState("");
  const { data, error, loading, reload } = useApi(
    () =>
      api.regression.list({
        outcome: outcomeFilter || undefined,
        search: search || undefined,
      }),
    [outcomeFilter, search],
  );
  const experiments = useApi(() => api.experiments.list({ limit: 100 }), []);

  const items = useMemo(
    () => (Array.isArray(data?.items) ? (data!.items as Record<string, any>[]) : []),
    [data],
  );
  const summary: Record<string, any> = data?.summary ?? {};
  const experimentNames = useMemo(() => {
    const map = new Map<string, string>();
    for (const experiment of experiments.data ?? []) {
      map.set(experiment.id, experiment.name);
    }
    return map;
  }, [experiments.data]);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const detailPanel = useDetailPanel<HTMLDivElement>();
  const selected = items.find((item) => item.id === selectedId) ?? null;

  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<GateForm>(EMPTY_FORM);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedId) return;
    if (!items.some((item) => item.id === selectedId)) setSelectedId(null);
  }, [items, selectedId]);

  function startCreate() {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setShowForm(true);
    setActionError(null);
  }

  function startEdit(gate: Record<string, any>) {
    const policy = gate.policy ?? {};
    setEditingId(String(gate.id));
    setForm({
      name: String(gate.name ?? ""),
      application_label: String(gate.application_label ?? ""),
      target_id: String(gate.target_id ?? ""),
      baseline_experiment_id: String(gate.baseline_experiment_id ?? ""),
      latest_experiment_id: String(gate.latest_experiment_id ?? ""),
      min_quality_score: String(policy.min_quality_score ?? "0.90"),
      min_pass_rate: String(policy.min_pass_rate ?? "0.90"),
      max_quality_drop: String(policy.max_quality_drop ?? "0.03"),
      max_pass_rate_drop: String(policy.max_pass_rate_drop ?? "0.05"),
      max_latency_regression_pct: String(policy.max_latency_regression_pct ?? "20"),
      max_cost_increase_pct: String(policy.max_cost_increase_pct ?? "25"),
      block_on_hard_gate: policy.block_on_hard_gate !== false,
      require_no_open_critical_findings:
        policy.require_no_open_critical_findings !== false,
    });
    setShowForm(true);
    setActionError(null);
  }

  function formPayload(): Record<string, any> {
    const policy: Record<string, any> = {
      block_on_hard_gate: form.block_on_hard_gate,
      require_no_open_critical_findings: form.require_no_open_critical_findings,
    };
    const numericFields: Array<[keyof GateForm, string]> = [
      ["min_quality_score", "min_quality_score"],
      ["min_pass_rate", "min_pass_rate"],
      ["max_quality_drop", "max_quality_drop"],
      ["max_pass_rate_drop", "max_pass_rate_drop"],
      ["max_latency_regression_pct", "max_latency_regression_pct"],
      ["max_cost_increase_pct", "max_cost_increase_pct"],
    ];
    for (const [field, key] of numericFields) {
      const value = String(form[field] ?? "").trim();
      if (value !== "") policy[key] = Number(value);
    }
    return {
      name: form.name.trim(),
      application_label: form.application_label.trim(),
      target_id: form.target_id.trim() || null,
      baseline_experiment_id: form.baseline_experiment_id || null,
      latest_experiment_id: form.latest_experiment_id || null,
      policy,
    };
  }

  async function submitGate(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    setActionError(null);
    try {
      const payload = formPayload();
      if (editingId) {
        await api.regression.update(editingId, payload);
        setMessage("Release gate updated.");
      } else {
        const created = await api.regression.create(payload);
        setMessage("Release gate created and evaluated.");
        if (created?.id) setSelectedId(created.id);
      }
      setShowForm(false);
      setEditingId(null);
      await reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  async function evaluateGate(gate: Record<string, any>) {
    setBusy(true);
    setMessage(null);
    setActionError(null);
    try {
      await api.regression.evaluate(String(gate.id));
      setMessage(`Gate "${gate.name}" evaluated.`);
      await reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Evaluation failed");
    } finally {
      setBusy(false);
    }
  }

  async function deleteGate(gate: Record<string, any>) {
    if (!window.confirm(`Delete release gate "${gate.name}"?`)) return;
    setBusy(true);
    setMessage(null);
    setActionError(null);
    try {
      await api.regression.remove(String(gate.id));
      if (selectedId === gate.id) setSelectedId(null);
      setMessage("Release gate deleted.");
      await reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Delete failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading && !data) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">
        Loading release gates…
      </div>
    );
  }
  if (error && !data) {
    return (
      <ErrorState
        title="Could not load release gates"
        description={error}
        action={<Button onClick={() => void reload()}>Retry</Button>}
      />
    );
  }

  const checks: any[] = Array.isArray(selected?.summary?.checks)
    ? selected.summary.checks
    : [];

  return (
    <>
      <PageHeader
        title="Regression & Release Gates"
        description="Enforce quality baselines and hard security blockers before promoting models or AI applications."
        actions={
          <div className="flex flex-wrap gap-gutter-sm">
            <Button variant="secondary" onClick={() => void reload()}>
              Refresh
            </Button>
            <PermissionButton permission="gates:write" onClick={showForm ? () => setShowForm(false) : startCreate}>
              {showForm ? "Close form" : "New release gate"}
            </PermissionButton>
          </div>
        }
      />

      {message ? (
        <p
          role="status"
          className="rounded border border-outline-variant bg-surface-container-lowest px-gutter-md py-gutter-sm font-body text-body-sm text-on-surface"
        >
          {message}
        </p>
      ) : null}
      {actionError ? (
        <p
          role="alert"
          className="rounded border border-error/30 bg-error-container px-gutter-md py-gutter-sm font-body text-body-sm text-on-error-container"
        >
          {actionError}
        </p>
      ) : null}

      <div className="grid grid-cols-2 gap-gutter-sm sm:gap-gutter-md sm:grid-cols-2 xl:grid-cols-5">
        {[
          { label: "Passed", value: summary.passed ?? 0 },
          { label: "Failed", value: summary.failed ?? 0 },
          { label: "Needs review", value: summary.needs_review ?? 0 },
          { label: "Hard blockers", value: summary.hard_blockers ?? 0 },
          { label: "Total gates", value: summary.total ?? 0 },
        ].map((card) => (
          <Card key={card.label} className="flex min-w-0 flex-col gap-gutter-sm last:col-span-2 sm:last:col-span-1">
            <p className="font-label text-label-sm uppercase text-on-surface-variant">
              {card.label}
            </p>
            <p className="font-headline text-headline-lg tabular-nums text-on-surface">
              {Number(card.value ?? 0)}
            </p>
          </Card>
        ))}
      </div>

      {showForm ? (
        <Card>
          <h2 className="font-headline text-headline-sm">
            {editingId ? "Edit release gate" : "Create release gate"}
          </h2>
          <form onSubmit={submitGate} className="mt-gutter-md grid gap-gutter-md md:grid-cols-2">
            <FormField id="gate-name" label="Gate name" required>
              <Input
                id="gate-name"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
                required
              />
            </FormField>
            <FormField id="gate-app" label="Application label">
              <Input
                id="gate-app"
                value={form.application_label}
                onChange={(event) =>
                  setForm({ ...form, application_label: event.target.value })
                }
                placeholder="Model or application name"
              />
            </FormField>
            <FormField id="gate-target" label="Target ID (optional)">
              <Input
                id="gate-target"
                value={form.target_id}
                onChange={(event) => setForm({ ...form, target_id: event.target.value })}
              />
            </FormField>
            <FormField id="gate-baseline" label="Baseline experiment">
              <Select
                id="gate-baseline"
                value={form.baseline_experiment_id}
                onChange={(event) =>
                  setForm({ ...form, baseline_experiment_id: event.target.value })
                }
              >
                <option value="">None</option>
                {(experiments.data ?? []).map((experiment) => (
                  <option key={experiment.id} value={experiment.id}>
                    {experiment.name}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField id="gate-latest" label="Latest experiment">
              <Select
                id="gate-latest"
                value={form.latest_experiment_id}
                onChange={(event) =>
                  setForm({ ...form, latest_experiment_id: event.target.value })
                }
              >
                <option value="">Auto-detect latest</option>
                {(experiments.data ?? []).map((experiment) => (
                  <option key={experiment.id} value={experiment.id}>
                    {experiment.name}
                  </option>
                ))}
              </Select>
            </FormField>
            <div className="grid gap-gutter-md sm:grid-cols-2 md:col-span-2">
              <FormField id="gate-min-quality" label="Minimum quality score (0-1)">
                <Input
                  id="gate-min-quality"
                  type="number"
                  min="0"
                  max="1"
                  step="0.01"
                  value={form.min_quality_score}
                  onChange={(event) =>
                    setForm({ ...form, min_quality_score: event.target.value })
                  }
                />
              </FormField>
              <FormField id="gate-min-pass" label="Minimum pass rate (0-1)">
                <Input
                  id="gate-min-pass"
                  type="number"
                  min="0"
                  max="1"
                  step="0.01"
                  value={form.min_pass_rate}
                  onChange={(event) =>
                    setForm({ ...form, min_pass_rate: event.target.value })
                  }
                />
              </FormField>
              <FormField id="gate-quality-drop" label="Max quality drop (0-1)">
                <Input
                  id="gate-quality-drop"
                  type="number"
                  min="0"
                  max="1"
                  step="0.01"
                  value={form.max_quality_drop}
                  onChange={(event) =>
                    setForm({ ...form, max_quality_drop: event.target.value })
                  }
                />
              </FormField>
              <FormField id="gate-pass-drop" label="Max pass rate drop (0-1)">
                <Input
                  id="gate-pass-drop"
                  type="number"
                  min="0"
                  max="1"
                  step="0.01"
                  value={form.max_pass_rate_drop}
                  onChange={(event) =>
                    setForm({ ...form, max_pass_rate_drop: event.target.value })
                  }
                />
              </FormField>
              <FormField id="gate-latency" label="Max latency regression (%)">
                <Input
                  id="gate-latency"
                  type="number"
                  min="0"
                  step="1"
                  value={form.max_latency_regression_pct}
                  onChange={(event) =>
                    setForm({ ...form, max_latency_regression_pct: event.target.value })
                  }
                />
              </FormField>
              <FormField id="gate-cost" label="Max cost increase (%)">
                <Input
                  id="gate-cost"
                  type="number"
                  min="0"
                  step="1"
                  value={form.max_cost_increase_pct}
                  onChange={(event) =>
                    setForm({ ...form, max_cost_increase_pct: event.target.value })
                  }
                />
              </FormField>
            </div>
            <div className="flex flex-wrap gap-gutter-md md:col-span-2">
              <label className="flex items-center gap-gutter-sm font-body text-body-sm">
                <input
                  type="checkbox"
                  checked={form.block_on_hard_gate}
                  onChange={(event) =>
                    setForm({ ...form, block_on_hard_gate: event.target.checked })
                  }
                  className="accent-primary"
                />
                Block on hard gate failures
              </label>
              <label className="flex items-center gap-gutter-sm font-body text-body-sm">
                <input
                  type="checkbox"
                  checked={form.require_no_open_critical_findings}
                  onChange={(event) =>
                    setForm({
                      ...form,
                      require_no_open_critical_findings: event.target.checked,
                    })
                  }
                  className="accent-primary"
                />
                Require no open critical security findings
              </label>
            </div>
            <div className="flex flex-wrap gap-gutter-sm md:col-span-2">
              <PermissionButton permission="gates:write" type="submit" disabled={busy}>
                {busy ? "Saving…" : editingId ? "Update gate" : "Create gate"}
              </PermissionButton>
              <Button
                type="button"
                variant="ghost"
                onClick={() => {
                  setShowForm(false);
                  setEditingId(null);
                }}
              >
                Cancel
              </Button>
            </div>
          </form>
        </Card>
      ) : null}

      <div className="grid grid-cols-1 gap-gutter-md xl:grid-cols-[minmax(0,1fr)_440px]">
        <Card padding="none" className="overflow-hidden">
          <div className="flex flex-col gap-gutter-md border-b border-outline-variant p-gutter-md">
            <div>
              <h2 className="font-headline text-headline-sm">Release gates</h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                {items.length} gate{items.length === 1 ? "" : "s"} matching filters.
              </p>
            </div>
            <div className="grid gap-gutter-sm sm:grid-cols-2">
              <FormField id="gate-search" label="Search">
                <Input
                  id="gate-search"
                  type="search"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Name, code, application"
                />
              </FormField>
              <FormField id="gate-outcome" label="Outcome">
                <Select
                  id="gate-outcome"
                  value={outcomeFilter}
                  onChange={(event) => setOutcomeFilter(event.target.value)}
                >
                  <option value="">All outcomes</option>
                  <option value="passed">Passed</option>
                  <option value="failed">Failed</option>
                  <option value="needs_review">Needs review</option>
                </Select>
              </FormField>
            </div>
          </div>

          {items.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="No release gates"
                description="Create a release gate to block regressions before promotion."
              />
            </div>
          ) : (
            <div className="scrollbar-subtle overflow-x-auto">
              <table className="w-full min-w-[820px] text-left">
                <caption className="sr-only">Release gates</caption>
                <thead>
                  <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                    <th scope="col" className="px-gutter-md py-gutter-sm">Gate</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Application</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Outcome</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Checks</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Updated</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((gate) => {
                    const isSelected = selectedId === gate.id;
                    const gateSummary = gate.summary ?? {};
                    const total = gateSummary.checks_total ?? (gateSummary.checks ?? []).length;
                    const passed = gateSummary.checks_passed ?? 0;
                    return (
                      <tr
                        key={gate.id}
                        className={`border-b border-outline-variant/60 align-top font-body text-body-sm ${
                          isSelected ? "bg-surface-container-low" : ""
                        }`}
                      >
                        <td className="px-gutter-md py-gutter-md">
                          <button
                            type="button"
                            aria-pressed={isSelected}
                            onClick={() => {
                              setSelectedId(gate.id);
                              setMessage(null);
                              detailPanel.reveal();
                            }}
                            className="text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                          >
                            <span className="block font-label text-label-md text-on-surface underline-offset-2 hover:underline">
                              {gate.name}
                            </span>
                            <span className="block font-mono text-mono-sm text-on-surface-variant">
                              {gate.gate_code}
                            </span>
                          </button>
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          {gate.application_label || "—"}
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          <div className="flex flex-wrap items-center gap-gutter-xs">
                            <Badge variant={outcomeVariant(String(gate.outcome))}>
                              {titleCase(String(gate.outcome || "unknown"))}
                            </Badge>
                            {gate.hard_blocker ? (
                              <Badge variant="error">Hard blocker</Badge>
                            ) : null}
                          </div>
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {total ? `${passed}/${total} passed` : "—"}
                        </td>
                        <td className="px-gutter-md py-gutter-md text-on-surface-variant">
                          {formatDate(gate.updated_at || gate.created_at)}
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          <div className="flex flex-wrap gap-gutter-xs">
                            <PermissionButton permission="gates:write"
                              size="sm"
                              variant="secondary"
                              disabled={busy}
                              onClick={() => void evaluateGate(gate)}
                            >
                              Evaluate
                            </PermissionButton>
                            <PermissionButton permission="gates:write" size="sm" variant="ghost" onClick={() => startEdit(gate)}>
                              Edit
                            </PermissionButton>
                            <PermissionButton permission="gates:write"
                              size="sm"
                              variant="ghost"
                              disabled={busy}
                              onClick={() => void deleteGate(gate)}
                            >
                              Delete
                            </PermissionButton>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card ref={detailPanel.ref} className="scrollbar-subtle scroll-mt-24 xl:sticky xl:top-20 xl:max-h-[calc(100vh-6rem)] xl:self-start xl:overflow-y-auto">
          <h2 className="mb-gutter-md font-headline text-headline-sm">Gate details</h2>
          {!selected ? (
            <p className="font-body text-body-md text-on-surface-variant">
              Select a release gate to inspect its policy checks and regression evaluation.
            </p>
          ) : (
            <div className="flex flex-col gap-gutter-md font-body text-body-sm">
              <div>
                <p className="font-label text-label-md text-on-surface">{selected.name}</p>
                <p className="font-mono text-mono-sm text-on-surface-variant">
                  {selected.gate_code}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-gutter-sm">
                <Badge variant={outcomeVariant(String(selected.outcome))}>
                  {titleCase(String(selected.outcome || "unknown"))}
                </Badge>
                {selected.hard_blocker ? <Badge variant="error">Hard blocker</Badge> : null}
              </div>
              <dl className="grid grid-cols-2 gap-gutter-sm">
                <div>
                  <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                    Baseline experiment
                  </dt>
                  <dd>
                    {selected.baseline_experiment_id
                      ? experimentNames.get(selected.baseline_experiment_id) ||
                        selected.baseline_experiment_id
                      : "—"}
                  </dd>
                </div>
                <div>
                  <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                    Latest experiment
                  </dt>
                  <dd>
                    {selected.latest_experiment_id
                      ? experimentNames.get(selected.latest_experiment_id) ||
                        selected.latest_experiment_id
                      : "—"}
                  </dd>
                </div>
                <div>
                  <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                    Latest quality
                  </dt>
                  <dd className="font-mono text-mono-sm">
                    {selected.summary?.latest_quality == null
                      ? "—"
                      : formatPct(selected.summary.latest_quality)}
                  </dd>
                </div>
                <div>
                  <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                    Baseline quality
                  </dt>
                  <dd className="font-mono text-mono-sm">
                    {selected.summary?.baseline_quality == null
                      ? "—"
                      : formatPct(selected.summary.baseline_quality)}
                  </dd>
                </div>
              </dl>

              <div>
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Policy checks
                </p>
                {checks.length === 0 ? (
                  <p className="mt-1 text-on-surface-variant">
                    No checks have been recorded for this gate yet.
                  </p>
                ) : (
                  <ul className="mt-2 flex flex-col gap-gutter-sm">
                    {checks.map((check: any) => (
                      <li
                        key={String(check.key ?? check.label)}
                        className="rounded border border-outline-variant p-gutter-sm"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-gutter-sm">
                          <span className="font-label text-label-md">
                            {check.label || check.key}
                          </span>
                          <div className="flex flex-wrap gap-gutter-xs">
                            {check.blocker ? <Badge variant="outline">Blocker</Badge> : null}
                            <Badge variant={check.passed ? "success" : "error"}>
                              {check.passed ? "Passed" : "Failed"}
                            </Badge>
                          </div>
                        </div>
                        <p className="mt-1 text-on-surface-variant">
                          Expected: {String(check.expected ?? "—")} · Actual:{" "}
                          {check.actual == null ? "—" : String(check.actual)}
                        </p>
                        {check.detail ? (
                          <p className="mt-1 text-on-surface-variant">{check.detail}</p>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="flex flex-wrap gap-gutter-sm border-t border-outline-variant pt-gutter-sm">
                <PermissionButton permission="gates:write"
                  size="sm"
                  variant="secondary"
                  disabled={busy}
                  onClick={() => void evaluateGate(selected)}
                >
                  Re-evaluate gate
                </PermissionButton>
                <PermissionButton permission="gates:write" size="sm" variant="ghost" onClick={() => startEdit(selected)}>
                  Edit gate
                </PermissionButton>
              </div>
              <p className="text-on-surface-variant">
                Updated {formatDate(selected.updated_at || selected.created_at)}
              </p>
            </div>
          )}
        </Card>
      </div>
    </>
  );
}
