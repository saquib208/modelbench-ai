"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import {
  formatDate,
  formatMs,
  formatNumber,
  formatPct,
  titleCase,
} from "@/lib/format";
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
  Textarea,
} from "@/components/ui";

const INTEGRATION_TYPES = [
  "rest",
  "openai_compatible",
  "fastapi",
  "langserve",
  "langchain",
  "generic_rest",
];

type ApplicationForm = {
  name: string;
  description: string;
  integration_type: string;
  framework: string;
  framework_version: string;
  base_url: string;
  auth_type: string;
  credential_env_var: string;
  health_check_path: string;
  probe_interval: string;
  mapping: string;
  options: string;
  active: boolean;
};

const EMPTY_FORM: ApplicationForm = {
  name: "",
  description: "",
  integration_type: "rest",
  framework: "",
  framework_version: "",
  base_url: "",
  auth_type: "none",
  credential_env_var: "",
  health_check_path: "/health",
  probe_interval: "Every 60s",
  mapping: JSON.stringify({ response_path: "answer" }, null, 2),
  options: "{}",
  active: true,
};

function parseJsonObject(raw: string, label: string): Record<string, any> {
  const trimmed = raw.trim();
  if (!trimmed) return {};
  let parsed: unknown;
  try {
    parsed = JSON.parse(trimmed);
  } catch {
    throw new Error(`${label} must be valid JSON.`);
  }
  if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error(`${label} must be a JSON object.`);
  }
  return parsed as Record<string, any>;
}

function statusVariant(status: string) {
  if (status === "healthy" || status === "connected") return "success" as const;
  if (status === "error" || status === "unhealthy") return "error" as const;
  if (status === "degraded") return "warning" as const;
  return "neutral" as const;
}

