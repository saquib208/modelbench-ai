"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import type { ExecutionRecord, ReportRecord } from "@/lib/types";
import { formatDate, titleCase } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import { ReportDocument } from "./report-document";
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

export function ReportsScreen() {
  const { data, error, loading, reload } = useApi(() => api.reports.list(), []);
  const experiments = useApi(() => api.experiments.list({ limit: 50 }), []);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [selected, setSelected] = useState<ReportRecord | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [evidenceRows, setEvidenceRows] = useState<ExecutionRecord[] | null>(null);
  const [evidenceLoading, setEvidenceLoading] = useState(false);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [evidenceRetry, setEvidenceRetry] = useState(0);
  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState({
    title: "",
    reportType: "executive",
    source: "portfolio",
    experimentId: "",
  });

  const items = Array.isArray(data) ? data : [];
  const reportTypes = useMemo(
    () => Array.from(new Set(items.map((item) => item.report_type).filter(Boolean))),
    [items],
  );
  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return items.filter((item) => {
      if (typeFilter !== "all" && item.report_type !== typeFilter) return false;
      if (!query) return true;
      return `${item.title} ${item.code ?? ""} ${item.report_type}`.toLowerCase().includes(query);
    });
  }, [items, search, typeFilter]);

  async function openReport(report: ReportRecord) {
    setSelected(report);
    setDetailError(null);
    try {
      const detail = await api.reports.get(report.id);
      setSelected(detail);
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : "Could not load report detail");
    }
  }

  useEffect(() => {
    if (selected || items.length === 0) return;
    const requested = new URLSearchParams(window.location.search).get("report_id");
    const match = requested ? items.find((item) => item.id === requested) : null;
    if (match) void openReport(match);
  }, [items, selected]);

  useEffect(() => {
    const experimentId = selected?.experiment_id;
    if (!experimentId) {
      setEvidenceRows(null);
      setEvidenceError(null);
      setEvidenceLoading(false);
      return;
    }
    let cancelled = false;
    setEvidenceLoading(true);
    setEvidenceError(null);
    api.experiments
      .executions(experimentId)
      .then((rows) => {
        if (!cancelled) setEvidenceRows(rows);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setEvidenceError(
            err instanceof Error ? err.message : "Could not load model responses",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setEvidenceLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selected?.id, selected?.experiment_id, evidenceRetry]);

  async function createReport(event: React.FormEvent) {
    event.preventDefault();
    if (createForm.source === "experiment" && !createForm.experimentId) {
      setMessage("Select an experiment to generate its report.");
      return;
    }
    setBusy(true);
    setMessage(null);
    try {
      const created =
        createForm.source === "experiment"
          ? await api.experiments.createReport(createForm.experimentId, {
              title: createForm.title.trim() || undefined,
            })
          : await api.reports.create({
              reportType: createForm.reportType,
              title: createForm.title.trim() || undefined,
            });
      await reload();
      setShowCreate(false);
      setCreateForm({ title: "", reportType: "executive", source: "portfolio", experimentId: "" });
      setMessage(
        createForm.source === "experiment"
          ? "Detailed experiment report generated with exact model responses."
          : "Portfolio report generated.",
      );
      await openReport(created);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Report generation failed");
    } finally {
      setBusy(false);
    }
  }

  async function deleteReport(report: ReportRecord) {
    if (!window.confirm(`Delete report "${report.title}"?`)) return;
    setBusy(true);
    setMessage(null);
    try {
      await api.reports.remove(report.id);
      if (selected?.id === report.id) setSelected(null);
      setMessage("Report deleted.");
      await reload();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Delete failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return <div className="font-body text-body-md text-on-surface-variant">Loading reports…</div>;
  }
  if (error) {
    return <ErrorState title="Could not load reports" description={error} action={<Button onClick={() => void reload()}>Retry</Button>} />;
  }

  return (
    <>
      <PageHeader
        title="Reports Library"
        description="Generate, audit, and export executive AI quality, security, and release-readiness reports."
        actions={<PermissionButton permission="reports:write" onClick={() => setShowCreate(v => !v)}>{showCreate ? "Close" : "Generate report"}</PermissionButton>}
      />
      {message ? (
        <p role="status" className="rounded border border-outline-variant bg-surface-container-lowest px-gutter-md py-gutter-sm font-body text-body-sm text-on-surface">
          {message}
        </p>
      ) : null}

      {showCreate ? (
        <Card>
          <h2 className="mb-4 font-headline text-headline-sm">Generate report</h2>
          <p className="mb-gutter-md font-body text-body-sm text-on-surface-variant">
            Experiment reports include scores, evaluator rationale, and exact model responses.
          </p>
          <form onSubmit={createReport} className="grid gap-gutter-md md:grid-cols-2">
            <FormField id="report-source" label="Report source">
              <Select
                id="report-source"
                value={createForm.source}
                onChange={(event) =>
                  setCreateForm({ ...createForm, source: event.target.value })
                }
              >
                <option value="experiment">Experiment (detailed responses)</option>
                <option value="portfolio">Portfolio (executive summary)</option>
              </Select>
            </FormField>
            {createForm.source === "experiment" ? (
              <FormField id="report-experiment" label="Experiment">
                <Select
                  id="report-experiment"
                  value={createForm.experimentId}
                  onChange={(event) =>
                    setCreateForm({ ...createForm, experimentId: event.target.value })
                  }
                >
                  <option value="">Select an experiment</option>
                  {(experiments.data ?? []).map((experiment) => (
                    <option key={experiment.id} value={experiment.id}>
                      {experiment.name} ({experiment.status})
                    </option>
                  ))}
                </Select>
              </FormField>
            ) : (
              <FormField id="report-type" label="Report type">
                <Select
                  id="report-type"
                  value={createForm.reportType}
                  onChange={(event) =>
                    setCreateForm({ ...createForm, reportType: event.target.value })
                  }
                >
                  <option value="executive">Executive</option>
                  <option value="technical">Technical</option>
                  <option value="security">Security</option>
                  <option value="release">Release readiness</option>
                </Select>
              </FormField>
            )}
            <FormField id="report-title" label="Report title (optional)">
              <Input
                id="report-title"
                value={createForm.title}
                onChange={(event) => setCreateForm({ ...createForm, title: event.target.value })}
                placeholder="Leave blank for an automatic title"
              />
            </FormField>
            <div className="flex items-end md:col-span-2">
              <PermissionButton permission="reports:write"
                type="submit"
                disabled={busy || (createForm.source === "experiment" && !createForm.experimentId)}
              >
                {busy ? "Generating…" : "Generate report"}
              </PermissionButton>
            </div>
          </form>
        </Card>
      ) : null}

      {!selected ? (
      <Card padding="none" className="overflow-hidden">
        <div className="flex flex-col gap-gutter-md border-b border-outline-variant p-gutter-md lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h2 className="font-headline text-headline-sm">Reports</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              {filtered.length} of {items.length} reports
            </p>
          </div>
          <div className="flex flex-wrap items-end gap-gutter-sm">
            <FormField id="report-search" label="Search reports">
              <Input
                id="report-search"
                type="search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Title, code, type"
                className="min-w-56"
              />
            </FormField>
            <FormField id="report-type-filter" label="Type">
              <Select
                id="report-type-filter"
                value={typeFilter}
                onChange={(event) => setTypeFilter(event.target.value)}
              >
                <option value="all">All types</option>
                {reportTypes.map((type) => (
                  <option key={type} value={type}>{titleCase(type)}</option>
                ))}
              </Select>
            </FormField>
          </div>
        </div>

        {items.length === 0 ? (
          <div className="p-6">
            <EmptyState
              title="No reports yet"
              description="Generate a portfolio report or run an experiment with report generation enabled."
              action={<PermissionButton permission="reports:write" onClick={() => setShowCreate(true)}>Generate report</PermissionButton>}
            />
          </div>
        ) : filtered.length === 0 ? (
          <div className="p-6">
            <EmptyState compact title="No matching reports" description="Adjust the search or type filter." />
          </div>
        ) : (
          <div className="scrollbar-subtle overflow-x-auto">
            <table className="w-full min-w-[820px] text-left">
              <caption className="sr-only">Generated reports</caption>
              <thead>
                <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                  <th scope="col" className="px-gutter-md py-gutter-sm">Report</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Type</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Status</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Sections</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Created</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Exports</th>
                  <th scope="col" className="px-gutter-md py-gutter-sm">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((report) => (
                  <tr key={report.id} className="border-b border-outline-variant/60 font-body text-body-sm hover:bg-surface-container-low/50">
                    <td className="px-gutter-md py-gutter-md">
                      <button
                        type="button"
                        onClick={() => void openReport(report)}
                        className="text-left font-label text-label-md text-on-surface underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                      >
                        {report.title || report.code || "Untitled report"}
                      </button>
                      <div className="font-mono text-mono-sm text-on-surface-variant">{report.code || report.id.slice(0, 8)}</div>
                    </td>
                    <td className="px-gutter-md py-gutter-md">{titleCase(report.report_type || "experiment")}</td>
                    <td className="px-gutter-md py-gutter-md">
                      <Badge variant={report.status === "ready" || report.status === "published" ? "success" : "neutral"}>
                        {titleCase(report.status || "ready")}
                      </Badge>
                    </td>
                    <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                      {report.section_count ?? report.sections?.length ?? "—"}
                    </td>
                    <td className="px-gutter-md py-gutter-md text-on-surface-variant">{formatDate(report.created_at)}</td>
                    <td className="px-gutter-md py-gutter-md">
                      <div className="flex flex-wrap gap-gutter-sm">
                        {(["json", "csv", "md", "pdf"] as const).map((format) => (
                          <a
                            key={format}
                            className="font-label text-label-sm text-primary underline"
                            href={api.reports.exportUrl(report.id, format)}
                            download
                          >
                            {format.toUpperCase()}
                          </a>
                        ))}
                      </div>
                    </td>
                    <td className="px-gutter-md py-gutter-md">
                      <div className="flex flex-wrap gap-gutter-xs">
                        <Button size="sm" variant="secondary" onClick={() => void openReport(report)}>View</Button>
                        <PermissionButton permission="reports:write" size="sm" variant="ghost" disabled={busy} onClick={() => void deleteReport(report)}>Delete</PermissionButton>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      ) : (
        <>
          {detailError ? (
            <p
              role="alert"
              className="rounded border border-error/30 bg-error-container px-gutter-md py-gutter-sm font-body text-body-sm text-on-error-container"
            >
              {detailError}
            </p>
          ) : null}
          <ReportDocument
            key={selected.id}
            report={selected}
            evidenceRows={evidenceRows}
            evidenceLoading={evidenceLoading}
            evidenceError={evidenceError}
            onRetryEvidence={() => setEvidenceRetry((count) => count + 1)}
            onBack={() => {
              setSelected(null);
              setDetailError(null);
            }}
          />
        </>
      )}
    </>
  );
}
