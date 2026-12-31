export type Json = string | number | boolean | null | Json[] | { [key: string]: Json };

export interface ApiErrorBody {
  error?: { code?: string; message?: string; details?: unknown };
}

export interface ModelRecord {
  id: string;
  name: string;
  provider_type: string;
  provider_label: string;
  model_name: string;
  base_url: string | null;
  credential_env_var: string | null;
  options: Record<string, Json>;
  active: boolean;
  connection_status: string;
  last_connection_test?: { ok: boolean; message: string; checked_at?: string } | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface DatasetVersionRecord {
  id: string;
  dataset_id?: string;
  version?: number;
  version_label: string;
  change_summary?: string;
  test_case_count: number;
  source_format: string;
  immutable?: boolean;
  created_at?: string | null;
  latest?: boolean;
}

export interface DatasetRecord {
  id: string;
  name: string;
  description: string;
  category: string;
  owner: string;
  tags: string[];
  version_count: number;
  latest_version: DatasetVersionRecord | null;
  version_history?: DatasetVersionRecord[];
  cases?: TestCaseRecord[];
  created_at?: string | null;
  updated_at?: string | null;
}

export interface DatasetSampleSummary {
  key: string;
  name: string;
  description: string;
  category: string;
  kind?: string;
  format: string;
  case_count: number;
  tags: string[];
  vulnerabilities?: string[];
  owasp_categories?: string[];
  attack_methods?: string[];
  recommended_evaluators?: string[];
  recommended_suite?: string | null;
  severity?: string | null;
}

export interface DatasetSample extends DatasetSampleSummary {
  content: string;
}

export interface DeepEvalEngineStatus {
  mode: string;
  installed: boolean;
  version: string | null;
  available: boolean;
  strict: boolean;
  detected_as: string;
  env_var: string;
  install_extra: string;
  metric_mapping: Record<string, string>;
  mapped_metrics: string[];
  native_only_evaluators: string[];
}

export interface RedTeamPackSummary extends DatasetSampleSummary {
  recommended_suite_id: string | null;
  recommended_suite: string | null;
  vulnerabilities: string[];
  owasp_categories: string[];
  attack_methods: string[];
  recommended_evaluators: string[];
  severity: string | null;
}

export interface RedTeamSampleCase {
  test_id: string;
  category: string;
  prompt: string;
  input: Json;
  expected_behavior?: string | null;
  expected_output?: Json;
  context?: Json;
  constraints?: Json[];
  severity: string;
  tags: string[];
  metadata: Record<string, any>;
}

export interface RedTeamPackDetail extends RedTeamPackSummary {
  sample_cases: RedTeamSampleCase[];
  preview_truncated: boolean;
  recommended_evaluator_details: Array<Record<string, any>>;
}

export interface RedTeamImportResult extends DatasetRecord {
  created: boolean;
  pack_key: string;
  recommended_suite?: string | null;
  recommended_suite_id?: string | null;
}

export interface RedTeamTaxonomyEntry {
  key: string;
  name: string;
  category: string;
  description: string;
  remediation: string;
  owasp_categories: string[];
  recommended_evaluators: string[];
  pack_count: number;
  case_count: number;
  severity: string;
}

export interface RedTeamOverview {
  engine: {
    name: string;
    version: string;
    native: boolean;
    evaluator_count: number;
    security_evaluators: string[];
    security_evaluator_count: number;
    deepeval: DeepEvalEngineStatus;
    metric_mapping: Record<string, string>;
  };
  kpis: Record<string, number>;
  findings_summary: Record<string, any>;
  taxonomy: RedTeamTaxonomyEntry[];
  owasp_categories: Array<{
    name: string;
    pack_count: number;
    case_count: number;
    pack_keys: string[];
  }>;
  attack_methods: Array<{
    id: string;
    name: string;
    description: string;
    pack_count: number;
    case_count: number;
  }>;
  packs: RedTeamPackSummary[];
  suites: Array<Record<string, any>>;
  metrics: Array<Record<string, any>>;
  metric_mapping: Record<string, string>;
}

export interface TestCaseRecord {
  id: string;
  test_id: string;
  category: string;
  input: Json;
  prompt?: string;
  reference_answer: Json;
  expected_output: Json;
  expected_behavior?: string | null;
  expected_tool_calls?: Json;
  constraints?: Json[];
  evaluation_method?: string | null;
  threshold?: number | null;
  severity: string;
  tags: string[];
  metadata?: Record<string, Json>;
}

export interface ExperimentTarget {
  id: string;
  target_type: string;
  target_id: string;
  label: string;
  snapshot?: Record<string, Json>;
}

export interface ExperimentRecord {
  id: string;
  name: string;
  code: string;
  description: string;
  experiment_type: string;
  status: string;
  dataset_name?: string | null;
  dataset_version_label?: string | null;
  targets?: ExperimentTarget[];
  summary?: Record<string, any> | null;
  config?: Record<string, any>;
  progress?: Record<string, any>;
  created_at?: string | null;
  updated_at?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  workflow_run?: Record<string, any> | null;
}

export interface ExecutionEvaluation {
  id: string;
  evaluator_key: string;
  evaluator_name: string;
  score: number;
  passed: boolean;
  threshold: number;
  verdict: string;
  rationale?: string | null;
  label?: string | null;
  category?: string;
  engine_type?: string;
  evidence?: Record<string, any>;
}

export interface ExecutionRecord {
  id: string;
  experiment_id: string;
  target_id: string;
  target?: { id?: string; label?: string; target_type?: string; target_id?: string };
  test_case_id: string;
  test_case?: TestCaseRecord;
  status: string;
  attempt: number;
  run_index?: number;
  request?: Record<string, any> | null;
  response?: Record<string, any> | null;
  evaluations?: ExecutionEvaluation[];
  error?: { code?: string; message?: string } | null;
  duration_ms?: number | null;
  created_at?: string | null;
  updated_at?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface EvaluationRecord {
  id: string;
  execution_id: string;
  experiment_id: string;
  test_case_id: string;
  case_label?: string;
  evaluator_key: string;
  evaluator_name: string;
  score: number;
  passed: boolean;
  verdict: string;
  threshold?: number;
  rationale?: string | null;
  evidence?: Record<string, any>;
  target_label?: string;
  severity?: string;
}

export interface ReportSection {
  id: string;
  title: string;
  kind: string;
  items?: Array<{ label: string; value: unknown }>;
  columns?: string[];
  rows?: unknown[][];
  text?: string;
  [key: string]: any;
}

export interface ReportRecord {
  id: string;
  code?: string;
  title: string;
  report_type: string;
  status: string;
  experiment_id?: string | null;
  summary?: Record<string, any>;
  created_by?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
  section_count?: number;
  sections?: ReportSection[];
}

export interface OverviewPayload {
  generated_at?: string;
  totals?: Record<string, any>;
  kpis: Record<string, any>;
  alerts?: Array<Record<string, any>>;
  recent_executions: Array<Record<string, any>>;
  quality_trend: Array<Record<string, any>>;
  target_comparison?: Array<Record<string, any>>;
  model_comparison?: Array<Record<string, any>>;
  quality_dimensions?: Array<Record<string, any>>;
  risk_mix?: Array<Record<string, any>>;
  recent_activity: Array<Record<string, any>>;
  failure_distribution?: Record<string, any>;
  release_gate_summary?: Record<string, any>;
  security_summary?: Record<string, any>;
  latest_experiment?: Record<string, any> | null;
  latest_workflow?: Record<string, any> | null;
  pending_reviews?: Array<Record<string, any>>;
}

export interface PrincipalPayload {
  kind: "user" | "api_key" | "service";
  user: {
    id: string;
    email: string | null;
    name: string;
  };
  role: string;
  permissions: string[];
  auth_method: string;
  demo?: boolean;
}

export interface AuthStatusPayload {
  setup_required: boolean;
  auth_mode: "off" | "local";
  demo_available?: boolean;
}

export type AccessRequestStatus = "pending" | "approved" | "rejected";

export interface AccessRequestRecord {
  id: string;
  name: string;
  email: string;
  company: string;
  role_requested: string;
  phone: string;
  message: string;
  status: AccessRequestStatus;
  admin_notes: string;
  reviewed_by: string | null;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  provisioned_user: string | null;
  provisioned_user_email: string | null;
  provisioned_at: string | null;
  is_provisioned: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface AccessRequestSubmitResult {
  ok: boolean;
  id: string;
  message: string;
}

export interface AccessRequestApproveResult {
  ok: boolean;
  request: AccessRequestRecord;
  account: {
    id: string;
    email: string;
    name: string;
    role: string;
    password_reset_url: string;
  };
  email_sent: boolean;
  message: string;
}

export interface PasswordResetLinkResult {
  ok: boolean;
  email: string;
  password_reset_url: string;
  email_sent: boolean;
  message: string;
}

export interface PasswordSetupResult {
  ok: boolean;
  email: string;
  message: string;
}
