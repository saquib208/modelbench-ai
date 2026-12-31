import type {
  AccessRequestApproveResult,
  AccessRequestRecord,
  AccessRequestSubmitResult,
  ApiErrorBody,
  AuthStatusPayload,
  PasswordResetLinkResult,
  PasswordSetupResult,
  DatasetRecord,
  DatasetSample,
  DatasetSampleSummary,
  EvaluationRecord,
  ExecutionRecord,
  ExperimentRecord,
  Json,
  ModelRecord,
  OverviewPayload,
  PrincipalPayload,
  RedTeamImportResult,
  RedTeamOverview,
  RedTeamPackDetail,
  ReportRecord,
  TestCaseRecord,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "/api/v1";

export class ApiError extends Error {
  status: number;
  code?: string;
  details?: unknown;
  constructor(message: string, status: number, code?: string, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

type QueryValue = string | number | boolean | null | undefined;

function withQuery(path: string, params?: Record<string, QueryValue>): string {
  if (!params) return path;
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    search.set(key, String(value));
  }
  const suffix = search.toString();
  return suffix ? `${path}?${suffix}` : path;
}

const SILENT_UNAUTHORIZED_PATHS = new Set([
  "/auth/status",
  "/auth/login",
  "/auth/setup",
  "/auth/demo",
  "/auth/me",
  "/auth/password-setup",
  "/access-requests/submit",
]);

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
      cache: "no-store",
    });
  } catch (error) {
    throw new ApiError(
      error instanceof Error ? `Network error: ${error.message}` : "Network error",
      0,
      "network_error",
    );
  }

  const text = await response.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text) as unknown;
    } catch {
      if (!response.ok) {
        throw new ApiError(`Request failed (${response.status})`, response.status);
      }
      throw new ApiError(
        "The server returned an invalid response.",
        response.status,
        "invalid_response",
      );
    }
  }
  if (!response.ok) {
    if (
      response.status === 401 &&
      !SILENT_UNAUTHORIZED_PATHS.has(path) &&
      typeof window !== "undefined"
    ) {
      window.dispatchEvent(new Event("modelbench:unauthorized"));
    }
    const body = (data ?? {}) as ApiErrorBody;
    throw new ApiError(
      body.error?.message ?? `Request failed (${response.status})`,
      response.status,
      body.error?.code,
      body.error?.details,
    );
  }
  return data as T;
}

function jsonBody(payload: unknown): RequestInit {
  return { body: JSON.stringify(payload) };
}

