"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import type { ModelRecord } from "@/lib/types";
import { formatDate, formatMs, titleCase } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import { useDebouncedValue } from "@/lib/use-debounced-value";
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

const PROVIDERS = [
  "openai",
  "anthropic",
  "gemini",
  "nvidia",
  "ollama",
  "openrouter",
  "custom_openai",
];

const EMPTY_FORM = {
  name: "",
  provider_type: "openai",
  model_name: "",
  base_url: "",
  credential_env_var: "",
};

function statusVariant(status: string | undefined) {
  if (status === "connected") return "success" as const;
  if (status === "error") return "error" as const;
  return "neutral" as const;
}

export function ModelsScreen() {
  const [search, setSearch] = useState("");
  const [providerFilter, setProviderFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const debouncedSearch = useDebouncedValue(search, 300);
  const { data, error, loading, reload } = useApi(
    () =>
      api.models.list({
        search: debouncedSearch || undefined,
        provider: providerFilter || undefined,
        status: statusFilter || undefined,
      }),
    [debouncedSearch, providerFilter, statusFilter],
  );

  const models = useMemo(() => data ?? [], [data]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const detail = useDetailPanel<HTMLDivElement>();
  const selected = models.find((model) => model.id === selectedId) ?? null;

  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [testingId, setTestingId] = useState<string | null>(null);

  const [prompt, setPrompt] = useState("Say hello in one short sentence.");
  const [promptResult, setPromptResult] = useState<Record<string, any> | null>(null);
  const [testingPrompt, setTestingPrompt] = useState(false);

  useEffect(() => {
    if (!selectedId) return;
    if (!models.some((model) => model.id === selectedId)) setSelectedId(null);
  }, [models, selectedId]);

  function startCreate() {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setFormError(null);
    setShowForm(true);
    setMessage(null);
    setActionError(null);
  }

  function startEdit(model: ModelRecord) {
    setEditingId(model.id);
    setForm({
      name: model.name,
      provider_type: model.provider_type,
      model_name: model.model_name,
      base_url: model.base_url || "",
      credential_env_var: model.credential_env_var || "",
    });
    setFormError(null);
    setShowForm(true);
    setSelectedId(model.id);
    setMessage(null);
    setActionError(null);
  }

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    setFormError(null);
    setMessage(null);
    setActionError(null);
    try {
      const basePayload: Record<string, any> = {
        name: form.name.trim(),
        provider_type: form.provider_type,
        model_name: form.model_name.trim(),
        base_url: form.base_url.trim() || null,
        credential_env_var: form.credential_env_var.trim() || null,
      };
      if (editingId) {
        await api.models.update(editingId, basePayload);
        setMessage("Model updated.");
      } else {
        const created = await api.models.create({
          ...basePayload,
          options: {},
          active: true,
        });
        setMessage("Model registered.");
        if (created?.id) setSelectedId(created.id);
      }
      setForm(EMPTY_FORM);
      setEditingId(null);
      setShowForm(false);
      await reload();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to save model");
    } finally {
      setSaving(false);
    }
  }

  async function onTest(model: ModelRecord) {
    setTestingId(model.id);
    setMessage(null);
    setActionError(null);
    try {
      const result = await api.models.testConnection(model.id);
      setMessage(
        result.message ?? (result.ok ? "Connection succeeded." : "Connection failed."),
      );
      await reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Connection test failed");
      await reload();
    } finally {
      setTestingId(null);
    }
  }

  async function onTestPrompt(model: ModelRecord) {
    setTestingPrompt(true);
    setPromptResult(null);
    setActionError(null);
    try {
      const result = await api.models.testPrompt(model.id, prompt);
      setPromptResult(result);
      if (!result.ok) setActionError(result.error || "Prompt test failed");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Prompt test failed";
      setPromptResult({ ok: false, error: msg });
      setActionError(msg);
    } finally {
      setTestingPrompt(false);
    }
  }

  async function onDelete(model: ModelRecord) {
    if (
      !window.confirm(
        `Delete "${model.name}"? It will be deactivated or removed if it has no references.`,
      )
    ) {
      return;
    }
    setMessage(null);
    setActionError(null);
    try {
      await api.models.remove(model.id);
      if (selectedId === model.id) setSelectedId(null);
      setMessage("Model deleted.");
      await reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  if (loading && !data) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">
        Loading models…
      </div>
    );
  }
  if (error && !data) {
    return (
      <ErrorState
        title="Could not load models"
        description={error}
        action={<Button onClick={() => void reload()}>Retry</Button>}
      />
    );
  }

  return (
    <>
      <PageHeader
        title="Models Registry"
        description="Register, test connectivity, and manage foundation models and custom OpenAI-compatible endpoints."
        actions={
          <div className="flex flex-wrap gap-gutter-sm">
            <Button variant="secondary" onClick={() => void reload()}>
              Refresh
            </Button>
            <PermissionButton permission="models:write" onClick={showForm ? () => setShowForm(false) : startCreate}>
              {showForm ? "Close form" : "Connect model"}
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
          <h2 className="font-headline text-headline-sm text-on-surface">
            {editingId ? "Edit model" : "Connect model endpoint"}
          </h2>
          {formError ? (
            <p
              role="alert"
              className="mt-gutter-sm rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-sm font-body text-body-sm text-on-error-container"
            >
              {formError}
            </p>
          ) : null}
          <form onSubmit={onSubmit} className="mt-gutter-md grid gap-gutter-md md:grid-cols-2">
            <FormField id="model-name" label="Name" required>
              <Input
                id="model-name"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
                required
              />
            </FormField>
            <FormField id="model-provider" label="Provider">
              <Select
                id="model-provider"
                value={form.provider_type}
                onChange={(event) =>
                  setForm({ ...form, provider_type: event.target.value })
                }
              >
                {PROVIDERS.map((provider) => (
                  <option key={provider} value={provider}>
                    {titleCase(provider)}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField id="model-model-name" label="Model name" required>
              <Input
                id="model-model-name"
                value={form.model_name}
                onChange={(event) => setForm({ ...form, model_name: event.target.value })}
                placeholder="gpt-4o-mini"
                required
              />
            </FormField>
            <FormField id="model-base-url" label="Base URL">
              <Input
                id="model-base-url"
                type="url"
                value={form.base_url}
                onChange={(event) => setForm({ ...form, base_url: event.target.value })}
                placeholder="https://api.example.com/v1"
              />
            </FormField>
            <FormField
              id="model-credential"
              label="Credential environment variable"
              hint="Name only — secret values stay in the server environment."
              className="md:col-span-2"
            >
              <Input
                id="model-credential"
                value={form.credential_env_var}
                onChange={(event) =>
                  setForm({ ...form, credential_env_var: event.target.value })
                }
                placeholder="OPENAI_API_KEY"
              />
            </FormField>
            <div className="flex flex-wrap gap-gutter-sm md:col-span-2">
              <PermissionButton permission="models:write" type="submit" disabled={saving}>
                {saving ? "Saving…" : editingId ? "Update model" : "Save model"}
              </PermissionButton>
              <Button
                type="button"
                variant="ghost"
                onClick={() => {
                  setShowForm(false);
                  setEditingId(null);
                  setFormError(null);
                }}
              >
                Cancel
              </Button>
            </div>
          </form>
        </Card>
      ) : null}

      <div className="grid grid-cols-1 gap-gutter-md xl:grid-cols-[minmax(0,1fr)_360px]">
        <Card padding="none" className="overflow-hidden">
          <div className="flex flex-col gap-gutter-md border-b border-outline-variant p-gutter-md">
            <div>
              <h2 className="font-headline text-headline-sm text-on-surface">
                Registered models
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                {models.length} model{models.length === 1 ? "" : "s"} matching filters.
              </p>
            </div>
            <div className="grid gap-gutter-sm sm:grid-cols-3">
              <FormField id="model-search" label="Search">
                <Input
                  id="model-search"
                  type="search"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Name or model ID"
                />
              </FormField>
              <FormField id="model-provider-filter" label="Provider">
                <Select
                  id="model-provider-filter"
                  value={providerFilter}
                  onChange={(event) => setProviderFilter(event.target.value)}
                >
                  <option value="">All providers</option>
                  {PROVIDERS.map((provider) => (
                    <option key={provider} value={provider}>
                      {titleCase(provider)}
                    </option>
                  ))}
                </Select>
              </FormField>
              <FormField id="model-status-filter" label="Status">
                <Select
                  id="model-status-filter"
                  value={statusFilter}
                  onChange={(event) => setStatusFilter(event.target.value)}
                >
                  <option value="">All statuses</option>
                  <option value="connected">Connected</option>
                  <option value="error">Error</option>
                  <option value="untested">Untested</option>
                </Select>
              </FormField>
            </div>
          </div>

          {models.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="No models registered"
                description="Connect a model endpoint to start benchmarking."
                action={<PermissionButton permission="models:write" onClick={startCreate}>Connect model</PermissionButton>}
              />
            </div>
          ) : (
            <div className="scrollbar-subtle overflow-x-auto">
              <table className="w-full min-w-[640px] text-left">
                <caption className="sr-only">Registered models</caption>
                <thead>
                  <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                    <th scope="col" className="px-gutter-md py-gutter-sm">Name</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Provider</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Model</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Status</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Updated</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {models.map((model) => {
                    const isSelected = selectedId === model.id;
                    return (
                      <tr
                        key={model.id}
                        className={`border-b border-outline-variant/60 align-top font-body text-body-sm ${
                          isSelected ? "bg-surface-container-low" : ""
                        }`}
                      >
                        <td className="px-gutter-md py-gutter-md">
                          <button
                            type="button"
                            aria-pressed={isSelected}
                            onClick={() => {
                              setSelectedId(model.id);
                              detail.reveal();
                            }}
                            className="text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                          >
                            <span className="block font-label text-label-md text-on-surface underline-offset-2 hover:underline">
                              {model.name}
                            </span>
                            <span className="block text-on-surface-variant">
                              {model.credential_env_var
                                ? `Secret: ${model.credential_env_var}`
                                : "No credential reference"}
                            </span>
                          </button>
                        </td>
                        <td className="px-gutter-md py-gutter-md">{model.provider_label}</td>
                        <td className="break-words px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {model.model_name}
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          <Badge variant={statusVariant(model.connection_status)}>
                            {titleCase(model.connection_status || "untested")}
                          </Badge>
                        </td>
                        <td className="px-gutter-md py-gutter-md text-on-surface-variant">
                          {formatDate(model.updated_at)}
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          <div className="flex flex-wrap gap-gutter-xs">
                            <PermissionButton permission="models:write"
                              size="sm"
                              variant="secondary"
                              disabled={testingId === model.id}
                              onClick={() => void onTest(model)}
                            >
                              {testingId === model.id ? "Testing…" : "Test"}
                            </PermissionButton>
                            <PermissionButton permission="models:write" size="sm" variant="ghost" onClick={() => startEdit(model)}>
                              Edit
                            </PermissionButton>
                            <PermissionButton permission="models:write"
                              size="sm"
                              variant="ghost"
                              onClick={() => void onDelete(model)}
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

        <Card ref={detail.ref} className="scrollbar-subtle scroll-mt-24 xl:sticky xl:top-20 xl:max-h-[calc(100vh-6rem)] xl:self-start xl:overflow-y-auto">
          <h2 className="mb-gutter-md font-headline text-headline-sm text-on-surface">
            Model details
          </h2>
          {!selected ? (
            <p className="font-body text-body-md text-on-surface-variant">
              Select a model to inspect its configuration and run a test prompt.
            </p>
          ) : (
            <div className="flex flex-col gap-gutter-md font-body text-body-sm">
              <div>
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Name
                </p>
                <p className="text-on-surface">{selected.name}</p>
              </div>
              <div>
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Provider
                </p>
                <p className="text-on-surface">
                  {selected.provider_label} ({selected.provider_type})
                </p>
              </div>
              <div>
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Model ID
                </p>
                <p className="font-mono text-mono-sm text-on-surface">
                  {selected.model_name}
                </p>
              </div>
              <div>
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Base URL
                </p>
                <p className="break-all text-on-surface">
                  {selected.base_url || "Provider default"}
                </p>
              </div>
              <div>
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Credential
                </p>
                <p className="text-on-surface">
                  {selected.credential_env_var || "None (local/unauthenticated endpoint)"}
                </p>
              </div>
              <div>
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Status
                </p>
                <Badge variant={statusVariant(selected.connection_status)}>
                  {titleCase(selected.connection_status || "untested")}
                </Badge>
              </div>
              <div>
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Last check
                </p>
                <p className="text-on-surface-variant">
                  {selected.last_connection_test?.message || "No test run yet"}
                </p>
              </div>
              <div className="flex flex-wrap gap-gutter-sm border-t border-outline-variant pt-gutter-sm">
                <PermissionButton permission="models:write"
                  size="sm"
                  variant="secondary"
                  disabled={testingId === selected.id}
                  onClick={() => void onTest(selected)}
                >
                  {testingId === selected.id ? "Testing…" : "Test connection"}
                </PermissionButton>
                <PermissionButton permission="models:write" size="sm" variant="ghost" onClick={() => startEdit(selected)}>
                  Edit model
                </PermissionButton>
              </div>
              <div className="border-t border-outline-variant pt-gutter-sm">
                <FormField id="model-test-prompt" label="Test prompt">
                  <Textarea
                    id="model-test-prompt"
                    rows={3}
                    value={prompt}
                    onChange={(event) => setPrompt(event.target.value)}
                  />
                </FormField>
                <div className="mt-gutter-sm">
                  <PermissionButton permission="models:write"
                    size="sm"
                    onClick={() => void onTestPrompt(selected)}
                    disabled={testingPrompt || !prompt.trim()}
                  >
                    {testingPrompt ? "Running…" : "Send test prompt"}
                  </PermissionButton>
                </div>
                {promptResult ? (
                  <div
                    role="status"
                    className={`mt-gutter-sm rounded border p-gutter-sm ${
                      promptResult.ok
                        ? "border-primary/20 bg-primary-soft"
                        : "border-error/30 bg-error-container text-on-error-container"
                    }`}
                  >
                    <p className="font-label text-label-sm uppercase">
                      {promptResult.ok ? "Response" : "Error"}
                    </p>
                    <pre className="mt-1 whitespace-pre-wrap break-words font-mono text-mono-sm">
                      {promptResult.ok
                        ? promptResult.content || "(empty response)"
                        : promptResult.error || "Failed"}
                    </pre>
                    {promptResult.latency_ms != null ? (
                      <p className="mt-1 text-on-surface-variant">
                        Latency: {formatMs(promptResult.latency_ms)}
                      </p>
                    ) : null}
                  </div>
                ) : null}
              </div>
            </div>
          )}
        </Card>
      </div>
    </>
  );
}
