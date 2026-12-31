"use client";

import { useEffect, useMemo, useState } from "react";

import { useAuth } from "@/features/auth/auth-provider";
import { UsersRolesPanel } from "@/features/settings/users-roles-panel";
import { api } from "@/lib/api";
import { formatDate, titleCase } from "@/lib/format";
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
  Select,
  Tab,
  TabList,
  TabPanel,
  Tabs,
} from "@/components/ui";

type GeneralForm = {
  workspace_name: string;
  environment: string;
  timezone: string;
  retention_days: string;
  default_duration_window: string;
  default_judge_model: string;
  default_dataset_format: string;
  default_severity_threshold: string;
};

type ExecutionForm = {
  default_concurrency: string;
  default_timeout_seconds: string;
  provider_max_retries: string;
  default_repetitions: string;
  allow_private_endpoints: boolean;
  max_import_bytes: string;
  enforce_hard_gates: boolean;
  require_trace_redaction: boolean;
};

type NotificationsForm = {
  notify_on_gate_failure: boolean;
  notify_on_security_finding: boolean;
  notify_on_review_assigned: boolean;
  digest_frequency: string;
  alert_email: string;
  slack_webhook_env_var: string;
};

const EMPTY_GENERAL: GeneralForm = {
  workspace_name: "",
  environment: "",
  timezone: "",
  retention_days: "",
  default_duration_window: "",
  default_judge_model: "",
  default_dataset_format: "jsonl",
  default_severity_threshold: "",
};

const EMPTY_EXECUTION: ExecutionForm = {
  default_concurrency: "",
  default_timeout_seconds: "",
  provider_max_retries: "",
  default_repetitions: "",
  allow_private_endpoints: false,
  max_import_bytes: "",
  enforce_hard_gates: true,
  require_trace_redaction: true,
};

const EMPTY_NOTIFICATIONS: NotificationsForm = {
  notify_on_gate_failure: true,
  notify_on_security_finding: true,
  notify_on_review_assigned: true,
  digest_frequency: "daily",
  alert_email: "",
  slack_webhook_env_var: "",
};

function text(value: unknown): string {
  return value == null ? "" : String(value);
}

const ROLE_LABELS: Record<string, string> = {
  admin: "Admin",
  qa_engineer: "QA Engineer",
  security_reviewer: "Security Reviewer",
  viewer: "Viewer",
};

