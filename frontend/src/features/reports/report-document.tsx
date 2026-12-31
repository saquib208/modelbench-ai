"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import type { ExecutionRecord, ReportRecord, ReportSection } from "@/lib/types";
import { formatDate, formatPct, titleCase } from "@/lib/format";
import { api } from "@/lib/api";
import { Badge, Button } from "@/components/ui";
import {
  FoldedResponseEvidence,
  ResponseEvidence,
  executionToEvidence,
  type ResponseEvidenceEntry,
} from "./response-evidence";

function renderSectionValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  return JSON.stringify(value);
}

export function ReportSectionView({ section }: { section: ReportSection }) {
  if (Array.isArray(section.entries)) {
    return <ResponseEvidence entries={section.entries as ResponseEvidenceEntry[]} showHeader={false} />;
  }
  if (Array.isArray(section.items) && section.kind !== "bullets") {
    return (
      <dl className="grid gap-x-gutter-xl gap-y-gutter-md sm:grid-cols-2">
        {section.items.map((item, index) => (
          <div key={`${item.label}-${index}`} className="min-w-0">
            <dt className="font-label text-label-sm uppercase text-on-surface-variant">
              {item.label}
            </dt>
            <dd className="mt-gutter-xs break-words font-body text-body-sm text-on-surface">
              {renderSectionValue(item.value)}
            </dd>
          </div>
        ))}
      </dl>
    );
  }
  if (Array.isArray(section.items) && section.kind === "bullets") {
    return (
      <ul className="flex flex-col gap-gutter-xs font-body text-body-sm text-on-surface">
        {section.items.map((item, index) => (
          <li key={index} className="flex gap-gutter-sm">
            <span aria-hidden="true" className="text-on-surface-variant">
              •
            </span>
            <span>{renderSectionValue(item)}</span>
          </li>
        ))}
      </ul>
    );
  }
  if (Array.isArray(section.columns) && Array.isArray(section.rows)) {
    return (
      <div className="scrollbar-subtle overflow-x-auto">
        <table className="w-full text-left">
          <caption className="sr-only">{section.title}</caption>
          <thead>
            <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
              {section.columns.map((column) => (
                <th key={column} scope="col" className="px-gutter-md py-gutter-sm">
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {section.rows.length === 0 ? (
              <tr>
                <td
                  colSpan={section.columns.length}
                  className="px-gutter-md py-gutter-md text-on-surface-variant"
                >
                  No rows recorded.
                </td>
              </tr>
            ) : (
              section.rows.map((row, rowIndex) => (
                <tr
                  key={rowIndex}
                  className="border-b border-outline-variant/60 font-body text-body-sm"
                >
                  {row.map((cell, cellIndex) => (
                    <td
                      key={cellIndex}
                      className="max-w-md break-words px-gutter-md py-gutter-sm align-top"
                    >
                      {renderSectionValue(cell)}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    );
  }
  return (
    <p className="whitespace-pre-wrap font-body text-body-sm text-on-surface">
      {section.text || "No section content recorded."}
    </p>
  );
}

function ChapterChevron({ open }: { open: boolean }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 16 16"
      fill="none"
      className={`h-4 w-4 shrink-0 text-on-surface-variant transition-transform motion-reduce:transition-none ${
        open ? "rotate-90" : ""
      }`}
    >
      <path
        d="m6 3.5 4.5 4.5L6 12.5"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function Chapter({
  id,
  title,
  meta,
  open,
  onToggle,
  children,
}: {
  id: string;
  title: string;
  meta?: string;
  open: boolean;
  onToggle: () => void;
  children: ReactNode;
}) {
  return (
    <section
      id={`chapter-${id}`}
      className="scroll-mt-28 rounded-md border border-outline-variant bg-surface-container-lowest"
    >
      <button
        type="button"
        aria-expanded={open}
        aria-controls={`chapter-body-${id}`}
        onClick={onToggle}
        className="flex w-full items-center justify-between gap-gutter-md rounded-md px-gutter-lg py-gutter-md text-left hover:bg-surface-container-low/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
      >
        <span className="flex min-w-0 items-center gap-gutter-sm">
          <ChapterChevron open={open} />
          <span className="font-headline text-headline-sm text-on-surface">{title}</span>
        </span>
        {meta ? (
          <span className="shrink-0 font-mono text-mono-sm text-on-surface-variant">
            {meta}
          </span>
        ) : null}
      </button>
      <div id={`chapter-body-${id}`} hidden={!open} className="border-t border-outline-variant p-gutter-lg">
        {children}
      </div>
    </section>
  );
}

function sectionMeta(section: ReportSection): string | undefined {
  if (Array.isArray(section.entries)) return `${section.entries.length} responses`;
  if (Array.isArray(section.rows)) return `${section.rows.length} rows`;
  if (Array.isArray(section.items)) return `${section.items.length} items`;
  return undefined;
}

type ChapterDefinition = {
  id: string;
  title: string;
  meta?: string;
  content: ReactNode;
};

export function ReportDocument({
  report,
  evidenceRows,
  evidenceLoading,
  evidenceError,
  onRetryEvidence,
  onBack,
}: {
  report: ReportRecord;
  evidenceRows: ExecutionRecord[] | null;
  evidenceLoading: boolean;
  evidenceError: string | null;
  onRetryEvidence: () => void;
  onBack: () => void;
}) {
  const sections = useMemo(() => (Array.isArray(report.sections) ? report.sections : []), [report.sections]);
  const evidence = useMemo(
    () => (evidenceRows ?? []).map(executionToEvidence),
    [evidenceRows],
  );
  const embeddedResponses = sections.find((section) => Array.isArray(section.entries));
  const hasLiveEvidence = Boolean(report.experiment_id);

  const chapters: ChapterDefinition[] = useMemo(() => {
    const items: ChapterDefinition[] = [];
    for (const section of sections) {
      if (section.kind === "responses" || Array.isArray(section.entries)) continue;
      items.push({
        id: section.id,
        title: section.title,
        meta: sectionMeta(section),
        content: <ReportSectionView section={section} />,
      });
    }

    const responsesChapter: ChapterDefinition = {
      id: "responses",
      title: "Exact model responses",
      meta: hasLiveEvidence
        ? `${evidence.length} cases`
        : embeddedResponses?.entries?.length
          ? `${embeddedResponses.entries.length} responses`
          : "No responses",
      content: hasLiveEvidence ? (
        evidenceLoading ? (
          <p className="font-body text-body-sm text-on-surface-variant">
            Loading model responses…
          </p>
        ) : evidenceError ? (
          <div
            role="alert"
            className="flex flex-wrap items-center gap-gutter-sm rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-sm font-body text-body-sm text-on-error-container"
          >
            <span>{evidenceError}</span>
            <Button size="sm" variant="secondary" onClick={onRetryEvidence}>
              Retry
            </Button>
          </div>
        ) : evidence.length > 0 ? (
          <FoldedResponseEvidence entries={evidence} idPrefix="report-evidence" />
        ) : (
          <p className="font-body text-body-sm text-on-surface-variant">
            No execution responses recorded for this experiment.
          </p>
        )
      ) : embeddedResponses ? (
        <ReportSectionView section={embeddedResponses} />
      ) : (
        <p className="font-body text-body-sm text-on-surface-variant">
          This report has no case-level responses embedded. Generate an experiment report to
          include exact model outputs.
        </p>
      ),
    };

    const summaryIndex = items.findIndex((chapter) => chapter.id === "summary");
    items.splice(summaryIndex >= 0 ? summaryIndex + 1 : 0, 0, responsesChapter);
    return items;
  }, [sections, evidence, hasLiveEvidence, embeddedResponses, evidenceLoading, evidenceError, onRetryEvidence]);

  const [openChapters, setOpenChapters] = useState<Set<string>>(
    () => new Set(["summary", "responses"]),
  );

  useEffect(() => {
    setOpenChapters(new Set(["summary", "responses"]));
  }, [report.id]);

  function toggleChapter(id: string) {
    setOpenChapters((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function openAndScroll(id: string) {
    setOpenChapters((current) => (current.has(id) ? current : new Set([...current, id])));
    document.getElementById(`chapter-${id}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  const summary = report.summary ?? {};
  const failedCases = evidence.filter((entry) => entry.verdict === "fail").length;
  const notApplicableCount = evidence.reduce(
    (total, entry) =>
      total + (entry.evaluator_feedback ?? []).filter((feedback) => feedback.verdict === "error").length,
    0,
  );
  const executionErrors = evidence.filter((entry) => entry.status === "error").length;
  const allOpen = openChapters.size === chapters.length;

  return (
    <div className="flex flex-col gap-gutter-lg">
      <div className="sticky top-16 z-20 flex flex-wrap items-center justify-between gap-gutter-sm rounded-md border border-outline-variant bg-surface-container-lowest/95 px-gutter-lg py-gutter-sm backdrop-blur-sm">
        <div className="flex min-w-0 items-center gap-gutter-md">
          <button
            type="button"
            onClick={onBack}
            className="shrink-0 rounded px-1 py-0.5 font-label text-label-md text-primary underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            ← All reports
          </button>
          <span className="h-4 w-px bg-outline-variant" aria-hidden="true" />
          <span className="truncate font-label text-label-md text-on-surface">
            {report.title || report.code || "Report"}
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-gutter-sm font-label text-label-sm">
          {(["json", "csv", "md", "pdf"] as const).map((format) => (
            <a
              key={format}
              href={api.reports.exportUrl(report.id, format)}
              download
              className="rounded px-1 py-0.5 text-primary underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              {format.toUpperCase()}
            </a>
          ))}
        </div>
      </div>

      <header className="rounded-md border border-outline-variant bg-surface-container-lowest p-gutter-xl">
        <div className="flex flex-wrap items-center gap-gutter-sm font-body text-body-sm text-on-surface-variant">
          <Badge variant="outline">{titleCase(report.report_type || "report")}</Badge>
          <span className="font-mono text-mono-sm">{report.code}</span>
          <span>Generated {formatDate(report.created_at)}</span>
          {report.created_by ? <span>by {report.created_by}</span> : null}
        </div>
        <h1 className="mt-gutter-sm font-display text-display-lg text-on-surface">
          {report.title || report.code || "Report"}
        </h1>
        <p className="mt-gutter-xs font-body text-body-md text-on-surface-variant">
          Fold any chapter to focus on what matters. Model responses open case by case.
        </p>

        <dl className="mt-gutter-lg grid grid-cols-2 gap-gutter-md border-t border-outline-variant pt-gutter-lg md:grid-cols-5">
          <div>
            <dt className="font-label text-label-sm uppercase text-on-surface-variant">Outcome</dt>
            <dd className="mt-gutter-xs font-headline text-headline-md text-on-surface">
              {summary.outcome ? titleCase(String(summary.outcome)) : "—"}
            </dd>
          </div>
          <div>
            <dt className="font-label text-label-sm uppercase text-on-surface-variant">Quality</dt>
            <dd className="mt-gutter-xs font-headline text-headline-md text-on-surface">
              {formatPct(summary.quality_score ?? summary.quality_score_pct)}
            </dd>
          </div>
          <div>
            <dt className="font-label text-label-sm uppercase text-on-surface-variant">Pass rate</dt>
            <dd className="mt-gutter-xs font-headline text-headline-md text-on-surface">
              {formatPct(summary.pass_rate)}
            </dd>
          </div>
          <div>
            <dt className="font-label text-label-sm uppercase text-on-surface-variant">Executions</dt>
            <dd className="mt-gutter-xs font-headline text-headline-md text-on-surface">
              {summary.executions_completed ?? 0}
              <span className="font-body text-body-md text-on-surface-variant">
                {" "}
                / {summary.executions_total ?? (evidence.length || "—")}
              </span>
            </dd>
          </div>
          <div>
            <dt className="font-label text-label-sm uppercase text-on-surface-variant">
              Failed cases
            </dt>
            <dd
              className={`mt-gutter-xs font-headline text-headline-md ${
                failedCases > 0 ? "text-error" : "text-on-surface"
              }`}
            >
              {failedCases}
              <span className="font-body text-body-md text-on-surface-variant">
                {" "}
                / {evidence.length || "—"}
              </span>
            </dd>
          </div>
        </dl>
        {notApplicableCount > 0 || executionErrors > 0 ? (
          <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
            {notApplicableCount > 0
              ? `${notApplicableCount} evaluator result${notApplicableCount === 1 ? "" : "s"} not applicable (missing reference, context or schema) and excluded from the quality score.`
              : ""}
            {executionErrors > 0
              ? `${executionErrors} execution${executionErrors === 1 ? "" : "s"} returned an error before evaluation.`
              : ""}
          </p>
        ) : null}
      </header>

      <div className="grid grid-cols-1 gap-gutter-lg xl:grid-cols-[220px_minmax(0,1fr)]">
        <nav
          aria-label="Report contents"
          className="scrollbar-subtle h-fit xl:sticky xl:top-40 xl:max-h-[calc(100vh-11rem)] xl:overflow-y-auto"
        >
          <div className="flex items-center justify-between gap-gutter-sm px-gutter-sm pb-gutter-sm">
            <p className="font-label text-label-sm uppercase text-on-surface-variant">Contents</p>
            <button
              type="button"
              onClick={() =>
                setOpenChapters(allOpen ? new Set() : new Set(chapters.map((chapter) => chapter.id)))
              }
              className="rounded px-1 py-0.5 font-label text-label-sm text-primary underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              {allOpen ? "Fold all" : "Unfold all"}
            </button>
          </div>
          <ul className="flex gap-gutter-xs overflow-x-auto pb-gutter-sm xl:flex-col xl:overflow-visible xl:pb-0">
            {chapters.map((chapter) => (
              <li key={chapter.id} className="shrink-0">
                <button
                  type="button"
                  onClick={() => openAndScroll(chapter.id)}
                  className={`flex w-full items-center justify-between gap-gutter-sm rounded px-gutter-sm py-gutter-xs text-left font-body text-body-sm hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                    openChapters.has(chapter.id)
                      ? "bg-primary-soft font-label text-label-md text-primary"
                      : "text-on-surface-variant"
                  }`}
                >
                  <span className="truncate">{chapter.title}</span>
                  {chapter.meta ? (
                    <span className="shrink-0 font-mono text-mono-sm text-on-surface-variant">
                      {chapter.meta}
                    </span>
                  ) : null}
                </button>
              </li>
            ))}
          </ul>
        </nav>

        <div className="flex min-w-0 flex-col gap-gutter-md">
          {chapters.map((chapter) => (
            <Chapter
              key={chapter.id}
              id={chapter.id}
              title={chapter.title}
              meta={chapter.meta}
              open={openChapters.has(chapter.id)}
              onToggle={() => toggleChapter(chapter.id)}
            >
              {chapter.content}
            </Chapter>
          ))}
        </div>
      </div>
    </div>
  );
}