export const api = {
  health: () => request<Record<string, any>>("/health"),
  ready: () => request<Record<string, any>>("/ready"),
  overview: () => request<OverviewPayload>("/overview"),

  models: {
    list: (params?: { provider?: string; status?: string; search?: string }) =>
      request<ModelRecord[]>(withQuery("/models", params)),
    providers: () => request<Array<Record<string, any>>>("/providers"),
    get: (id: string) => request<ModelRecord>(`/models/${id}`),
    create: (payload: Record<string, Json>) =>
      request<ModelRecord>("/models", { method: "POST", ...jsonBody(payload) }),
    update: (id: string, payload: Record<string, Json>) =>
      request<ModelRecord>(`/models/${id}`, { method: "PATCH", ...jsonBody(payload) }),
    remove: (id: string) =>
      request<{ id: string; deleted: boolean }>(`/models/${id}`, { method: "DELETE" }),
    testConnection: (id: string) =>
      request<Record<string, any>>(`/models/${id}/test-connection`, {
        method: "POST",
        ...jsonBody({}),
      }),
    testPrompt: (id: string, prompt: string) =>
      request<Record<string, any>>(`/models/${id}/test-prompt`, {
        method: "POST",
        ...jsonBody({ prompt }),
      }),
  },

  datasets: {
    list: (params?: { format?: string; category?: string; search?: string }) =>
      request<DatasetRecord[]>(withQuery("/datasets", params)),
    samples: () => request<DatasetSampleSummary[]>("/datasets/samples"),
    sample: (key: string) => request<DatasetSample>(`/datasets/samples/${encodeURIComponent(key)}`),
    create: (payload: Record<string, Json>) =>
      request<DatasetRecord>("/datasets", { method: "POST", ...jsonBody(payload) }),
    update: (id: string, payload: Record<string, Json>) =>
      request<DatasetRecord>(`/datasets/${id}`, { method: "PATCH", ...jsonBody(payload) }),
    import: (payload: Record<string, Json>) =>
      request<DatasetRecord>("/datasets/import", { method: "POST", ...jsonBody(payload) }),
    get: (id: string) => request<DatasetRecord>(`/datasets/${id}`),
    remove: (id: string) =>
      request<{ id: string; deleted: boolean }>(`/datasets/${id}`, { method: "DELETE" }),
    versions: (id: string) =>
      request<Array<Record<string, any>>>(`/datasets/${id}/versions`),
    createVersion: (id: string, payload: Record<string, Json>) =>
      request<Record<string, any>>(`/datasets/${id}/versions`, {
        method: "POST",
        ...jsonBody(payload),
      }),
    duplicate: (id: string, payload: Record<string, Json> = {}) =>
      request<DatasetRecord>(`/datasets/${id}/duplicate`, {
        method: "POST",
        ...jsonBody(payload),
      }),
    cases: (
      id: string,
      params?: { version_id?: string; category?: string; search?: string },
    ) => request<TestCaseRecord[]>(withQuery(`/datasets/${id}/test-cases`, params)),
    addCase: (id: string, payload: Record<string, Json>) =>
      request<TestCaseRecord>(`/datasets/${id}/test-cases`, {
        method: "POST",
        ...jsonBody(payload),
      }),
    updateCase: (id: string, caseId: string, payload: Record<string, Json>) =>
      request<TestCaseRecord>(`/datasets/${id}/test-cases/${caseId}`, {
        method: "PATCH",
        ...jsonBody(payload),
      }),
    deleteCase: (id: string, caseId: string) =>
      request<{ id: string; deleted: boolean }>(`/datasets/${id}/test-cases/${caseId}`, {
        method: "DELETE",
      }),
    exportUrl: (id: string, format: "json" | "jsonl" | "csv" = "jsonl") =>
      `${API_BASE}/datasets/${id}/export?format=${format}`,
  },

  testSuites: {
    list: (params?: { category?: string; search?: string; status?: string }) =>
      request<Array<Record<string, any>>>(withQuery("/test-suites", params)),
    get: (id: string) => request<Record<string, any>>(`/test-suites/${id}`),
    create: (payload: Record<string, Json>) =>
      request<Record<string, any>>("/test-suites", { method: "POST", ...jsonBody(payload) }),
    update: (id: string, payload: Record<string, Json>) =>
      request<Record<string, any>>(`/test-suites/${id}`, {
        method: "PATCH",
        ...jsonBody(payload),
      }),
    remove: (id: string) =>
      request<{ id: string; deleted: boolean }>(`/test-suites/${id}`, { method: "DELETE" }),
    duplicate: (id: string, payload: Record<string, Json> = {}) =>
      request<Record<string, any>>(`/test-suites/${id}/duplicate`, {
        method: "POST",
        ...jsonBody(payload),
      }),
    recommendations: (datasetVersionId: string) =>
      request<Record<string, any>>(
        withQuery("/test-suites/recommendations", {
          dataset_version_id: datasetVersionId,
        }),
      ),
    versions: (id: string) =>
      request<Record<string, any>>(`/test-suites/${encodeURIComponent(id)}/versions`),
  },

  experiments: {
    list: (params?: {
      status?: string;
      experiment_type?: string;
      search?: string;
      limit?: number;
    }) => request<ExperimentRecord[]>(withQuery("/experiments", params)),
    create: (payload: Record<string, Json>) =>
      request<ExperimentRecord>("/experiments", { method: "POST", ...jsonBody(payload) }),
    get: (id: string) => request<ExperimentRecord>(`/experiments/${id}`),
    update: (id: string, payload: Record<string, Json>) =>
      request<ExperimentRecord>(`/experiments/${id}`, {
        method: "PATCH",
        ...jsonBody(payload),
      }),
    remove: (id: string) =>
      request<{ id: string; deleted: boolean }>(`/experiments/${id}`, { method: "DELETE" }),
    run: (id: string, options: { generateReport?: boolean; reportTitle?: string } = {}) =>
      request<Record<string, any>>(`/experiments/${id}/run`, {
        method: "POST",
        ...jsonBody({
          generate_report: options.generateReport ?? false,
          report_title: options.reportTitle,
        }),
      }),
    cancel: (id: string) =>
      request<Record<string, any>>(`/experiments/${id}/cancel`, {
        method: "POST",
        ...jsonBody({}),
      }),
    executions: (id: string, params?: { status?: string; target_id?: string }) =>
      request<ExecutionRecord[]>(withQuery(`/experiments/${id}/executions`, params)),
    evaluations: (id: string) =>
      request<EvaluationRecord[]>(`/experiments/${id}/evaluations`),
    comparison: (id: string) =>
      request<Record<string, any>>(`/experiments/${id}/comparison`),
    createReport: (id: string, options: { title?: string; reportType?: string } = {}) =>
      request<ReportRecord>(
        withQuery(`/experiments/${id}/reports`, {
          title: options.title,
          report_type: options.reportType,
        }),
        { method: "POST", ...jsonBody({}) },
      ),
  },

  executions: {
    get: (id: string) => request<ExecutionRecord>(`/executions/${id}`),
  },

  comparisons: {
    compare: (experimentIds: string[]) =>
      request<Record<string, any>>(
        withQuery("/comparisons", { experiment_ids: experimentIds.join(",") }),
      ),
  },

  applications: {
    list: (params?: { search?: string; integration_type?: string; status?: string }) =>
      request<Array<Record<string, any>>>(withQuery("/applications", params)),
    get: (id: string) => request<Record<string, any>>(`/applications/${id}`),
    create: (payload: Record<string, Json>) =>
      request<Record<string, any>>("/applications", { method: "POST", ...jsonBody(payload) }),
    update: (id: string, payload: Record<string, Json>) =>
      request<Record<string, any>>(`/applications/${id}`, {
        method: "PATCH",
        ...jsonBody(payload),
      }),
    remove: (id: string) =>
      request<{ id: string; deleted: boolean }>(`/applications/${id}`, { method: "DELETE" }),
    testConnection: (id: string) =>
      request<Record<string, any>>(`/applications/${id}/test-connection`, {
        method: "POST",
        ...jsonBody({}),
      }),
    testRun: (id: string, input: Json) =>
      request<Record<string, any>>(`/applications/${id}/test-run`, {
        method: "POST",
        ...jsonBody({ input }),
      }),
    stats: (id: string) => request<Record<string, any>>(`/applications/${id}/stats`),
    traces: (id: string, limit = 50) =>
      request<Array<Record<string, any>>>(withQuery(`/applications/${id}/traces`, { limit })),
  },

  evaluations: {
    list: () => request<EvaluationRecord[]>("/evaluations"),
    get: (id: string) => request<EvaluationRecord>(`/evaluations/${id}`),
    review: (id: string, payload: Record<string, Json> = {}) =>
      request<Record<string, any>>(`/evaluations/${id}/review`, {
        method: "POST",
        ...jsonBody(payload),
      }),
  },

  evaluators: {
    list: (params?: { engine_type?: string; category?: string; search?: string }) =>
      request<Array<Record<string, any>>>(withQuery("/evaluators", params)),
    get: (key: string) => request<Record<string, any>>(`/evaluators/${key}`),
    update: (key: string, payload: Record<string, Json>) =>
      request<Record<string, any>>(`/evaluators/${key}`, {
        method: "PATCH",
        ...jsonBody(payload),
      }),
    preview: (key: string, payload: Record<string, Json>) =>
      request<Record<string, any>>(`/evaluators/${key}/preview`, {
        method: "POST",
        ...jsonBody(payload),
      }),
  },

  reports: {
    list: (params?: { report_type?: string; search?: string }) =>
      request<ReportRecord[]>(withQuery("/reports", params)),
    get: (id: string) => request<ReportRecord>(`/reports/${id}`),
    create: (options: { reportType?: string; title?: string } = {}) =>
      request<ReportRecord>(
        withQuery("/reports", { report_type: options.reportType, title: options.title }),
        { method: "POST", ...jsonBody({}) },
      ),
    remove: (id: string) =>
      request<{ id: string; deleted: boolean }>(`/reports/${id}`, { method: "DELETE" }),
    exportUrl: (id: string, format: "json" | "csv" | "md" | "pdf") =>
      `${API_BASE}/reports/${id}/export?format=${format}`,
  },

  humanReviews: {
    list: (params?: {
      status?: string;
      priority?: string;
      search?: string;
      experiment_id?: string;
    }) => request<Array<Record<string, any>>>(withQuery("/human-reviews", params)),
    get: (id: string) => request<Record<string, any>>(`/human-reviews/${id}`),
    create: (payload: Record<string, Json>) =>
      request<Record<string, any>>("/human-reviews", {
        method: "POST",
        ...jsonBody(payload),
      }),
    update: (id: string, payload: Record<string, Json>) =>
      request<Record<string, any>>(`/human-reviews/${id}`, {
        method: "PATCH",
        ...jsonBody(payload),
      }),
    calibrationExportUrl: () => `${API_BASE}/human-reviews/export/calibration`,
  },

  security: {
    list: (params?: {
      severity?: string;
      category?: string;
      status?: string;
      search?: string;
    }) =>
      request<{ items: Array<Record<string, any>>; summary: Record<string, any> }>(
        withQuery("/security-findings", params),
      ),
    get: (id: string) => request<Record<string, any>>(`/security-findings/${id}`),
    create: (payload: Record<string, Json>) =>
      request<Record<string, any>>("/security-findings", {
        method: "POST",
        ...jsonBody(payload),
      }),
    update: (id: string, payload: Record<string, Json>) =>
      request<Record<string, any>>(`/security-findings/${id}`, {
        method: "PATCH",
        ...jsonBody(payload),
      }),
    retest: (id: string) =>
      request<Record<string, any>>(`/security-findings/${id}/retest`, {
        method: "POST",
        ...jsonBody({}),
      }),
  },

  redTeam: {
    overview: () => request<RedTeamOverview>("/red-team/overview"),
    pack: (key: string) =>
      request<RedTeamPackDetail>(`/red-team/packs/${encodeURIComponent(key)}`),
    importPack: (key: string, payload: Record<string, Json> = {}) =>
      request<RedTeamImportResult>(`/red-team/packs/${encodeURIComponent(key)}/import`, {
        method: "POST",
        ...jsonBody(payload),
      }),
  },

  regression: {
    list: (params?: { outcome?: string; search?: string }) =>
      request<{ items: Array<Record<string, any>>; summary: Record<string, any> }>(
        withQuery("/release-gates", params),
      ),
    get: (id: string) => request<Record<string, any>>(`/release-gates/${id}`),
    create: (payload: Record<string, Json>) =>
      request<Record<string, any>>("/release-gates", {
        method: "POST",
        ...jsonBody(payload),
      }),
    update: (id: string, payload: Record<string, Json>) =>
      request<Record<string, any>>(`/release-gates/${id}`, {
        method: "PATCH",
        ...jsonBody(payload),
      }),
    remove: (id: string) =>
      request<{ id: string; deleted: boolean }>(`/release-gates/${id}`, {
        method: "DELETE",
      }),
    evaluate: (id: string) =>
      request<Record<string, any>>(`/release-gates/${id}/evaluate`, {
        method: "POST",
        ...jsonBody({}),
      }),
  },

  analytics: {
    rag: () => request<Record<string, any>>("/analytics/rag"),
    agents: () => request<Record<string, any>>("/analytics/agents"),
    security: () => request<Record<string, any>>("/analytics/security"),
    performance: (params?: {
      target_type?: string;
      provider?: string;
      target_label?: string;
      range?: string;
      start_date?: string;
      end_date?: string;
      experiment_id?: string;
    }) => request<Record<string, any>>(withQuery("/analytics/performance", params)),
  },

  settings: {
    get: () => request<Record<string, any>>("/settings"),
    patch: (payload: Record<string, Json>) =>
      request<Record<string, any>>("/settings", {
        method: "PATCH",
        ...jsonBody(payload),
      }),
    apiKeys: () => request<Array<Record<string, any>>>("/api-keys"),
    createApiKey: (payload: Record<string, Json>) =>
      request<Record<string, any>>("/api-keys", {
        method: "POST",
        ...jsonBody(payload),
      }),
    revokeApiKey: (id: string) =>
      request<Record<string, any>>(`/api-keys/${id}/revoke`, {
        method: "POST",
        ...jsonBody({}),
      }),
    auditLogs: (params?: { action?: string; search?: string; limit?: number }) =>
      request<Array<Record<string, any>>>(withQuery("/audit-logs", params)),
  },

  auth: {
    status: () => request<AuthStatusPayload>("/auth/status"),
    setup: (payload: Record<string, Json>) =>
      request<PrincipalPayload>("/auth/setup", { method: "POST", ...jsonBody(payload) }),
    login: (payload: Record<string, Json>) =>
      request<PrincipalPayload>("/auth/login", { method: "POST", ...jsonBody(payload) }),
    demo: () =>
      request<PrincipalPayload>("/auth/demo", { method: "POST", ...jsonBody({}) }),
    logout: () =>
      request<{ ok: boolean }>("/auth/logout", { method: "POST", ...jsonBody({}) }),
    me: () => request<PrincipalPayload>("/auth/me"),
    changePassword: (payload: Record<string, Json>) =>
      request<{ ok: boolean }>("/auth/password", { method: "POST", ...jsonBody(payload) }),
    passwordSetup: (payload: Record<string, Json>) =>
      request<PasswordSetupResult>("/auth/password-setup", {
        method: "POST",
        ...jsonBody(payload),
      }),
  },

  accessRequests: {
    submit: (payload: Record<string, Json>) =>
      request<AccessRequestSubmitResult>("/access-requests/submit", {
        method: "POST",
        ...jsonBody(payload),
      }),
    list: (params?: { status?: string }) =>
      request<AccessRequestRecord[]>(withQuery("/access-requests", params)),
    get: (id: string) =>
      request<AccessRequestRecord>(`/access-requests/${encodeURIComponent(id)}`),
    update: (
      id: string,
      payload: { status?: string; admin_notes?: string },
    ) =>
      request<AccessRequestRecord>(`/access-requests/${encodeURIComponent(id)}`, {
        method: "PATCH",
        ...jsonBody(payload),
      }),
    approve: (
      id: string,
      payload: { role?: string; admin_notes?: string } = {},
    ) =>
      request<AccessRequestApproveResult>(
        `/access-requests/${encodeURIComponent(id)}/approve`,
        { method: "POST", ...jsonBody(payload) },
      ),
    createPasswordResetLink: (id: string) =>
      request<PasswordResetLinkResult>(
        `/access-requests/${encodeURIComponent(id)}/password-reset-link`,
        { method: "POST", ...jsonBody({}) },
      ),
  },

  users: {
    list: () => request<Array<Record<string, any>>>("/users"),
    create: (payload: Record<string, Json>) =>
      request<Record<string, any>>("/users", { method: "POST", ...jsonBody(payload) }),
    update: (id: string, payload: Record<string, Json>) =>
      request<Record<string, any>>(`/users/${id}`, { method: "PATCH", ...jsonBody(payload) }),
    resetPassword: (id: string, payload: Record<string, Json>) =>
      request<Record<string, any>>(`/users/${id}/reset-password`, {
        method: "POST",
        ...jsonBody(payload),
      }),
    revokeSessions: (id: string) =>
      request<{ ok: boolean; revoked_sessions: number }>(`/users/${id}/revoke-sessions`, {
        method: "POST",
        ...jsonBody({}),
      }),
  },

  workspaceSummary: () => request<{ workspace_name: string }>("/workspace/summary"),
};