export function ApplicationsScreen() {
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const { data, error, loading, reload } = useApi(
    () =>
      api.applications.list({
        search: search || undefined,
        integration_type: typeFilter || undefined,
        status: statusFilter || undefined,
      }),
    [search, typeFilter, statusFilter],
  );

  const items = useMemo(
    () => (Array.isArray(data) ? (data as Record<string, any>[]) : []),
    [data],
  );

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const detail = useDetailPanel();
  const selected = items.find((item) => item.id === selectedId) ?? null;
  const [stats, setStats] = useState<Record<string, any> | null>(null);
  const [traces, setTraces] = useState<Record<string, any>[]>([]);
  const [detailLoading, setDetailLoading] = useState(false);
  const [showTraces, setShowTraces] = useState(false);

  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<ApplicationForm>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [testInput, setTestInput] = useState("Hello from ModelBench AI");
  const [testResult, setTestResult] = useState<Record<string, any> | null>(null);
  const [testing, setTesting] = useState(false);
  const [testingConnection, setTestingConnection] = useState(false);

  useEffect(() => {
    if (!selectedId) {
      setStats(null);
      setTraces([]);
      return;
    }
    let cancelled = false;
    (async () => {
      setDetailLoading(true);
      setTestResult(null);
      try {
        const [statsResult, traceRows] = await Promise.all([
          api.applications.stats(selectedId),
          api.applications.traces(selectedId, 25),
        ]);
        if (!cancelled) {
          setStats(statsResult);
          setTraces(Array.isArray(traceRows) ? traceRows : []);
        }
      } catch {
        if (!cancelled) {
          setStats(null);
          setTraces([]);
        }
      } finally {
        if (!cancelled) setDetailLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  useEffect(() => {
    if (!selectedId) return;
    if (!items.some((item) => item.id === selectedId)) setSelectedId(null);
  }, [items, selectedId]);

  function startCreate() {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setFormError(null);
    setShowForm(true);
    setMessage(null);
    setActionError(null);
  }

  function startEdit(application: Record<string, any>) {
    setEditingId(String(application.id));
    setForm({
      name: String(application.name ?? ""),
      description: String(application.description ?? ""),
      integration_type: String(application.integration_type ?? "rest"),
      framework: String(application.framework ?? ""),
      framework_version: String(application.framework_version ?? ""),
      base_url: String(application.base_url ?? ""),
      auth_type: String(application.auth_type ?? "none"),
      credential_env_var: String(application.credential_env_var ?? ""),
      health_check_path: String(application.health_check_path ?? "/health"),
      probe_interval: String(application.probe_interval ?? "Every 60s"),
      mapping: JSON.stringify(application.mapping ?? {}, null, 2),
      options: JSON.stringify(application.options ?? {}, null, 2),
      active: application.active !== false,
    });
    setFormError(null);
    setShowForm(true);
    setMessage(null);
    setActionError(null);
  }

  async function submitApplication(event: React.FormEvent) {
    event.preventDefault();
    setFormError(null);
    setMessage(null);
    setActionError(null);
    let mapping: Record<string, any>;
    let options: Record<string, any>;
    try {
      mapping = parseJsonObject(form.mapping, "Mapping");
      options = parseJsonObject(form.options, "Options");
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Invalid JSON");
      return;
    }
    setBusy(true);
    try {
      const payload: Record<string, any> = {
        name: form.name.trim(),
        description: form.description,
        integration_type: form.integration_type,
        framework: form.framework.trim(),
        framework_version: form.framework_version.trim(),
        base_url: form.base_url.trim(),
        auth_type: form.auth_type,
        credential_env_var: form.credential_env_var.trim() || null,
        health_check_path: form.health_check_path.trim() || "/health",
        probe_interval: form.probe_interval.trim() || "Every 60s",
        mapping,
        options,
        active: form.active,
      };
      if (editingId) {
        await api.applications.update(editingId, payload);
        setMessage("Application updated.");
      } else {
        const created = await api.applications.create(payload);
        setMessage("Application registered.");
        if (created?.id) setSelectedId(String(created.id));
      }
      setShowForm(false);
      setEditingId(null);
      await reload();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  async function testConnection(application: Record<string, any>) {
    setTestingConnection(true);
    setMessage(null);
    setActionError(null);
    try {
      const result = await api.applications.testConnection(String(application.id));
      setMessage(
        result.message || (result.ok === false ? "Connection failed." : "Connection succeeded."),
      );
      await reload();
      if (selectedId === application.id) {
        setStats(await api.applications.stats(String(application.id)));
      }
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Connection test failed");
      await reload();
    } finally {
      setTestingConnection(false);
    }
  }

  async function runTest(application: Record<string, any>) {
    setTesting(true);
    setActionError(null);
    setTestResult(null);
    try {
      const result = await api.applications.testRun(String(application.id), testInput);
      setTestResult(result);
    } catch (err) {
      setTestResult({
        ok: false,
        message: err instanceof Error ? err.message : "Test run failed",
      });
    } finally {
      setTesting(false);
    }
  }

  async function deleteApplication(application: Record<string, any>) {
    if (
      !window.confirm(
        `Delete application "${application.name}"? Its configuration will be removed.`,
      )
    ) {
      return;
    }
    setBusy(true);
    setMessage(null);
    setActionError(null);
    try {
      await api.applications.remove(String(application.id));
      if (selectedId === application.id) setSelectedId(null);
      setMessage("Application deleted.");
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
        Loading applications…
      </div>
    );
  }
  if (error && !data) {
    return (
      <ErrorState
        title="Could not load applications"
        description={error}
        action={<Button onClick={() => void reload()}>Retry</Button>}
      />
    );
  }

  return (
    <>
      <PageHeader
        title="Applications"
        description="Connect external AI applications, configure request/response schemas, and monitor endpoint health."
        actions={
          <div className="flex flex-wrap gap-gutter-sm">
            <Button variant="secondary" onClick={() => void reload()}>
              Refresh
            </Button>
            <PermissionButton permission="applications:write" onClick={showForm ? () => setShowForm(false) : startCreate}>
              {showForm ? "Close form" : "Connect application"}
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

      {showForm ? (
        <Card>
          <h2 className="font-headline text-headline-sm">
            {editingId ? "Edit application" : "Connect application"}
          </h2>
          {formError ? (
            <p
              role="alert"
              className="mt-gutter-sm rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-sm font-body text-body-sm text-on-error-container"
            >
              {formError}
            </p>
          ) : null}
          <form
            onSubmit={submitApplication}
            className="mt-gutter-md grid gap-gutter-md md:grid-cols-2"
          >
            <FormField id="app-name" label="Name" required>
              <Input
                id="app-name"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
                required
              />
            </FormField>
            <FormField id="app-type" label="Integration type">
              <Select
                id="app-type"
                value={form.integration_type}
                onChange={(event) =>
                  setForm({ ...form, integration_type: event.target.value })
                }
              >
                {INTEGRATION_TYPES.map((type) => (
                  <option key={type} value={type}>
                    {titleCase(type)}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField id="app-base-url" label="Base URL" required className="md:col-span-2">
              <Input
                id="app-base-url"
                type="url"
                value={form.base_url}
                onChange={(event) => setForm({ ...form, base_url: event.target.value })}
                placeholder="https://api.example.com"
                required
              />
            </FormField>
            <FormField id="app-description" label="Description" className="md:col-span-2">
              <Input
                id="app-description"
                value={form.description}
                onChange={(event) =>
                  setForm({ ...form, description: event.target.value })
                }
              />
            </FormField>
            <FormField id="app-framework" label="Framework">
              <Input
                id="app-framework"
                value={form.framework}
                onChange={(event) => setForm({ ...form, framework: event.target.value })}
                placeholder="FastAPI, LangGraph, CrewAI"
              />
            </FormField>
            <FormField id="app-framework-version" label="Framework version">
              <Input
                id="app-framework-version"
                value={form.framework_version}
                onChange={(event) =>
                  setForm({ ...form, framework_version: event.target.value })
                }
              />
            </FormField>
            <FormField id="app-auth" label="Auth type">
              <Select
                id="app-auth"
                value={form.auth_type}
                onChange={(event) => setForm({ ...form, auth_type: event.target.value })}
              >
                <option value="none">None</option>
                <option value="bearer">Bearer token</option>
                <option value="api_key">API key header</option>
              </Select>
            </FormField>
            <FormField
              id="app-credential"
              label="Credential environment variable"
              hint="Name only — secrets stay in the server environment."
            >
              <Input
                id="app-credential"
                value={form.credential_env_var}
                onChange={(event) =>
                  setForm({ ...form, credential_env_var: event.target.value })
                }
                placeholder="APP_API_TOKEN"
              />
            </FormField>
            <FormField id="app-health-path" label="Health check path">
              <Input
                id="app-health-path"
                value={form.health_check_path}
                onChange={(event) =>
                  setForm({ ...form, health_check_path: event.target.value })
                }
              />
            </FormField>
            <FormField id="app-probe-interval" label="Probe interval">
              <Input
                id="app-probe-interval"
                value={form.probe_interval}
                onChange={(event) =>
                  setForm({ ...form, probe_interval: event.target.value })
                }
                placeholder="Every 60s"
              />
            </FormField>
            <FormField
              id="app-mapping"
              label="Request / response mapping (JSON)"
              className="md:col-span-2"
              hint="Supported keys: request_path, chat_path, input_field, response_path, tool_calls_path."
            >
              <Textarea
                id="app-mapping"
                rows={4}
                className="font-mono text-mono-sm"
                value={form.mapping}
                onChange={(event) => setForm({ ...form, mapping: event.target.value })}
              />
            </FormField>
            <FormField
              id="app-options"
              label="Adapter options (JSON)"
              className="md:col-span-2"
            >
              <Textarea
                id="app-options"
                rows={3}
                className="font-mono text-mono-sm"
                value={form.options}
                onChange={(event) => setForm({ ...form, options: event.target.value })}
              />
            </FormField>
            <label className="flex items-center gap-gutter-sm font-body text-body-md md:col-span-2">
              <input
                type="checkbox"
                checked={form.active}
                onChange={(event) => setForm({ ...form, active: event.target.checked })}
                className="accent-primary"
              />
              Active (eligible as a benchmark target)
            </label>
            <div className="flex flex-wrap gap-gutter-sm md:col-span-2">
              <PermissionButton permission="applications:write" type="submit" disabled={busy}>
                {busy
                  ? "Saving…"
                  : editingId
                    ? "Update application"
                    : "Save application"}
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

      <Card>
        <div className="grid gap-gutter-md md:grid-cols-3">
          <FormField id="app-search" label="Search applications">
            <Input
              id="app-search"
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Name, description, URL"
            />
          </FormField>
          <FormField id="app-type-filter" label="Integration type">
            <Select
              id="app-type-filter"
              value={typeFilter}
              onChange={(event) => setTypeFilter(event.target.value)}
            >
              <option value="">All types</option>
              {INTEGRATION_TYPES.map((type) => (
                <option key={type} value={type}>
                  {titleCase(type)}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="app-status-filter" label="Status">
            <Select
              id="app-status-filter"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
            >
              <option value="">All statuses</option>
              {["healthy", "connected", "degraded", "error", "untested"].map((status) => (
                <option key={status} value={status}>
                  {titleCase(status)}
                </option>
              ))}
            </Select>
          </FormField>
        </div>
        <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
          {items.length} application{items.length === 1 ? "" : "s"} shown
        </p>
      </Card>

      <div className="grid grid-cols-1 gap-gutter-lg xl:grid-cols-[minmax(0,1fr)_380px]">
        <Card padding="none" className="overflow-hidden">
          <div className="border-b border-outline-variant px-gutter-md py-gutter-md">
            <h2 className="font-headline text-headline-sm">Application integrations</h2>
          </div>
          {items.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="No applications connected"
                description="Connect an external AI application to test and monitor it."
              />
            </div>
          ) : (
            <div className="scrollbar-subtle overflow-x-auto">
              <table className="w-full min-w-[640px] text-left">
                <caption className="sr-only">Application integrations</caption>
                <thead>
                  <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                    <th scope="col" className="px-gutter-md py-gutter-sm">Name</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Type</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Base URL</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Status</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Traces</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Last checked</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((application) => {
                    const isSelected = selectedId === application.id;
                    return (
                      <tr
                        key={application.id}
                        className={`border-b border-outline-variant/60 align-top font-body text-body-sm ${
                          isSelected ? "bg-surface-container-low" : ""
                        }`}
                      >
                        <td className="px-gutter-md py-gutter-md">
                          <button
                            type="button"
                            aria-pressed={isSelected}
                            onClick={() => {
                              setSelectedId(String(application.id));
                              setMessage(null);
                              detail.reveal();
                            }}
                            className="text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                          >
                            <span className="block font-label text-label-md text-on-surface underline-offset-2 hover:underline">
                              {application.name}
                            </span>
                            <span className="block text-on-surface-variant">
                              {application.description ||
                                application.framework ||
                                "No description"}
                            </span>
                          </button>
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          {application.type_label ||
                            titleCase(String(application.integration_type ?? ""))}
                        </td>
                        <td className="max-w-56 break-all px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {application.base_url}
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          <Badge variant={statusVariant(String(application.status ?? ""))}>
                            {titleCase(String(application.status || "untested"))}
                          </Badge>
                          {application.status_message ? (
                            <span className="mt-1 block max-w-48 text-on-surface-variant">
                              {application.status_message}
                            </span>
                          ) : null}
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {formatNumber(application.trace_count ?? 0)}
                        </td>
                        <td className="px-gutter-md py-gutter-md text-on-surface-variant">
                          {formatDate(application.last_checked_at)}
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          <div className="flex flex-wrap gap-gutter-xs">
                            <PermissionButton permission="applications:write"
                              size="sm"
                              variant="secondary"
                              disabled={testingConnection}
                              onClick={() => void testConnection(application)}
                            >
                              Test
                            </PermissionButton>
                            <PermissionButton permission="applications:write"
                              size="sm"
                              variant="ghost"
                              onClick={() => startEdit(application)}
                            >
                              Edit
                            </PermissionButton>
                            <PermissionButton permission="applications:write"
                              size="sm"
                              variant="ghost"
                              disabled={busy}
                              onClick={() => void deleteApplication(application)}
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

        <aside ref={detail.ref} className="scrollbar-subtle flex scroll-mt-24 flex-col gap-gutter-lg xl:sticky xl:top-20 xl:max-h-[calc(100vh-6rem)] xl:self-start xl:overflow-y-auto">
          <Card>
            <h2 className="font-headline text-headline-sm">Application details</h2>
            {!selected ? (
              <p className="mt-gutter-sm font-body text-body-md text-on-surface-variant">
                Select an application to test its connection, send a sample request, and inspect
                ingested traces.
              </p>
            ) : (
              <div className="mt-gutter-md flex flex-col gap-gutter-md font-body text-body-sm">
                <div className="flex flex-wrap items-start justify-between gap-gutter-sm">
                  <div className="min-w-0">
                    <p className="font-label text-label-md text-on-surface">{selected.name}</p>
                    <p className="break-all font-mono text-mono-sm text-on-surface-variant">
                      {selected.base_url}
                    </p>
                  </div>
                  <Badge variant={statusVariant(String(selected.status ?? ""))}>
                    {titleCase(String(selected.status || "untested"))}
                  </Badge>
                </div>

                <dl className="grid grid-cols-2 gap-gutter-sm">
                  <div>
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      Integration
                    </dt>
                    <dd>
                      {selected.type_label || titleCase(String(selected.integration_type))}
                    </dd>
                  </div>
                  <div>
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      Framework
                    </dt>
                    <dd>
                      {selected.framework
                        ? `${selected.framework}${
                            selected.framework_version
                              ? ` ${selected.framework_version}`
                              : ""
                          }`
                        : "—"}
                    </dd>
                  </div>
                  <div>
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      Auth
                    </dt>
                    <dd>
                      {titleCase(String(selected.auth_type ?? "none"))}
                      {selected.credential_env_var ? (
                        <span className="block font-mono text-mono-sm text-on-surface-variant">
                          {selected.credential_env_var}
                        </span>
                      ) : null}
                    </dd>
                  </div>
                  <div>
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      Health path
                    </dt>
                    <dd className="font-mono text-mono-sm">
                      {selected.health_check_path || "/health"}
                    </dd>
                  </div>
                  <div>
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      Probe interval
                    </dt>
                    <dd>{selected.probe_interval || "—"}</dd>
                  </div>
                  <div>
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      Last latency
                    </dt>
                    <dd className="font-mono text-mono-sm">
                      {formatMs(selected.last_latency_ms)}
                    </dd>
                  </div>
                  <div>
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      Last checked
                    </dt>
                    <dd className="text-on-surface-variant">
                      {formatDate(selected.last_checked_at)}
                    </dd>
                  </div>
                  <div>
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      Active
                    </dt>
                    <dd>{selected.active === false ? "No" : "Yes"}</dd>
                  </div>
                </dl>

                {selected.status_message ? (
                  <p className="rounded border border-outline-variant bg-surface p-gutter-sm text-on-surface-variant">
                    {selected.status_message}
                  </p>
                ) : null}

                {detailLoading ? (
                  <p className="text-on-surface-variant">Loading trace stats…</p>
                ) : stats ? (
                  <div className="rounded border border-outline-variant p-gutter-sm">
                    <p className="font-label text-label-sm uppercase text-on-surface-variant">
                      Trace stats
                    </p>
                    <dl className="mt-2 grid grid-cols-2 gap-gutter-sm">
                      <div>
                        <dt className="text-on-surface-variant">Traces</dt>
                        <dd className="font-mono text-mono-sm">
                          {formatNumber(stats.trace_count ?? 0)}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-on-surface-variant">Avg latency</dt>
                        <dd className="font-mono text-mono-sm">
                          {formatMs(stats.avg_trace_latency_ms)}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-on-surface-variant">Input / output tokens</dt>
                        <dd className="font-mono text-mono-sm">
                          {formatNumber(stats.total_input_tokens ?? 0)} /{" "}
                          {formatNumber(stats.total_output_tokens ?? 0)}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-on-surface-variant">Usage coverage</dt>
                        <dd className="font-mono text-mono-sm">
                          {formatPct(stats.usage_coverage)}
                        </dd>
                      </div>
                    </dl>
                  </div>
                ) : null}

                <div className="border-t border-outline-variant pt-gutter-sm">
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Mapping / options
                  </p>
                  <pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap rounded border border-outline-variant bg-surface-container-lowest p-gutter-sm font-mono text-mono-sm">
                    {JSON.stringify(
                      { mapping: selected.mapping ?? {}, options: selected.options ?? {} },
                      null,
                      2,
                    )}
                  </pre>
                </div>

                <div className="flex flex-wrap gap-gutter-sm">
                  <PermissionButton permission="applications:write"
                    size="sm"
                    variant="secondary"
                    disabled={testingConnection}
                    onClick={() => void testConnection(selected)}
                  >
                    {testingConnection ? "Testing…" : "Test connection"}
                  </PermissionButton>
                  <PermissionButton permission="applications:write" size="sm" variant="ghost" onClick={() => startEdit(selected)}>
                    Edit
                  </PermissionButton>
                  <PermissionButton permission="applications:write"
                    size="sm"
                    variant="ghost"
                    disabled={busy}
                    onClick={() => void deleteApplication(selected)}
                  >
                    Delete
                  </PermissionButton>
                </div>
              </div>
            )}
          </Card>

          {selected ? (
            <Card>
              <h2 className="font-headline text-headline-sm">Sample test run</h2>
              <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                Send a live request through this application adapter.
              </p>
              <form
                onSubmit={(event) => {
                  event.preventDefault();
                  void runTest(selected);
                }}
                className="mt-gutter-md flex flex-col gap-gutter-sm"
              >
                <FormField id="app-test-input" label="Sample input">
                  <Textarea
                    id="app-test-input"
                    rows={3}
                    value={testInput}
                    onChange={(event) => setTestInput(event.target.value)}
                  />
                </FormField>
                <div>
                  <PermissionButton permission="applications:write" type="submit" size="sm" disabled={testing}>
                    {testing ? "Running…" : "Send test request"}
                  </PermissionButton>
                </div>
              </form>
              {testResult ? (
                <div
                  role="status"
                  className={`mt-gutter-md rounded border p-gutter-sm font-body text-body-sm ${
                    testResult.ok
                      ? "border-primary/20 bg-primary-soft"
                      : "border-error/30 bg-error-container text-on-error-container"
                  }`}
                >
                  <div className="flex flex-wrap items-center gap-gutter-sm">
                    <Badge variant={testResult.ok ? "success" : "error"}>
                      {testResult.ok ? "Completed" : "Failed"}
                    </Badge>
                    <span className="font-mono text-mono-sm">
                      {formatMs(testResult.latency_ms)}
                    </span>
                    {testResult.model ? (
                      <span className="font-mono text-mono-sm text-on-surface-variant">
                        {testResult.model}
                      </span>
                    ) : null}
                  </div>
                  <p className="mt-2 whitespace-pre-wrap break-words">
                    {testResult.ok
                      ? String(testResult.content ?? "(empty response)")
                      : String(testResult.message || "Request failed")}
                  </p>
                  {testResult.ok && testResult.usage ? (
                    <p className="mt-1 text-on-surface-variant">
                      Tokens: {formatNumber(testResult.usage.total_tokens)} (
                      {formatNumber(testResult.usage.input_tokens)} in /{" "}
                      {formatNumber(testResult.usage.output_tokens)} out)
                    </p>
                  ) : null}
                  {Array.isArray(testResult.tool_calls) &&
                  testResult.tool_calls.length > 0 ? (
                    <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap rounded border border-outline-variant bg-surface-container-lowest p-gutter-sm font-mono text-mono-sm">
                      {JSON.stringify(testResult.tool_calls, null, 2)}
                    </pre>
                  ) : null}
                </div>
              ) : null}
            </Card>
          ) : null}

          {selected ? (
            <Card padding="none" className="overflow-hidden">
              <div className="flex items-center justify-between gap-gutter-sm border-b border-outline-variant px-gutter-md py-gutter-md">
                <div>
                  <h2 className="font-headline text-headline-sm">Recent traces</h2>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    {traces.length} trace{traces.length === 1 ? "" : "s"} loaded
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setShowTraces((value) => !value)}
                >
                  {showTraces ? "Hide" : "Show"}
                </Button>
              </div>
              {showTraces ? (
                traces.length === 0 ? (
                  <div className="p-gutter-md">
                    <EmptyState
                      compact
                      title="No traces ingested"
                      description="Push traces from the application SDK or endpoint to populate this list."
                    />
                  </div>
                ) : (
                  <ul className="divide-y divide-outline-variant">
                    {traces.map((trace) => (
                      <li
                        key={String(trace.id)}
                        className="flex flex-col gap-1 p-gutter-md font-body text-body-sm"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                          <span className="font-mono text-mono-sm">
                            {trace.trace_code || String(trace.id).slice(0, 8)}
                          </span>
                          <span className="font-mono text-mono-sm text-on-surface-variant">
                            {formatMs(trace.latency_ms)}
                          </span>
                        </div>
                        <span className="text-on-surface-variant">
                          {formatDate(trace.created_at)}
                          {trace.input_tokens != null && trace.output_tokens != null
                            ? ` · ${formatNumber(trace.input_tokens)} in / ${formatNumber(
                                trace.output_tokens,
                              )} out tokens`
                            : ""}
                        </span>
                        {trace.output != null ? (
                          <pre className="mt-1 max-h-28 overflow-auto whitespace-pre-wrap break-words rounded border border-outline-variant bg-surface-container-lowest p-2 font-mono text-mono-sm">
                            {typeof trace.output === "string"
                              ? trace.output
                              : JSON.stringify(trace.output, null, 2)}
                          </pre>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )
              ) : null}
            </Card>
          ) : null}
        </aside>
      </div>
    </>
  );
}