export function SettingsScreen() {
  const { can } = useAuth();
  const allowed = can("settings:read");
  const { data, error, loading, reload } = useApi<Record<string, any>>(
    () => (allowed ? api.settings.get() : Promise.resolve({})),
    [allowed],
  );
  const keys = useApi<Array<Record<string, any>>>(
    () => (allowed ? api.settings.apiKeys() : Promise.resolve([])),
    [allowed],
  );
  const [tab, setTab] = useState("general");
  const [general, setGeneral] = useState<GeneralForm>(EMPTY_GENERAL);
  const [execution, setExecution] = useState<ExecutionForm>(EMPTY_EXECUTION);
  const [notifications, setNotifications] = useState<NotificationsForm>(EMPTY_NOTIFICATIONS);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [keyName, setKeyName] = useState("");
  const [keyScope, setKeyScope] = useState("viewer");
  const [createdSecret, setCreatedSecret] = useState<{
    secret: string;
    warning?: string;
    name?: string;
  } | null>(null);

  const [auditSearch, setAuditSearch] = useState("");
  const [auditAction, setAuditAction] = useState("");
  const logs = useApi<Array<Record<string, any>>>(
    () =>
      allowed
        ? api.settings.auditLogs({
            search: auditSearch || undefined,
            action: auditAction || undefined,
            limit: 100,
          })
        : Promise.resolve([]),
    [auditSearch, auditAction, allowed],
  );

  useEffect(() => {
    if (!data) return;
    const g = (data.general ?? {}) as Record<string, any>;
    const e = (data.execution ?? {}) as Record<string, any>;
    const n = (data.notifications ?? {}) as Record<string, any>;
    setGeneral({
      workspace_name: text(g.workspace_name),
      environment: text(g.environment),
      timezone: text(g.timezone),
      retention_days: text(g.retention_days),
      default_duration_window: text(g.default_duration_window),
      default_judge_model: text(g.default_judge_model),
      default_dataset_format: text(g.default_dataset_format) || "jsonl",
      default_severity_threshold: text(g.default_severity_threshold),
    });
    setExecution({
      default_concurrency: text(e.default_concurrency),
      default_timeout_seconds: text(e.default_timeout_seconds),
      provider_max_retries: text(e.provider_max_retries),
      default_repetitions: text(e.default_repetitions),
      allow_private_endpoints: Boolean(e.allow_private_endpoints),
      max_import_bytes: text(e.max_import_bytes),
      enforce_hard_gates: e.enforce_hard_gates !== false,
      require_trace_redaction: e.require_trace_redaction !== false,
    });
    setNotifications({
      notify_on_gate_failure: n.notify_on_gate_failure !== false,
      notify_on_security_finding: n.notify_on_security_finding !== false,
      notify_on_review_assigned: n.notify_on_review_assigned !== false,
      digest_frequency: text(n.digest_frequency) || "daily",
      alert_email: text(n.alert_email),
      slack_webhook_env_var: text(n.slack_webhook_env_var),
    });
  }, [data]);

  const roles = useMemo(
    () => (Array.isArray(data?.roles) ? (data!.roles as Record<string, any>[]) : []),
    [data],
  );
  const providers = useMemo(
    () =>
      Array.isArray(data?.provider_credentials)
        ? (data!.provider_credentials as Record<string, any>[])
        : [],
    [data],
  );
  const apiKeys = useMemo(
    () => (Array.isArray(keys.data) ? (keys.data as Record<string, any>[]) : []),
    [keys.data],
  );
  const auditItems = useMemo(
    () => (Array.isArray(logs.data) ? (logs.data as Record<string, any>[]) : []),
    [logs.data],
  );

  async function saveSection(section: "general" | "execution" | "notifications") {
    setBusy(true);
    setMessage(null);
    setActionError(null);
    try {
      let payload: Record<string, any>;
      if (section === "general") {
        payload = {
          workspace_name: general.workspace_name.trim(),
          environment: general.environment.trim(),
          timezone: general.timezone.trim(),
          retention_days: Number(general.retention_days),
          default_duration_window: Number(general.default_duration_window),
          default_judge_model: general.default_judge_model.trim() || null,
          default_dataset_format: general.default_dataset_format,
          default_severity_threshold: Number(general.default_severity_threshold),
        };
      } else if (section === "execution") {
        payload = {
          default_concurrency: Number(execution.default_concurrency),
          default_timeout_seconds: Number(execution.default_timeout_seconds),
          provider_max_retries: Number(execution.provider_max_retries),
          default_repetitions: Number(execution.default_repetitions),
          allow_private_endpoints: execution.allow_private_endpoints,
          max_import_bytes: Number(execution.max_import_bytes),
          enforce_hard_gates: execution.enforce_hard_gates,
          require_trace_redaction: execution.require_trace_redaction,
        };
      } else {
        payload = {
          notify_on_gate_failure: notifications.notify_on_gate_failure,
          notify_on_security_finding: notifications.notify_on_security_finding,
          notify_on_review_assigned: notifications.notify_on_review_assigned,
          digest_frequency: notifications.digest_frequency,
          alert_email: notifications.alert_email.trim() || null,
          slack_webhook_env_var: notifications.slack_webhook_env_var.trim() || null,
        };
      }
      await api.settings.patch({ [section]: payload });
      setMessage(`${titleCase(section)} settings saved.`);
      await Promise.all([reload(), logs.reload()]);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  async function createKey(event: React.FormEvent) {
    event.preventDefault();
    if (!keyName.trim()) return;
    setBusy(true);
    setMessage(null);
    setActionError(null);
    setCreatedSecret(null);
    try {
      const result = await api.settings.createApiKey({
        name: keyName.trim(),
        scope: keyScope,
      });
      setCreatedSecret({
        secret: String(result.secret ?? ""),
        warning: result.warning ? String(result.warning) : undefined,
        name: String(result.name ?? keyName.trim()),
      });
      setKeyName("");
      setMessage("API key created.");
      await Promise.all([keys.reload(), reload(), logs.reload()]);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not create API key");
    } finally {
      setBusy(false);
    }
  }

  async function revokeKey(key: Record<string, any>) {
    if (!window.confirm(`Revoke API key "${key.name}"? This cannot be undone.`)) return;
    setBusy(true);
    setMessage(null);
    setActionError(null);
    try {
      await api.settings.revokeApiKey(String(key.id));
      setMessage(`API key "${key.name}" revoked.`);
      await Promise.all([keys.reload(), reload(), logs.reload()]);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Revoke failed");
    } finally {
      setBusy(false);
    }
  }

  if (!allowed) {
    return (
      <EmptyState
        title="Access denied"
        description="Your role does not include workspace settings access."
      />
    );
  }

  if (loading && !data) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">
        Loading workspace settings…
      </div>
    );
  }
  if (error && !data) {
    return (
      <ErrorState
        title="Could not load settings"
        description={error}
        action={<Button onClick={() => void reload()}>Retry</Button>}
      />
    );
  }

  return (
    <>
      <PageHeader
        title="Workspace Settings"
        description="Configure workspace defaults, model providers, RBAC roles, API keys, execution policies, alerts, and audit logs."
        actions={
          <div className="flex flex-wrap items-center gap-gutter-sm">
            <Badge variant="outline">v{String(data?.version ?? "—")}</Badge>
            <Badge variant="neutral">
              {titleCase(String(data?.environment ?? "unknown"))}
            </Badge>
            <Button variant="secondary" onClick={() => void reload()}>
              Refresh
            </Button>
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

      <div className="grid gap-gutter-md sm:grid-cols-3">
        {[
          { label: "Active API keys", value: data?.counts?.active_api_keys ?? 0 },
          { label: "Audit events", value: data?.counts?.audit_events ?? 0 },
          { label: "Retention (days)", value: data?.general?.retention_days ?? 0 },
        ].map((card) => (
          <Card key={card.label} className="flex flex-col gap-gutter-sm">
            <p className="font-label text-label-sm uppercase text-on-surface-variant">
              {card.label}
            </p>
            <p className="font-headline text-display-lg-mobile tabular-nums text-on-surface">
              {String(card.value)}
            </p>
          </Card>
        ))}
      </div>

      <Card padding="none" className="overflow-hidden">
        <Tabs value={tab} onValueChange={setTab} variant="underline">
          <TabList aria-label="Settings sections" className="px-gutter-md">
            <Tab value="general">General</Tab>
            <Tab value="execution">Execution</Tab>
            <Tab value="notifications">Notifications</Tab>
            <Tab value="providers">Providers</Tab>
            <Tab value="users">Users &amp; Roles</Tab>
            <Tab value="api-keys">API keys</Tab>
            <Tab value="audit">Audit log</Tab>
          </TabList>

          <div className="p-gutter-lg">
          <TabPanel value="general">
            <form
              onSubmit={(event) => {
                event.preventDefault();
                void saveSection("general");
              }}
              className="grid gap-gutter-md md:grid-cols-2"
            >
              <FormField id="set-workspace" label="Workspace name" required>
                <Input
                  id="set-workspace"
                  value={general.workspace_name}
                  onChange={(event) =>
                    setGeneral({ ...general, workspace_name: event.target.value })
                  }
                  required
                />
              </FormField>
              <FormField id="set-environment" label="Environment">
                <Input
                  id="set-environment"
                  value={general.environment}
                  onChange={(event) =>
                    setGeneral({ ...general, environment: event.target.value })
                  }
                />
              </FormField>
              <FormField id="set-timezone" label="Timezone">
                <Input
                  id="set-timezone"
                  value={general.timezone}
                  onChange={(event) =>
                    setGeneral({ ...general, timezone: event.target.value })
                  }
                  placeholder="UTC"
                />
              </FormField>
              <FormField id="set-retention" label="Retention days">
                <Input
                  id="set-retention"
                  type="number"
                  min="1"
                  max="3650"
                  value={general.retention_days}
                  onChange={(event) =>
                    setGeneral({ ...general, retention_days: event.target.value })
                  }
                />
              </FormField>
              <FormField id="set-window" label="Default duration window (days)">
                <Input
                  id="set-window"
                  type="number"
                  min="1"
                  max="365"
                  value={general.default_duration_window}
                  onChange={(event) =>
                    setGeneral({ ...general, default_duration_window: event.target.value })
                  }
                />
              </FormField>
              <FormField id="set-judge" label="Default judge model">
                <Input
                  id="set-judge"
                  value={general.default_judge_model}
                  onChange={(event) =>
                    setGeneral({ ...general, default_judge_model: event.target.value })
                  }
                  placeholder="e.g. gpt-4.1-mini"
                />
              </FormField>
              <FormField id="set-format" label="Default dataset format">
                <Select
                  id="set-format"
                  value={general.default_dataset_format}
                  onChange={(event) =>
                    setGeneral({ ...general, default_dataset_format: event.target.value })
                  }
                >
                  <option value="jsonl">JSONL</option>
                  <option value="json">JSON</option>
                  <option value="csv">CSV</option>
                </Select>
              </FormField>
              <FormField id="set-severity" label="Default severity threshold (0-1)">
                <Input
                  id="set-severity"
                  type="number"
                  min="0"
                  max="1"
                  step="0.01"
                  value={general.default_severity_threshold}
                  onChange={(event) =>
                    setGeneral({
                      ...general,
                      default_severity_threshold: event.target.value,
                    })
                  }
                />
              </FormField>
              <div className="md:col-span-2">
                <Button type="submit" disabled={busy}>
                  {busy ? "Saving…" : "Save general settings"}
                </Button>
              </div>
            </form>
          </TabPanel>

          <TabPanel value="execution">
            <form
              onSubmit={(event) => {
                event.preventDefault();
                void saveSection("execution");
              }}
              className="grid gap-gutter-md md:grid-cols-2"
            >
              <FormField id="set-concurrency" label="Default concurrency">
                <Input
                  id="set-concurrency"
                  type="number"
                  min="1"
                  max="32"
                  value={execution.default_concurrency}
                  onChange={(event) =>
                    setExecution({ ...execution, default_concurrency: event.target.value })
                  }
                />
              </FormField>
              <FormField id="set-timeout" label="Default timeout (seconds)">
                <Input
                  id="set-timeout"
                  type="number"
                  min="1"
                  max="600"
                  step="0.1"
                  value={execution.default_timeout_seconds}
                  onChange={(event) =>
                    setExecution({
                      ...execution,
                      default_timeout_seconds: event.target.value,
                    })
                  }
                />
              </FormField>
              <FormField id="set-retries" label="Provider max retries">
                <Input
                  id="set-retries"
                  type="number"
                  min="0"
                  max="10"
                  value={execution.provider_max_retries}
                  onChange={(event) =>
                    setExecution({ ...execution, provider_max_retries: event.target.value })
                  }
                />
              </FormField>
              <FormField id="set-repetitions" label="Default repetitions">
                <Input
                  id="set-repetitions"
                  type="number"
                  min="1"
                  max="10"
                  value={execution.default_repetitions}
                  onChange={(event) =>
                    setExecution({ ...execution, default_repetitions: event.target.value })
                  }
                />
              </FormField>
              <FormField id="set-max-import" label="Max dataset import bytes">
                <Input
                  id="set-max-import"
                  type="number"
                  min="1024"
                  max="50000000"
                  value={execution.max_import_bytes}
                  onChange={(event) =>
                    setExecution({ ...execution, max_import_bytes: event.target.value })
                  }
                />
              </FormField>
              <div className="flex flex-col gap-gutter-sm md:col-span-2">
                <label className="flex items-center gap-gutter-sm font-body text-body-md">
                  <input
                    type="checkbox"
                    checked={execution.allow_private_endpoints}
                    onChange={(event) =>
                      setExecution({
                        ...execution,
                        allow_private_endpoints: event.target.checked,
                      })
                    }
                    className="accent-primary"
                  />
                  Allow private network endpoints
                </label>
                <label className="flex items-center gap-gutter-sm font-body text-body-md">
                  <input
                    type="checkbox"
                    checked={execution.enforce_hard_gates}
                    onChange={(event) =>
                      setExecution({
                        ...execution,
                        enforce_hard_gates: event.target.checked,
                      })
                    }
                    className="accent-primary"
                  />
                  Enforce hard gates during evaluation
                </label>
                <label className="flex items-center gap-gutter-sm font-body text-body-md">
                  <input
                    type="checkbox"
                    checked={execution.require_trace_redaction}
                    onChange={(event) =>
                      setExecution({
                        ...execution,
                        require_trace_redaction: event.target.checked,
                      })
                    }
                    className="accent-primary"
                  />
                  Require redaction for ingested traces
                </label>
              </div>
              <div className="md:col-span-2">
                <Button type="submit" disabled={busy}>
                  {busy ? "Saving…" : "Save execution settings"}
                </Button>
              </div>
            </form>
          </TabPanel>

          <TabPanel value="notifications">
            <form
              onSubmit={(event) => {
                event.preventDefault();
                void saveSection("notifications");
              }}
              className="grid gap-gutter-md md:grid-cols-2"
            >
              <div className="flex flex-col gap-gutter-sm md:col-span-2">
                <label className="flex items-center gap-gutter-sm font-body text-body-md">
                  <input
                    type="checkbox"
                    checked={notifications.notify_on_gate_failure}
                    onChange={(event) =>
                      setNotifications({
                        ...notifications,
                        notify_on_gate_failure: event.target.checked,
                      })
                    }
                    className="accent-primary"
                  />
                  Notify on release gate failure
                </label>
                <label className="flex items-center gap-gutter-sm font-body text-body-md">
                  <input
                    type="checkbox"
                    checked={notifications.notify_on_security_finding}
                    onChange={(event) =>
                      setNotifications({
                        ...notifications,
                        notify_on_security_finding: event.target.checked,
                      })
                    }
                    className="accent-primary"
                  />
                  Notify on new security findings
                </label>
                <label className="flex items-center gap-gutter-sm font-body text-body-md">
                  <input
                    type="checkbox"
                    checked={notifications.notify_on_review_assigned}
                    onChange={(event) =>
                      setNotifications({
                        ...notifications,
                        notify_on_review_assigned: event.target.checked,
                      })
                    }
                    className="accent-primary"
                  />
                  Notify when a review is assigned
                </label>
              </div>
              <FormField id="set-digest" label="Digest frequency">
                <Select
                  id="set-digest"
                  value={notifications.digest_frequency}
                  onChange={(event) =>
                    setNotifications({
                      ...notifications,
                      digest_frequency: event.target.value,
                    })
                  }
                >
                  <option value="off">Off</option>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                </Select>
              </FormField>
              <FormField id="set-alert-email" label="Alert email">
                <Input
                  id="set-alert-email"
                  type="email"
                  value={notifications.alert_email}
                  onChange={(event) =>
                    setNotifications({
                      ...notifications,
                      alert_email: event.target.value,
                    })
                  }
                  placeholder="qa-team@example.com"
                />
              </FormField>
              <FormField
                id="set-slack"
                label="Slack webhook env var"
                className="md:col-span-2"
                hint="Env var name only; secrets are never stored in workspace settings."
              >
                <Input
                  id="set-slack"
                  value={notifications.slack_webhook_env_var}
                  onChange={(event) =>
                    setNotifications({
                      ...notifications,
                      slack_webhook_env_var: event.target.value,
                    })
                  }
                  placeholder="SLACK_WEBHOOK_URL"
                />
              </FormField>
              <div className="md:col-span-2">
                <Button type="submit" disabled={busy}>
                  {busy ? "Saving…" : "Save notification settings"}
                </Button>
              </div>
            </form>
          </TabPanel>

          <TabPanel value="providers">
            {providers.length === 0 ? (
              <EmptyState
                compact
                title="No provider credentials configured"
                description="Provider credential environment variables will be detected automatically."
              />
            ) : (
              <div className="scrollbar-subtle overflow-x-auto">
                <table className="w-full min-w-[560px] text-left">
                  <caption className="sr-only">Provider credentials</caption>
                  <thead>
                    <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                      <th scope="col" className="px-gutter-sm py-gutter-sm">Provider</th>
                      <th scope="col" className="px-gutter-sm py-gutter-sm">Env var</th>
                      <th scope="col" className="px-gutter-sm py-gutter-sm">Status</th>
                      <th scope="col" className="px-gutter-sm py-gutter-sm">Message</th>
                    </tr>
                  </thead>
                  <tbody>
                    {providers.map((provider) => (
                      <tr
                        key={String(provider.provider_type)}
                        className="border-b border-outline-variant/60 font-body text-body-sm"
                      >
                        <td className="px-gutter-sm py-gutter-sm font-label text-label-md">
                          {titleCase(String(provider.provider_type))}
                        </td>
                        <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm">
                          {provider.credential_env_var || "—"}
                        </td>
                        <td className="px-gutter-sm py-gutter-sm">
                          <Badge variant={provider.configured ? "success" : "warning"}>
                            {provider.configured ? "Configured" : "Missing"}
                          </Badge>
                        </td>
                        <td className="px-gutter-sm py-gutter-sm text-on-surface-variant">
                          {provider.message}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </TabPanel>

          <TabPanel value="users">
            <UsersRolesPanel roles={roles} />
          </TabPanel>

          <TabPanel value="api-keys">
            <div className="flex flex-col gap-gutter-lg">
              <form onSubmit={createKey} className="grid gap-gutter-md md:grid-cols-[1fr_200px_auto] md:items-end">
                <FormField id="key-name" label="Key name" required>
                  <Input
                    id="key-name"
                    value={keyName}
                    onChange={(event) => setKeyName(event.target.value)}
                    placeholder="CI benchmark runner"
                    required
                  />
                </FormField>
                <FormField id="key-scope" label="Scope">
                  <Select
                    id="key-scope"
                    value={keyScope}
                    onChange={(event) => setKeyScope(event.target.value)}
                  >
                    <option value="viewer">Viewer (read only)</option>
                    <option value="qa_engineer">QA Engineer</option>
                    <option value="security_reviewer">Security Reviewer</option>
                    <option value="admin">Admin (full access)</option>
                  </Select>
                </FormField>
                <Button type="submit" disabled={busy}>
                  {busy ? "Creating…" : "Create API key"}
                </Button>
              </form>

              {createdSecret ? (
                <div
                  role="status"
                  className="rounded border border-warning/40 bg-warning-container p-gutter-md font-body text-body-sm text-on-warning-container"
                >
                  <p className="font-label text-label-md">
                    New key{createdSecret.name ? `: ${createdSecret.name}` : ""}
                  </p>
                  <p className="mt-1">
                    {createdSecret.warning ||
                      "Store this API key now. It is only shown once and cannot be recovered."}
                  </p>
                  <pre className="mt-2 select-all overflow-x-auto whitespace-pre-wrap rounded border border-outline-variant bg-surface-container-lowest p-gutter-sm font-mono text-mono-sm text-on-surface">
                    {createdSecret.secret}
                  </pre>
                  <div className="mt-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => setCreatedSecret(null)}
                    >
                      Dismiss
                    </Button>
                  </div>
                </div>
              ) : null}

              {keys.loading && !keys.data ? (
                <p className="font-body text-body-sm text-on-surface-variant">
                  Loading API keys…
                </p>
              ) : keys.error && !keys.data ? (
                <p role="alert" className="font-body text-body-sm text-error">
                  {keys.error}
                </p>
              ) : apiKeys.length === 0 ? (
                <EmptyState
                  compact
                  title="No API keys created"
                  description="Create a scoped API key for automation and CI workflows."
                />
              ) : (
                <div className="scrollbar-subtle overflow-x-auto">
                  <table className="w-full min-w-[680px] text-left">
                    <caption className="sr-only">Workspace API keys</caption>
                    <thead>
                      <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                        <th scope="col" className="px-gutter-sm py-gutter-sm">Name</th>
                        <th scope="col" className="px-gutter-sm py-gutter-sm">Prefix</th>
                        <th scope="col" className="px-gutter-sm py-gutter-sm">Scope</th>
                        <th scope="col" className="px-gutter-sm py-gutter-sm">Status</th>
                        <th scope="col" className="px-gutter-sm py-gutter-sm">Created</th>
                        <th scope="col" className="px-gutter-sm py-gutter-sm">Last used</th>
                        <th scope="col" className="px-gutter-sm py-gutter-sm">Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {apiKeys.map((key) => (
                        <tr
                          key={String(key.id)}
                          className="border-b border-outline-variant/60 font-body text-body-sm"
                        >
                          <td className="px-gutter-sm py-gutter-sm font-label text-label-md">
                            {key.name}
                          </td>
                          <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm">
                            {key.prefix || "—"}
                          </td>
                          <td className="px-gutter-sm py-gutter-sm">
                            <div className="flex flex-wrap items-center gap-gutter-xs">
                              <span>{ROLE_LABELS[String(key.scope)] ?? key.scope}</span>
                              {key.legacy ? (
                                <Badge variant="warning">Legacy full access</Badge>
                              ) : null}
                            </div>
                          </td>
                          <td className="px-gutter-sm py-gutter-sm">
                            <Badge variant={key.status === "active" ? "success" : "neutral"}>
                              {titleCase(String(key.status || "active"))}
                            </Badge>
                          </td>
                          <td className="px-gutter-sm py-gutter-sm text-on-surface-variant">
                            {formatDate(key.created_at)}
                          </td>
                          <td className="px-gutter-sm py-gutter-sm text-on-surface-variant">
                            {key.last_used_at ? formatDate(key.last_used_at) : "Never"}
                          </td>
                          <td className="px-gutter-sm py-gutter-sm">
                            {key.status === "active" ? (
                              <Button
                                size="sm"
                                variant="ghost"
                                disabled={busy}
                                onClick={() => void revokeKey(key)}
                              >
                                Revoke
                              </Button>
                            ) : (
                              <span className="text-on-surface-variant">Revoked</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </TabPanel>

          <TabPanel value="audit">
            <div className="flex flex-col gap-gutter-md">
              <div className="grid gap-gutter-md md:grid-cols-2">
                <FormField id="audit-search" label="Search audit events">
                  <Input
                    id="audit-search"
                    type="search"
                    value={auditSearch}
                    onChange={(event) => setAuditSearch(event.target.value)}
                    placeholder="Actor, action, detail"
                  />
                </FormField>
                <FormField id="audit-action" label="Action">
                  <Select
                    id="audit-action"
                    value={auditAction}
                    onChange={(event) => setAuditAction(event.target.value)}
                  >
                    <option value="">All actions</option>
                    <option value="settings">Settings</option>
                    <option value="api_key">API keys</option>
                    <option value="experiment">Experiments</option>
                    <option value="dataset">Datasets</option>
                    <option value="test_suite">Test suites</option>
                    <option value="security">Security findings</option>
                    <option value="release_gate">Release gates</option>
                    <option value="human_review">Human reviews</option>
                  </Select>
                </FormField>
              </div>

              {logs.loading && !logs.data ? (
                <p className="font-body text-body-sm text-on-surface-variant">
                  Loading audit log…
                </p>
              ) : logs.error && !logs.data ? (
                <p role="alert" className="font-body text-body-sm text-error">
                  {logs.error}
                </p>
              ) : (
                <div className="scrollbar-subtle overflow-x-auto">
                  <table className="w-full min-w-[760px] text-left">
                    <caption className="sr-only">Audit log</caption>
                    <thead>
                      <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                        <th scope="col" className="px-gutter-sm py-gutter-sm">Action</th>
                        <th scope="col" className="px-gutter-sm py-gutter-sm">Detail</th>
                        <th scope="col" className="px-gutter-sm py-gutter-sm">Actor</th>
                        <th scope="col" className="px-gutter-sm py-gutter-sm">Created</th>
                      </tr>
                    </thead>
                    <tbody>
                      {auditItems.length === 0 ? (
                        <tr>
                          <td
                            colSpan={4}
                            className="px-gutter-sm py-gutter-lg font-body text-body-sm text-on-surface-variant"
                          >
                            No audit events match the current filters.
                          </td>
                        </tr>
                      ) : (
                        auditItems.map((entry) => (
                          <tr
                            key={String(entry.id)}
                            className="border-b border-outline-variant/60 align-top font-body text-body-sm"
                          >
                            <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm">
                              {entry.action}
                            </td>
                            <td className="px-gutter-sm py-gutter-sm">{entry.detail}</td>
                            <td className="px-gutter-sm py-gutter-sm text-on-surface-variant">
                              {entry.actor || "system"}
                            </td>
                            <td className="px-gutter-sm py-gutter-sm text-on-surface-variant">
                              {formatDate(entry.created_at)}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </TabPanel>
          </div>
        </Tabs>
      </Card>
    </>
  );
}
