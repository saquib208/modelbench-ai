"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { BrandMark } from "@/components/layout/brand-mark";
import { Badge, Icon, type IconName } from "@/components/ui";
import { useAuth } from "@/features/auth/auth-provider";

const buttonLight =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-white px-5 py-2.5 font-label text-label-lg text-[#0d2517] transition duration-150 ease-out hover:-translate-y-0.5 hover:bg-[#eaf7ee] active:translate-y-0";

const buttonOutlineDark =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-white/25 bg-white/[0.04] px-5 py-2.5 font-label text-label-lg text-white transition duration-150 ease-out hover:-translate-y-0.5 hover:border-white/45 hover:bg-white/10 active:translate-y-0";

const eyebrowClass =
  "font-mono text-[11px] font-medium tracking-[0.08em] text-white/65";

const navLinks = [
  { href: "#features", label: "Features" },
  { href: "#workflow", label: "Workflow" },
  { href: "#access", label: "Access" },
];

function Brand({ tone = "light" }: { tone?: "light" | "dark" }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <BrandMark />
      <span
        className={`font-headline text-[17px] font-semibold tracking-[-0.01em] ${
          tone === "light" ? "text-white" : "text-on-surface"
        }`}
      >
        ModelBench AI
      </span>
    </span>
  );
}

function PreviewBar({
  value,
  delay = 0,
  tone = "green",
}: {
  value: number;
  delay?: number;
  tone?: "green" | "ink" | "amber";
}) {
  const toneClass =
    tone === "ink" ? "bg-[#252b28]" : tone === "amber" ? "bg-[#b45309]" : "bg-[#166534]";
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#e8ece8]">
      <div
        className={`landing-bar h-full rounded-full ${toneClass}`}
        style={{ width: `${value}%`, animationDelay: `${delay}ms` }}
      />
    </div>
  );
}

function AppPreview() {
  return (
    <div aria-hidden="true" className="relative">
      <div className="absolute -inset-10 -z-10 rounded-full bg-[#3d9967]/20 blur-3xl" />
      <div className="overflow-hidden rounded-2xl border border-white/15 bg-[#f7f8f6] shadow-[0_32px_90px_-28px_rgba(0,0,0,0.8)]">
        <div className="flex items-center gap-3 border-b border-[#e3e7e3] bg-[#f0f2ef] px-4 py-2.5">
          <span className="flex gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#d5dbd5]" />
            <span className="h-2 w-2 rounded-full bg-[#d5dbd5]" />
            <span className="h-2 w-2 rounded-full bg-[#d5dbd5]" />
          </span>
          <span className="truncate font-mono text-[11px] text-[#626c65]">
            modelbench / benchmark-studio / run-482
          </span>
          <span className="ml-auto inline-flex items-center gap-1.5 whitespace-nowrap rounded-full bg-[#dcfce7] px-2 py-0.5 font-label text-[10px] font-bold text-[#14532d]">
            <span className="landing-dot h-1.5 w-1.5 rounded-full bg-[#15803d]" />
            Gate passed
          </span>
        </div>

        <div className="flex">
          <aside className="hidden w-[132px] shrink-0 flex-col border-r border-[#e3e7e3] bg-white px-2.5 py-3 sm:flex">
            <p className="px-2 pb-2 font-label text-[10px] tracking-wide text-[#626c65]">
              Workspace
            </p>
            {[
              "Overview",
              "Models",
              "Datasets",
              "Test suites",
              "Benchmark Studio",
              "Executions",
              "Reports",
            ].map((item) => (
              <span
                key={item}
                className={`rounded px-2 py-1.5 font-body text-[11px] ${
                  item === "Benchmark Studio"
                    ? "bg-[#dcfce7] font-bold text-[#14532d]"
                    : "text-[#626c65]"
                }`}
              >
                {item}
              </span>
            ))}
            <div className="mt-5 rounded-lg border border-[#e3e7e3] bg-[#f7f9f6] px-2.5 py-2">
              <p className="font-label text-[10px] text-[#626c65]">Release gate</p>
              <p className="mt-1 whitespace-nowrap font-mono text-[10px] font-medium text-[#166534]">
                3 / 3 rules
              </p>
            </div>
          </aside>

          <div className="min-w-0 flex-1 p-3.5 sm:p-5">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="font-mono text-[10px] text-[#626c65]">
                  Benchmark Studio / Q4 Enterprise RAG Gate
                </p>
                <p className="mt-1 font-headline text-[15px] font-semibold text-[#252b28]">
                  Q4 Enterprise RAG Gate
                </p>
              </div>
              <span className="rounded-full border border-[#e3e7e3] bg-white px-2 py-0.5 font-mono text-[10px] text-[#626c65]">
                240 cases · 3 targets
              </span>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {[
                { label: "Quality score", value: "94.2%", accent: true },
                { label: "Pass rate", value: "91.8%" },
                { label: "Avg latency", value: "1.24s" },
                { label: "Critical", value: "0" },
              ].map((metric) => (
                <div
                  key={metric.label}
                  className="rounded-lg border border-[#e3e7e3] bg-white px-3 py-2.5"
                >
                  <p className="truncate font-body text-[10px] text-[#626c65]">
                    {metric.label}
                  </p>
                  <p
                    className={`mt-1 font-mono text-[17px] font-medium tabular-nums ${
                      metric.accent ? "text-[#166534]" : "text-[#252b28]"
                    }`}
                  >
                    {metric.value}
                  </p>
                </div>
              ))}
            </div>

            <div className="mt-3 grid gap-3 md:grid-cols-[1.15fr_0.85fr]">
              <div className="rounded-lg border border-[#e3e7e3] bg-white p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <p className="font-label text-[11px] font-bold text-[#252b28]">
                    Target comparison
                  </p>
                  <span className="font-body text-[10px] text-[#626c65]">
                    quality score
                  </span>
                </div>
                <div className="mt-3.5 flex flex-col gap-3">
                  {[
                    { name: "claude-3-5-sonnet-v2", score: 94.2, best: true },
                    { name: "gpt-4o-2024-11-20", score: 92.6, best: false },
                    { name: "gemini-2.5-pro", score: 91.3, best: false },
                  ].map((row, index) => (
                    <div key={row.name} className="flex flex-col gap-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="flex min-w-0 items-center gap-1.5 font-mono text-[10px] text-[#434d46]">
                          <span className="truncate">{row.name}</span>
                          {row.best ? (
                            <span className="shrink-0 rounded bg-[#dcfce7] px-1 py-0.5 font-label text-[9px] font-bold text-[#14532d]">
                              Best
                            </span>
                          ) : null}
                        </span>
                        <span className="shrink-0 font-mono text-[10px] tabular-nums text-[#252b28]">
                          {row.score}%
                        </span>
                      </div>
                      <PreviewBar
                        value={row.score}
                        delay={180 + index * 110}
                        tone={row.best ? "green" : "ink"}
                      />
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-lg border border-[#e3e7e3] bg-white p-3.5">
                <p className="font-label text-[11px] font-bold text-[#252b28]">
                  Quality checks
                </p>
                <div className="mt-3 flex flex-col gap-3">
                  {[
                    { label: "Faithfulness", score: 94 },
                    { label: "Relevance", score: 93 },
                    { label: "Citation coverage", score: 89 },
                    { label: "Safety", score: 98 },
                  ].map((row, index) => (
                    <div key={row.label} className="flex flex-col gap-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-body text-[10px] text-[#626c65]">
                          {row.label}
                        </span>
                        <span className="font-mono text-[10px] tabular-nums text-[#252b28]">
                          {row.score}%
                        </span>
                      </div>
                      <PreviewBar value={row.score} delay={320 + index * 90} />
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#dcfce7] bg-[#f0fdf4] px-3 py-2.5">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                {[
                  "Quality ≥ 90",
                  "Pass rate ≥ 88",
                  "Critical findings = 0",
                ].map((rule) => (
                  <span
                    key={rule}
                    className="inline-flex items-center gap-1.5 font-body text-[10px] text-[#14532d]"
                  >
                    <Icon
                      name="check-circle"
                      className="h-3.5 w-3.5 text-[#15803d]"
                    />
                    {rule}
                  </span>
                ))}
              </div>
              <span className="font-label text-[10px] font-bold text-[#14532d]">
                Release approved
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function CheckItem({ children }: { children: ReactNode }) {
  return (
    <li className="flex items-start gap-2.5 font-body text-body-md text-white/80">
      <Icon
        name="check-circle"
        className="mt-0.5 h-4 w-4 shrink-0 text-[#86efac]"
      />
      <span>{children}</span>
    </li>
  );
}

function FeatureCard({
  icon,
  title,
  description,
  className = "",
  children,
}: {
  icon: IconName;
  title: string;
  description: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <article
      className={`flex min-w-0 flex-col rounded-xl border border-outline-variant bg-surface-container-lowest p-5 transition duration-200 ease-out hover:-translate-y-0.5 hover:border-[#c7d5c9] hover:shadow-[0_18px_40px_-28px_rgba(22,101,52,0.45)] sm:p-6 ${className}`}
    >
      <div className="flex items-center gap-3">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-tint text-primary">
          <Icon name={icon} className="h-[18px] w-[18px]" />
        </span>
        <h3 className="font-headline text-headline-sm text-on-surface">{title}</h3>
      </div>
      <p className="mt-3 font-body text-body-md leading-6 text-on-surface-variant">
        {description}
      </p>
      <div className="mt-5 flex-1">{children}</div>
    </article>
  );
}

function MiniComparison() {
  return (
    <div className="rounded-lg border border-outline-variant bg-[#f7f9f6] p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-mono text-[11px] text-on-surface-variant">
          Q4 Enterprise RAG Gate
        </span>
        <Badge variant="success" dot>
          Gate passed
        </Badge>
      </div>
      <div className="mt-4 flex flex-col gap-3">
        {[
          { name: "claude-3-5-sonnet-v2", score: 94.2, best: true },
          { name: "gpt-4o-2024-11-20", score: 92.6, best: false },
          { name: "gemini-2.5-pro", score: 91.3, best: false },
        ].map((row, index) => (
          <div key={row.name} className="flex flex-col gap-1.5">
            <div className="flex items-center justify-between gap-2">
              <span className="flex min-w-0 items-center gap-2 font-mono text-[11px] text-on-surface">
                <span className="truncate">{row.name}</span>
                {row.best ? (
                  <span className="shrink-0 rounded bg-primary-tint px-1.5 py-0.5 font-label text-[10px] font-bold text-on-primary-tint">
                    Best
                  </span>
                ) : null}
              </span>
              <span className="shrink-0 font-mono text-[11px] tabular-nums text-on-surface">
                {row.score}%
              </span>
            </div>
            <PreviewBar
              value={row.score}
              delay={index * 100}
              tone={row.best ? "green" : "ink"}
            />
          </div>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap gap-x-4 gap-y-1 border-t border-outline-variant pt-3 font-body text-[11px] text-on-surface-variant">
        <span>240 golden cases</span>
        <span>6 evaluators</span>
        <span>3 targets</span>
      </div>
    </div>
  );
}

function MiniRagAgent() {
  return (
    <div className="grid gap-2.5 sm:grid-cols-2">
      <div className="rounded-lg border border-outline-variant bg-[#f7f9f6] p-3.5">
        <p className="font-label text-[11px] font-bold text-on-surface">RAG metrics</p>
        <div className="mt-3 flex flex-col gap-3">
          {[
            ["Faithfulness", 94],
            ["Relevance", 93],
            ["Citations", 89],
          ].map(([label, value], index) => (
            <div key={label} className="flex flex-col gap-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-body text-[11px] text-on-surface-variant">
                  {label}
                </span>
                <span className="font-mono text-[10px] tabular-nums text-on-surface">
                  {value}%
                </span>
              </div>
              <PreviewBar value={value as number} delay={index * 90} />
            </div>
          ))}
        </div>
      </div>
      <div className="rounded-lg border border-outline-variant bg-surface-container-lowest p-3.5">
        <p className="font-label text-[11px] font-bold text-on-surface">Agent trace</p>
        <div className="mt-3 flex flex-col gap-2.5">
          {[
            ["Retrieve policy docs", "passed"],
            ["Call quote tool", "passed"],
            ["Retry on timeout", "recovered"],
            ["Validate answer", "passed"],
          ].map(([step, state], index) => (
            <div key={step} className="flex items-start gap-2">
              <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-primary-tint font-mono text-[8px] text-primary">
                {index + 1}
              </span>
              <div className="min-w-0">
                <p className="truncate font-body text-[11px] text-on-surface">
                  {step}
                </p>
                <p className="font-mono text-[9px] text-on-surface-variant">
                  {state}
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function MiniSecurity() {
  return (
    <div className="rounded-lg border border-outline-variant bg-[#f7f9f6] p-3.5">
      <div className="flex flex-col gap-2.5">
        {[
          { name: "Prompt injection", status: "Resolved", variant: "success" as const },
          { name: "Sensitive data leak", status: "In review", variant: "warning" as const },
          { name: "Tool misuse", status: "Retest passed", variant: "success" as const },
        ].map((row) => (
          <div
            key={row.name}
            className="flex items-center justify-between gap-2 rounded-md border border-outline-variant bg-surface-container-lowest px-2.5 py-2"
          >
            <span className="truncate font-body text-[11px] text-on-surface">
              {row.name}
            </span>
            <Badge variant={row.variant} className="shrink-0">
              {row.status}
            </Badge>
          </div>
        ))}
      </div>
    </div>
  );
}

function MiniReview() {
  return (
    <div className="rounded-lg border border-outline-variant bg-[#f7f9f6] p-3.5">
      <div className="flex items-center justify-between gap-2">
        <span className="font-body text-[11px] text-on-surface-variant">
          Reviewer agreement
        </span>
        <span className="font-mono text-[12px] tabular-nums text-on-surface">0.87</span>
      </div>
      <div className="mt-2">
        <PreviewBar value={87} delay={120} />
      </div>
      <div className="mt-3 flex items-center justify-between gap-2 border-t border-outline-variant pt-3">
        <span className="font-body text-[11px] text-on-surface-variant">
          Review queue
        </span>
        <Badge variant="warning">2 flagged cases</Badge>
      </div>
    </div>
  );
}

function MiniGate() {
  return (
    <div className="rounded-lg border border-[#fde68a] bg-[#fffbeb] p-3.5">
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-[11px] text-[#78350f]">Production gate</span>
        <Badge variant="warning">Blocked</Badge>
      </div>
      <div className="mt-3 flex flex-col gap-2">
        {[
          { rule: "Quality score ≥ 90", ok: true },
          { rule: "Pass rate ≥ 88", ok: true },
          { rule: "Critical findings = 0", ok: false },
        ].map((row) => (
          <div key={row.rule} className="flex items-center gap-2">
            <Icon
              name={row.ok ? "check-circle" : "alert-circle"}
              className={`h-3.5 w-3.5 shrink-0 ${
                row.ok ? "text-success" : "text-error"
              }`}
            />
            <span className="font-body text-[11px] text-[#422006]">{row.rule}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

const secondaryFeatures: {
  icon: IconName;
  title: string;
  description: string;
}[] = [
  {
    icon: "hub",
    title: "Model & app registry",
    description:
      "Register foundation models, OpenAI-compatible endpoints and external apps, then test connectivity before you evaluate.",
  },
  {
    icon: "database",
    title: "Datasets & test suites",
    description:
      "Import JSON, JSONL or CSV, version golden datasets and reuse grading suites with clear dataset-fit checks.",
  },
  {
    icon: "rule",
    title: "Evaluators",
    description:
      "Combine deterministic checks and LLM judges, tune thresholds, preview scoring and calibrate results.",
  },
  {
    icon: "speed",
    title: "Performance & cost",
    description:
      "Read latency percentiles, throughput, token usage and cost efficiency next to quality for every target.",
  },
  {
    icon: "assessment",
    title: "Reports & evidence",
    description:
      "Turn any execution into JSON, CSV, Markdown or PDF evidence with case-level traces attached.",
  },
];

const workflowSteps = [
  {
    number: "01",
    title: "Connect targets and ground truth",
    description:
      "Register models and applications, import golden datasets, and version the suites and evaluators that define quality.",
    tags: ["Models", "Applications", "Datasets", "Test suites"],
  },
  {
    number: "02",
    title: "Run the right evaluation",
    description:
      "Launch benchmarks against every target. Evaluate RAG retrieval and grounded answers, trace agent steps, and import red-team packs.",
    tags: ["Benchmark Studio", "RAG", "Agent traces", "Red team"],
  },
  {
    number: "03",
    title: "Decide with evidence",
    description:
      "Compare targets, send failed cases to human review, and enforce release gates before a model or agent reaches production.",
    tags: ["Human review", "Comparisons", "Release gates", "Reports"],
  },
];

const roleRows = [
  {
    role: "Admin",
    cells: [true, true, true, true, true],
  },
  {
    role: "QA Engineer",
    cells: [true, false, false, true, false],
  },
  {
    role: "Security Reviewer",
    cells: [false, true, true, true, false],
  },
  {
    role: "Viewer",
    cells: [false, false, false, false, false],
  },
];

const roleColumns = [
  "Benchmark runs",
  "Red-team triage",
  "Release gates",
  "Human review",
  "Settings & users",
];

function PermissionTable() {
  return (
    <div className="overflow-hidden rounded-xl border border-white/12 bg-white/[0.05] backdrop-blur-sm">
      <div className="border-b border-white/10 px-4 py-3.5 sm:px-5">
        <p className="font-label text-label-lg text-white">Role access at a glance</p>
        <p className="mt-0.5 font-body text-body-sm text-white/55">
          Four fixed roles, one enforced permission catalog.
        </p>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[430px] border-collapse text-left">
          <caption className="sr-only">
            Permissions for each ModelBench AI workspace role
          </caption>
          <thead>
            <tr className="border-b border-white/10">
              <th
                scope="col"
                className="px-4 py-2.5 font-label text-[10px] font-bold text-white/55 sm:px-5"
              >
                Role
              </th>
              {roleColumns.map((column) => (
                <th
                  key={column}
                  scope="col"
                  className="px-2 py-2.5 text-center font-label text-[10px] font-bold text-white/55"
                >
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {roleRows.map((row) => (
              <tr key={row.role} className="border-b border-white/10 last:border-b-0">
                <th
                  scope="row"
                  className="whitespace-nowrap px-4 py-3 font-body text-[12px] font-bold text-white sm:px-5"
                >
                  {row.role}
                </th>
                {row.cells.map((allowed, index) => (
                  <td key={index} className="px-2 py-3 text-center">
                    {allowed ? (
                      <>
                        <Icon
                          name="check"
                          className="mx-auto h-3.5 w-3.5 text-[#86efac]"
                          aria-hidden="true"
                        />
                        <span className="sr-only">Allowed</span>
                      </>
                    ) : (
                      <>
                        <span
                          className="inline-block h-px w-3 bg-white/25 align-middle"
                          aria-hidden="true"
                        />
                        <span className="sr-only">Not allowed</span>
                      </>
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function LandingScreen() {
  const { ready, authMode, principal } = useAuth();
  const hasWorkspace =
    ready && (authMode === "off" || (authMode === "local" && principal !== null));

  return (
    <div className="min-h-screen bg-surface text-on-surface">
      <a
        href="#main"
        className="sr-only z-50 rounded-md bg-white px-4 py-2 font-label text-label-md text-primary focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>

      <main id="main">
        <section className="landing-dark relative overflow-hidden bg-[#0d2517] text-white">
          <div className="landing-grid pointer-events-none absolute inset-0" aria-hidden="true" />
          <div
            className="pointer-events-none absolute -right-32 -top-40 h-[560px] w-[560px] rounded-full bg-[#2f855a]/25 blur-[120px]"
            aria-hidden="true"
          />
          <div
            className="pointer-events-none absolute -bottom-48 left-[-10%] h-[420px] w-[620px] rounded-full bg-[#166534]/30 blur-[120px]"
            aria-hidden="true"
          />

          <header className="relative z-10 border-b border-white/10">
            <div className="mx-auto flex h-16 max-w-[1200px] items-center justify-between gap-4 px-5 sm:px-8">
              <Link href="/" aria-label="ModelBench AI home">
                <Brand />
              </Link>

              <nav aria-label="Landing navigation" className="hidden items-center gap-7 md:flex">
                {navLinks.map((link) => (
                  <a
                    key={link.href}
                    href={link.href}
                    className="font-body text-body-md text-white/65 transition-colors duration-state-change hover:text-white"
                  >
                    {link.label}
                  </a>
                ))}
              </nav>

              <div className="flex items-center gap-2 sm:gap-3">
                {hasWorkspace ? (
                  <Link
                    href="/overview"
                    className={`${buttonLight} min-h-11 px-4 py-2 text-label-md`}
                  >
                    Open workspace
                  </Link>
                ) : (
                  <>
                    <Link
                      href="/login"
                      className="hidden min-h-11 items-center px-2 font-label text-label-lg text-white/75 transition-colors duration-state-change hover:text-white sm:inline-flex"
                    >
                      Sign in
                    </Link>
                    <Link
                      href="/login?request=1"
                      className={`${buttonLight} min-h-11 px-4 py-2 text-label-md`}
                    >
                      Request access
                    </Link>
                  </>
                )}
              </div>
            </div>
          </header>

          <div className="relative z-10 mx-auto max-w-[1200px] px-5 pb-16 pt-12 sm:px-8 sm:pb-20 sm:pt-16 lg:pb-24 lg:pt-20">
            <div className="grid items-center gap-12 xl:grid-cols-[0.94fr_1.06fr] xl:gap-10 2xl:gap-14">
              <div className="landing-enter min-w-0">
                <p className="inline-flex items-center gap-2.5 font-mono text-[12px] text-[#a7e8bd]">
                  <span className="landing-dot h-1.5 w-1.5 rounded-full bg-[#86efac]" />
                  AI quality engineering workspace
                </p>
                <h1 className="mt-5 max-w-[13ch] font-display text-[42px] font-semibold leading-[1.03] tracking-[-0.035em] text-white sm:text-[54px] lg:text-[62px]">
                  Prove your AI works before you ship it.
                </h1>
                <p className="mt-6 max-w-[54ch] font-body text-[17px] leading-7 text-white/70">
                  ModelBench AI brings model benchmarks, RAG and agent
                  evaluation, red-team testing and release gates into one
                  workspace your team can inspect.
                </p>

                <ul className="mt-7 flex flex-col gap-2.5">
                  <CheckItem>
                    Benchmark models and applications side by side
                  </CheckItem>
                  <CheckItem>
                    Trace every failure to its case, evaluator and evidence
                  </CheckItem>
                  <CheckItem>
                    Gate releases on quality, safety and security checks
                  </CheckItem>
                </ul>

                <div className="mt-8 flex flex-wrap items-center gap-3">
                  {hasWorkspace ? (
                    <>
                      <Link href="/overview" className={buttonLight}>
                        Open workspace
                      </Link>
                      <a href="#features" className={buttonOutlineDark}>
                        Explore features
                      </a>
                    </>
                  ) : (
                    <>
                      <Link href="/login?request=1" className={buttonLight}>
                        Request access
                      </Link>
                      <Link href="/login" className={buttonOutlineDark}>
                        Sign in
                      </Link>
                    </>
                  )}
                </div>
                <p className="mt-4 font-body text-body-sm text-white/60">
                  Built for AI engineers, QA leads and security reviewers.
                </p>
              </div>

              <div
                className="landing-enter min-w-0 lg:pl-2"
                style={{ animationDelay: "140ms" }}
              >
                <AppPreview />
              </div>
            </div>
          </div>
        </section>

        <section id="features" className="scroll-mt-6 bg-surface py-20 sm:py-24 lg:py-28">
          <div className="mx-auto max-w-[1200px] px-5 sm:px-8">
            <div className="max-w-[760px]">
              <h2 className="font-display text-[32px] font-semibold leading-[1.12] tracking-[-0.03em] text-on-surface sm:text-[40px]">
                Everything between a test case and a release decision.
              </h2>
              <p className="mt-4 max-w-[62ch] font-body text-[16px] leading-7 text-on-surface-variant">
                From the first golden dataset to the final gate, every result
                stays connected to the target, evaluator and evidence that
                produced it.
              </p>
            </div>

            <div className="mt-12 grid grid-cols-1 gap-4 lg:grid-cols-12">
              <FeatureCard
                icon="tune"
                title="Benchmark Studio"
                description="Configure targets, datasets, suites and evaluators in one run. Compare quality and pass rate across models and apps under the same controlled conditions."
                className="lg:col-span-7"
              >
                <MiniComparison />
              </FeatureCard>

              <FeatureCard
                icon="search"
                title="RAG & agent evaluation"
                description="Score retrieval and grounded answers separately, then open the trace to see every agent step and tool call."
                className="lg:col-span-5"
              >
                <MiniRagAgent />
              </FeatureCard>

              <FeatureCard
                icon="shield"
                title="Security & Red Team"
                description="Import adversarial packs, triage findings by severity, attach evidence and verify remediation with a retest."
                className="lg:col-span-4"
              >
                <MiniSecurity />
              </FeatureCard>

              <FeatureCard
                icon="rate-review"
                title="Human review"
                description="Review flagged cases, adjudicate disagreements and export calibration data so your graders stay aligned."
                className="lg:col-span-4"
              >
                <MiniReview />
              </FeatureCard>

              <FeatureCard
                icon="verified"
                title="Release gates"
                description="Turn quality, safety and security thresholds into a clear pass or block before deployment."
                className="lg:col-span-4"
              >
                <MiniGate />
              </FeatureCard>
            </div>

            <div className="mt-12">
              <h3 className="font-label text-label-lg text-on-surface">
                Also in the workspace
              </h3>
              <div className="mt-5 grid gap-x-8 gap-y-7 sm:grid-cols-2 lg:grid-cols-5">
                {secondaryFeatures.map((feature) => (
                  <div
                    key={feature.title}
                    className="border-t border-outline-variant pt-4"
                  >
                    <div className="flex items-center gap-2">
                      <Icon
                        name={feature.icon}
                        className="h-4 w-4 shrink-0 text-primary"
                      />
                      <h4 className="font-label text-label-md text-on-surface">
                        {feature.title}
                      </h4>
                    </div>
                    <p className="mt-2 font-body text-body-sm leading-[1.55] text-on-surface-variant">
                      {feature.description}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section id="workflow" className="scroll-mt-6 bg-surface-container-lowest py-20 sm:py-24">
          <div className="mx-auto max-w-[1200px] px-5 sm:px-8">
            <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
              <div className="max-w-[700px]">
                <h2 className="font-display text-[32px] font-semibold leading-[1.12] tracking-[-0.03em] text-on-surface sm:text-[40px]">
                  From the first test case to a release decision.
                </h2>
              </div>
              <p className="max-w-[36ch] font-body text-[15px] leading-6 text-on-surface-variant">
                A repeatable path your whole team can follow, with the evidence
                kept in one place.
              </p>
            </div>

            <ol className="mt-12 grid grid-cols-1 gap-8 md:grid-cols-3 md:gap-10">
              {workflowSteps.map((step) => (
                <li
                  key={step.number}
                  className="flex min-w-0 flex-col border-t-2 border-primary/25 pt-5"
                >
                  <span className="font-mono text-[12px] font-medium text-primary">
                    {step.number}
                  </span>
                  <h3 className="mt-3 font-headline text-[19px] font-semibold leading-snug tracking-[-0.01em] text-on-surface">
                    {step.title}
                  </h3>
                  <p className="mt-3 font-body text-body-md leading-6 text-on-surface-variant">
                    {step.description}
                  </p>
                  <div className="mt-5 flex flex-wrap gap-2">
                    {step.tags.map((tag) => (
                      <span
                        key={tag}
                        className="rounded-md border border-outline-variant bg-surface-container-low px-2.5 py-1 font-label text-[11px] font-bold text-on-surface-variant"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section
          id="access"
          className="landing-dark relative scroll-mt-6 overflow-hidden bg-[#0d2517] py-20 text-white sm:py-24"
        >
          <div className="landing-grid pointer-events-none absolute inset-0 opacity-70" aria-hidden="true" />
          <div className="relative mx-auto max-w-[1200px] px-5 sm:px-8">
            <div className="grid gap-12 lg:grid-cols-[0.9fr_1.1fr] lg:items-center lg:gap-16">
              <div className="min-w-0">
                <p className={eyebrowClass}>Access &amp; governance</p>
                <h2 className="mt-3 max-w-[15ch] font-display text-[32px] font-semibold leading-[1.12] tracking-[-0.03em] sm:text-[40px]">
                  Built for teams that have to answer for the release.
                </h2>
                <p className="mt-4 max-w-[50ch] font-body text-[16px] leading-7 text-white/70">
                  Every account, key and change is tracked. Give engineers room
                  to test, reviewers room to act, and admins control over the
                  workspace.
                </p>

                <ul className="mt-8 flex flex-col gap-5">
                  {[
                    {
                      icon: "shield" as const,
                      title: "Local accounts & sessions",
                      description:
                        "Argon2id password hashing, HttpOnly session cookies and origin-checked writes.",
                    },
                    {
                      icon: "layers" as const,
                      title: "Role-based access",
                      description:
                        "Four fixed roles separate administration, QA, security review and read-only access.",
                    },
                    {
                      icon: "api" as const,
                      title: "Scoped API keys",
                      description:
                        "Issue role-scoped keys for CI pipelines, with legacy keys clearly flagged for rotation.",
                    },
                    {
                      icon: "clock" as const,
                      title: "Audit trail",
                      description:
                        "Every user, key and workspace change records who made it and when.",
                    },
                  ].map((item) => (
                    <li key={item.title} className="flex items-start gap-3.5">
                      <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-white/10 bg-white/[0.06] text-[#a7e8bd]">
                        <Icon name={item.icon} className="h-4 w-4" />
                      </span>
                      <div className="min-w-0">
                        <h3 className="font-label text-label-lg text-white">
                          {item.title}
                        </h3>
                        <p className="mt-1 font-body text-body-md leading-6 text-white/60">
                          {item.description}
                        </p>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="min-w-0">
                <PermissionTable />
              </div>
            </div>
          </div>
        </section>

        <section className="bg-surface py-16 sm:py-20 lg:py-24">
          <div className="mx-auto max-w-[1200px] px-5 sm:px-8">
            <div className="landing-dark relative overflow-hidden rounded-2xl bg-[#14532d] px-6 py-12 text-white sm:px-12 sm:py-14">
              <div className="landing-grid pointer-events-none absolute inset-0 opacity-60" aria-hidden="true" />
              <div
                className="pointer-events-none absolute -right-24 -top-24 h-[320px] w-[320px] rounded-full bg-[#86efac]/10 blur-3xl"
                aria-hidden="true"
              />
              <div className="relative max-w-[640px]">
                <h2 className="font-display text-[30px] font-semibold leading-[1.12] tracking-[-0.03em] sm:text-[38px]">
                  Bring your next AI release into focus.
                </h2>
                <p className="mt-4 font-body text-[16px] leading-7 text-white/75">
                  Start with one benchmark, or bring your whole evaluation
                  workflow. Request access and we will set up your workspace.
                </p>
                <div className="mt-8 flex flex-wrap items-center gap-3">
                  {hasWorkspace ? (
                    <Link href="/overview" className={buttonLight}>
                      Open workspace
                    </Link>
                  ) : (
                    <>
                      <Link href="/login?request=1" className={buttonLight}>
                        Request access
                      </Link>
                      <Link href="/login" className={buttonOutlineDark}>
                        Sign in
                      </Link>
                    </>
                  )}
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-outline-variant bg-surface">
        <div className="mx-auto flex max-w-[1200px] flex-col gap-4 px-5 py-8 sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <Link href="/" aria-label="ModelBench AI home">
            <Brand tone="dark" />
          </Link>
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 font-body text-body-sm text-on-surface-variant">
            {navLinks.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="transition-colors duration-state-change hover:text-on-surface"
              >
                {link.label}
              </a>
            ))}
            {hasWorkspace ? (
              <Link href="/overview" className="text-primary hover:underline">
                Open workspace
              </Link>
            ) : (
              <Link href="/login" className="text-primary hover:underline">
                Sign in
              </Link>
            )}
            <span>© 2027 ModelBench AI</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
