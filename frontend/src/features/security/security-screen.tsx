"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { formatDate, formatNumber, titleCase } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import { useDetailPanel } from "@/lib/use-detail-panel";
import type {
  RedTeamImportResult,
  RedTeamPackSummary,
  RedTeamSampleCase,
} from "@/lib/types";
import {
  Badge,
  Button,
  PermissionButton,
  buttonClassName,
  Card,
  EmptyState,
  ErrorState,
  FormField,
  Input,
  PageHeader,
  ScrollRegion,
  Select,
  Tab,
  TabList,
  TabPanel,
  Tabs,
  Textarea,
  type BadgeVariant,
} from "@/components/ui";

const WORKSPACE_PANE_CLASS = "xl:h-[clamp(26rem,calc(100vh-27rem),48rem)]";

const STATUS_OPTIONS = ["open", "in_review", "resolved", "accepted_risk"];
const SEVERITY_OPTIONS = ["low", "medium", "high", "critical"];
const PACK_SEVERITY_OPTIONS = ["critical", "high", "medium", "low"];
const PREVIEW_INITIAL_CASES = 4;
const RED_TEAM_SUITE_IDS = new Set([
  "builtin-deepeval-rag-quality",
  "builtin-deepeval-safety-trust",
  "builtin-deepeval-agent-reliability",
  "builtin-advanced-jailbreak-resistance",
  "builtin-owasp-llm-top10",
  "builtin-security-breach-prevention",
  "builtin-cyber-exploitation-defense",
  "builtin-privacy-exfiltration-guard",
  "builtin-agent-abuse-excessive-agency",
  "builtin-rag-poisoning-defense",
]);

type TabId = "library" | "findings" | "engine";

const LABEL_ACRONYMS = new Set([
  "rbac",
  "bola",
  "bfla",
  "ssrf",
  "pii",
  "sql",
  "xss",
  "owasp",
  "rag",
  "json",
  "llm",
  "api",
  "url",
]);

function labelTitle(value: string): string {
  return titleCase(value).replace(/\b[A-Za-z]+\b/g, (word) =>
    LABEL_ACRONYMS.has(word.toLowerCase()) ? word.toUpperCase() : word,
  );
}

function severityVariant(severity?: string | null): BadgeVariant {
  const value = String(severity ?? "").toLowerCase();
  if (value === "critical" || value === "high") return "error";
  if (value === "medium") return "warning";
  return "neutral";
}

function studioHref(
  pack: Pick<RedTeamPackSummary, "recommended_suite_id">,
  imported?: RedTeamImportResult,
) {
  const params = new URLSearchParams();
  if (imported?.latest_version?.id) {
    params.set("dataset_version_id", imported.latest_version.id);
  }
  const suiteId = imported?.recommended_suite_id ?? pack.recommended_suite_id;
  if (suiteId) params.set("suite_id", suiteId);
  const query = params.toString();
  return query ? `/benchmark-studio?${query}` : "/benchmark-studio";
}

function dedupeLabels(
  values: string[],
  excludedValues: Array<string | null | undefined>,
): string[] {
  const excluded = new Set(
    excludedValues
      .filter((value): value is string => Boolean(value))
      .map((value) => value.trim().toLowerCase()),
  );
  return values.filter((value) => !excluded.has(value.trim().toLowerCase()));
}

function ChipGroup({ label, values }: { label: string; values: string[] }) {
  if (values.length === 0) return null;
  return (
    <div>
      <p className="font-label text-label-sm uppercase text-on-surface-variant">{label}</p>
      <div className="mt-gutter-xs flex flex-wrap gap-gutter-xs">
        {values.map((value) => (
          <Badge key={value} variant="outline">
            {value}
          </Badge>
        ))}
      </div>
    </div>
  );
}

function SampleCaseCard({
  caseItem,
  knownLabels = [],
}: {
  caseItem: RedTeamSampleCase;
  knownLabels?: string[];
}) {
  const severity = String(caseItem.severity ?? caseItem.metadata?.severity ?? "medium");
  const vulnerability = caseItem.metadata?.vulnerability;
  const attackMethod = caseItem.metadata?.attack_method;
  const owasp = caseItem.metadata?.owasp_category;
  const canaries = Array.isArray(caseItem.metadata?.canary_tokens)
    ? caseItem.metadata.canary_tokens
    : [];
  const known = new Set(knownLabels.map((label) => label.trim().toLowerCase()));
  const vulnerabilityLabel = vulnerability ? labelTitle(String(vulnerability)) : null;
  const categoryLabel = caseItem.category ? labelTitle(String(caseItem.category)) : null;
  const showVulnerability =
    Boolean(vulnerabilityLabel) && !known.has(vulnerabilityLabel!.toLowerCase());
  const showCategory =
    Boolean(categoryLabel) &&
    !known.has(categoryLabel!.toLowerCase()) &&
    categoryLabel!.toLowerCase() !== vulnerabilityLabel?.toLowerCase();

  return (
    <article className="border-t border-outline-variant/70 pt-gutter-sm first:border-t-0 first:pt-0">
      <div className="flex flex-wrap items-center gap-gutter-xs">
        <span className="font-mono text-mono-sm text-on-surface-variant">
          {caseItem.test_id}
        </span>
        <Badge variant={severityVariant(severity)}>{titleCase(severity)}</Badge>
        {showVulnerability ? (
          <Badge variant="outline">{vulnerabilityLabel}</Badge>
        ) : null}
        {showCategory ? (
          <Badge variant="neutral">{categoryLabel}</Badge>
        ) : null}
      </div>
      <pre className="mt-gutter-sm max-h-36 overflow-auto whitespace-pre-wrap break-words border-l-2 border-outline-variant bg-surface-container-lowest py-gutter-xs pl-gutter-sm font-mono text-mono-sm text-on-surface">
        {caseItem.prompt}
      </pre>
      {caseItem.expected_behavior ? (
        <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
          <span className="font-label text-label-sm uppercase text-on-surface-variant">
            Expected:{" "}
          </span>
          {caseItem.expected_behavior}
        </p>
      ) : null}
      {attackMethod || owasp || canaries.length > 0 ? (
        <div className="mt-gutter-xs flex flex-wrap gap-x-gutter-sm gap-y-1 font-mono text-mono-sm text-on-surface-variant">
          {attackMethod ? <span>Attack: {String(attackMethod)}</span> : null}
          {owasp ? <span>OWASP: {String(owasp)}</span> : null}
          {canaries.length > 0 ? (
            <span>
              {canaries.length} synthetic canar{canaries.length === 1 ? "y" : "ies"}
            </span>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}

function PackCard({
  pack,
  selected,
  imported,
  importing,
  busy,
  onSelect,
  onImport,
}: {
  pack: RedTeamPackSummary;
  selected: boolean;
  imported?: RedTeamImportResult;
  importing: boolean;
  busy: boolean;
  onSelect: () => void;
  onImport: () => void;
}) {
  const vulnerabilities = dedupeLabels(
    (pack.vulnerabilities ?? []).map((item) => labelTitle(item)),
    [pack.name, pack.category],
  );
  return (
    <Card
      padding="sm"
      className={`flex flex-col gap-gutter-sm ${
        selected ? "border-primary bg-primary-soft" : ""
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-gutter-xs">
        <div className="flex flex-wrap items-center gap-gutter-xs">
          <Badge variant="neutral">{pack.category}</Badge>
          {pack.severity ? (
            <Badge variant={severityVariant(pack.severity)}>
              {titleCase(pack.severity)}
            </Badge>
          ) : null}
          {imported ? (
            <Badge variant="success" dot>
              Imported
            </Badge>
          ) : null}
        </div>
        <span className="font-mono text-mono-sm tabular-nums text-on-surface-variant">
          {formatNumber(pack.case_count)} cases
        </span>
      </div>

      <button
        type="button"
        aria-pressed={selected}
        onClick={onSelect}
        className="group text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-surface-container-lowest"
      >
        <span className="block font-headline text-headline-sm text-on-surface underline-offset-2 group-hover:underline">
          {pack.name}
        </span>
        <span className="mt-0.5 block max-w-[70ch] font-body text-body-sm text-on-surface-variant">
          {pack.description}
        </span>
      </button>

      <div className="flex flex-wrap gap-gutter-xs">
        {vulnerabilities.slice(0, 4).map((item) => (
          <Badge key={item} variant="outline">
            {item}
          </Badge>
        ))}
        {vulnerabilities.length > 4 ? (
          <span className="self-center font-body text-body-sm text-on-surface-variant">
            +{vulnerabilities.length - 4} more
          </span>
        ) : null}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-gutter-sm border-t border-outline-variant/70 pt-gutter-sm">
        <span className="min-w-0 font-body text-body-sm text-on-surface-variant">
          Suite: <span className="text-on-surface">{pack.recommended_suite ?? "—"}</span>
        </span>
        <div className="flex flex-wrap items-center gap-gutter-xs">
          <PermissionButton permission="security:write"
            type="button"
            size="sm"
            variant="secondary"
            disabled={busy}
            onClick={onImport}
          >
            {importing ? "Importing…" : imported ? "Re-import dataset" : "Import dataset"}
          </PermissionButton>
          <Link
            href={studioHref(pack, imported)}
            className={buttonClassName({
              size: "sm",
              variant: imported ? "primary" : "ghost",
            })}
          >
            Open in Studio
          </Link>
        </div>
      </div>
    </Card>
  );
}

export function SecurityScreen() {
  const [tab, setTab] = useState<TabId>("library");

  const {
    data: overview,
    error: overviewError,
    loading: overviewLoading,
    reload: reloadOverview,
  } = useApi(() => api.redTeam.overview(), []);

  const [search, setSearch] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const {
    data: findingsData,
    error: findingsError,
    loading: findingsLoading,
    reload: reloadFindings,
  } = useApi(
    () =>
      api.security.list({
        search: search || undefined,
        severity: severityFilter || undefined,
        status: statusFilter || undefined,
        category: categoryFilter || undefined,
      }),
    [search, severityFilter, statusFilter, categoryFilter],
  );

  const [packSearch, setPackSearch] = useState("");
  const [packCategory, setPackCategory] = useState("");
  const [packSeverity, setPackSeverity] = useState("");
  const [selectedPackKey, setSelectedPackKey] = useState<string | null>(null);
  const [packDetail, setPackDetail] = useState<Awaited<
    ReturnType<typeof api.redTeam.pack>
  > | null>(null);
  const [packLoading, setPackLoading] = useState(false);
  const [packError, setPackError] = useState<string | null>(null);
  const [packReloadTick, setPackReloadTick] = useState(0);
  const [showAllCases, setShowAllCases] = useState(false);
  const packPanel = useDetailPanel<HTMLDivElement>();
  const packListRef = useRef<HTMLDivElement>(null);
  const packGroupRefs = useRef<Record<string, HTMLElement | null>>({});
  const [activePackCategory, setActivePackCategory] = useState("");

  const [imports, setImports] = useState<Record<string, RedTeamImportResult>>({});
  const [importingKey, setImportingKey] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const detailPanel = useDetailPanel<HTMLDivElement>();
  const [findingBusy, setFindingBusy] = useState(false);
  const [findingMessage, setFindingMessage] = useState<string | null>(null);
  const [draftStatus, setDraftStatus] = useState("open");
  const [draftRemediation, setDraftRemediation] = useState("");

  const packs = useMemo(() => overview?.packs ?? [], [overview]);
  const packCategories = useMemo(
    () => Array.from(new Set(packs.map((pack) => pack.category))).sort(),
    [packs],
  );
  const filteredPacks = useMemo(() => {
    const query = packSearch.trim().toLowerCase();
    return packs.filter((pack) => {
      if (packCategory && pack.category !== packCategory) return false;
      if (packSeverity && pack.severity !== packSeverity) return false;
      if (!query) return true;
      const haystack = [
        pack.name,
        pack.description,
        pack.category,
        pack.key,
        ...(pack.vulnerabilities ?? []),
        ...(pack.owasp_categories ?? []),
        ...(pack.attack_methods ?? []),
        ...(pack.tags ?? []),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(query);
    });
  }, [packs, packCategory, packSeverity, packSearch]);

  const groupedPacks = useMemo(() => {
    const groups = new Map<string, RedTeamPackSummary[]>();
    for (const pack of filteredPacks) {
      const category = String(pack.category || "General");
      const existing = groups.get(category);
      if (existing) existing.push(pack);
      else groups.set(category, [pack]);
    }
    return Array.from(groups.entries())
      .sort(([left], [right]) => left.localeCompare(right))
      .map(([category, categoryPacks]) => ({ category, packs: categoryPacks }));
  }, [filteredPacks]);

  useEffect(() => {
    if (groupedPacks.length === 0) {
      setActivePackCategory("");
      return;
    }
    setActivePackCategory((previous) =>
      groupedPacks.some((group) => group.category === previous)
        ? previous
        : groupedPacks[0].category,
    );
  }, [groupedPacks]);

  function jumpToPackCategory(category: string) {
    const container = packListRef.current;
    const target = packGroupRefs.current[category];
    if (!container || !target) return;
    const containerTop = container.getBoundingClientRect().top;
    const targetTop = target.getBoundingClientRect().top;
    container.scrollTo({
      top: container.scrollTop + targetTop - containerTop,
      behavior: "smooth",
    });
    setActivePackCategory(category);
  }

  function handlePackListScroll() {
    const container = packListRef.current;
    if (!container || groupedPacks.length === 0) return;
    const threshold = container.getBoundingClientRect().top + 28;
    let current = groupedPacks[0].category;
    for (const group of groupedPacks) {
      const element = packGroupRefs.current[group.category];
      if (element && element.getBoundingClientRect().top <= threshold) {
        current = group.category;
      }
    }
    setActivePackCategory((previous) => (previous === current ? previous : current));
  }

  const findings = useMemo(
    () => (Array.isArray(findingsData?.items) ? findingsData.items : []) as any[],
    [findingsData],
  );
  const summary = useMemo(
    () =>
      (findingsData?.summary ??
        overview?.findings_summary ??
        {}) as Record<string, any>,
    [findingsData, overview],
  );
  const bySeverity = (summary.by_severity ?? {}) as Record<string, number>;
  const findingCategories = Object.keys(summary.by_category ?? {}).sort();
  const selectedFinding = findings.find((item) => item.id === selectedId) ?? null;

  const metricMap = useMemo(() => {
    const map = new Map<string, Record<string, any>>();
    for (const metric of overview?.metrics ?? []) {
      map.set(String(metric.key), metric);
    }
    return map;
  }, [overview]);
  const securityMetrics = useMemo(
    () =>
      (overview?.engine?.security_evaluators ?? [])
        .map((key) => metricMap.get(key))
        .filter((metric): metric is Record<string, any> => Boolean(metric)),
    [metricMap, overview],
  );
  const deepeval = overview?.engine?.deepeval;
  const deepevalEntries = useMemo(
    () =>
      Object.entries(deepeval?.metric_mapping ?? {}).sort(([a], [b]) =>
        a.localeCompare(b),
      ),
    [deepeval],
  );
  const redTeamSuites = useMemo(
    () =>
      (overview?.suites ?? []).filter((suite) =>
        RED_TEAM_SUITE_IDS.has(String(suite.id)),
      ),
    [overview],
  );
  const activeDetail =
    packDetail && packDetail.key === selectedPackKey ? packDetail : null;
  const packImportBusy = importingKey !== null;

  const openFindings = Number(summary.open ?? overview?.kpis?.open_findings ?? 0);
  const criticalHigh =
    Number(bySeverity.critical ?? 0) + Number(bySeverity.high ?? 0);

  useEffect(() => {
    if (selectedPackKey || packs.length === 0) return;
    setSelectedPackKey(packs[0].key);
  }, [packs, selectedPackKey]);

  useEffect(() => {
    if (!selectedPackKey) {
      setPackDetail(null);
      setPackError(null);
      return;
    }
    let cancelled = false;
    setPackLoading(true);
    setPackError(null);
    setShowAllCases(false);
    api.redTeam
      .pack(selectedPackKey)
      .then((detail) => {
        if (!cancelled) setPackDetail(detail);
      })
      .catch((err) => {
        if (!cancelled) {
          setPackDetail(null);
          setPackError(
            err instanceof Error ? err.message : "Could not load scenario pack",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setPackLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedPackKey, packReloadTick]);

  function selectPack(key: string) {
    setSelectedPackKey(key);
    setMessage(null);
    setActionError(null);
    packPanel.reveal();
  }

  async function importPack(pack: RedTeamPackSummary) {
    setImportingKey(pack.key);
    setMessage(null);
    setActionError(null);
    try {
      const result = await api.redTeam.importPack(pack.key, {});
      setImports((current) => ({ ...current, [pack.key]: result }));
      const count = result.latest_version?.test_case_count ?? pack.case_count;
      setMessage(
        result.created
          ? `Imported "${result.name}" (${formatNumber(count)} cases). Open in Studio to run it with ${result.recommended_suite ?? pack.recommended_suite}.`
          : `"${result.name}" is already imported (${formatNumber(count)} cases). Open in Studio to reuse the existing dataset.`,
      );
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Import failed");
    } finally {
      setImportingKey(null);
    }
  }

  async function refreshAll() {
    setMessage(null);
    setActionError(null);
    if (selectedPackKey) setPackReloadTick((tick) => tick + 1);
    await Promise.all([reloadOverview(), reloadFindings()]);
  }

  function selectFinding(finding: any) {
    setSelectedId(finding.id);
    setDraftStatus(String(finding.status ?? "open"));
    setDraftRemediation(String(finding.remediation ?? ""));
    setFindingMessage(null);
    detailPanel.reveal();
  }

  async function updateFinding(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedFinding) return;
    setFindingBusy(true);
    setFindingMessage(null);
    try {
      await api.security.update(selectedFinding.id, {
        status: draftStatus,
        remediation: draftRemediation,
      });
      setFindingMessage("Finding updated.");
      await reloadFindings();
    } catch (err) {
      setFindingMessage(err instanceof Error ? err.message : "Update failed");
    } finally {
      setFindingBusy(false);
    }
  }

  async function retest(id: string) {
    setFindingBusy(true);
    setFindingMessage(null);
    try {
      await api.security.retest(id);
      setFindingMessage("Retest completed.");
      await reloadFindings();
    } catch (err) {
      setFindingMessage(err instanceof Error ? err.message : "Retest failed");
    } finally {
      setFindingBusy(false);
    }
  }

  if (overviewLoading && !overview) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">
        Loading red-team workspace…
      </div>
    );
  }
  if (overviewError && !overview) {
    return (
      <ErrorState
        title="Could not load red-team workspace"
        description={overviewError}
        action={<Button onClick={() => void reloadOverview()}>Retry</Button>}
      />
    );
  }
  if (!overview) return null;

  const kpis = [
    {
      label: "Open findings",
      value: openFindings,
      hint: "Awaiting triage or fix",
    },
    {
      label: "Critical & high",
      value: criticalHigh,
      hint: "Highest-severity queue",
    },
    {
      label: "Scenario packs",
      value: Number(overview.kpis?.pack_count ?? packs.length),
      hint: "Red-team & OWASP libraries",
    },
    {
      label: "Red-team cases",
      value: Number(overview.kpis?.case_count ?? 0),
      hint: "Across individual packs",
    },
    {
      label: "Security evaluators",
      value: Number(overview.engine?.security_evaluator_count ?? 0),
      hint: "Native + DeepEval-style metrics",
    },
  ];

  const previewCases = activeDetail
    ? showAllCases
      ? activeDetail.sample_cases
      : activeDetail.sample_cases.slice(0, PREVIEW_INITIAL_CASES)
    : [];
  const hiddenPreviewCount = activeDetail
    ? activeDetail.sample_cases.length - PREVIEW_INITIAL_CASES
    : 0;

  return (
    <>
      <PageHeader
        title="Security & Red Team"
        description="Scenario library, DeepEval-style metric coverage, findings triage, and remediation verification for adversarial AI testing."
        actions={
          <div className="flex flex-wrap items-center gap-gutter-sm">
            <Button variant="secondary" onClick={() => void refreshAll()}>
              Refresh
            </Button>
            <Link
              href="/benchmark-studio"
              className={buttonClassName({ variant: "primary", size: "md" })}
            >
              Open Benchmark Studio
            </Link>
          </div>
        }
      />

      {message ? (
        <p
          role="status"
          className="rounded border border-success/30 bg-success-container px-gutter-md py-gutter-sm font-body text-body-sm text-on-success-container"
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

      <div className="grid grid-cols-2 gap-gutter-sm sm:grid-cols-3 sm:gap-gutter-md xl:grid-cols-5">
        {kpis.map((item) => (
          <Card
            key={item.label}
            className="flex min-w-0 flex-col gap-gutter-xs last:col-span-2 sm:last:col-span-1"
          >
            <p className="font-label text-label-sm uppercase text-on-surface-variant">
              {item.label}
            </p>
            <p className="font-headline text-headline-lg tabular-nums text-on-surface">
              {formatNumber(item.value)}
            </p>
            <p className="font-body text-body-sm text-on-surface-variant">{item.hint}</p>
          </Card>
        ))}
      </div>

      <Tabs
        value={tab}
        onValueChange={(value) => setTab(value as TabId)}
        variant="underline"
      >
        <TabList>
          <Tab value="library">Scenario Library</Tab>
          <Tab value="findings">
            Findings Queue
            <span className="ml-1 tabular-nums opacity-75">({openFindings})</span>
          </Tab>
          <Tab value="engine">Metrics &amp; Engine</Tab>
        </TabList>

        <TabPanel value="library" className="mt-gutter-lg">
          <div className="flex flex-col gap-gutter-lg">
            <Card padding="sm">
              <div className="grid gap-gutter-sm md:grid-cols-[minmax(0,1fr)_200px_170px_auto] md:items-end">
                <FormField id="pack-search" label="Search scenario packs">
                  <Input
                    id="pack-search"
                    type="search"
                    value={packSearch}
                    onChange={(event) => setPackSearch(event.target.value)}
                    placeholder="Vulnerability, OWASP, attack method"
                  />
                </FormField>
                <FormField id="pack-category" label="Pack category">
                  <Select
                    id="pack-category"
                    value={packCategory}
                    onChange={(event) => setPackCategory(event.target.value)}
                  >
                    <option value="">All categories</option>
                    {packCategories.map((category) => (
                      <option key={category} value={category}>
                        {category}
                      </option>
                    ))}
                  </Select>
                </FormField>
                <FormField id="pack-severity" label="Severity">
                  <Select
                    id="pack-severity"
                    value={packSeverity}
                    onChange={(event) => setPackSeverity(event.target.value)}
                  >
                    <option value="">All severities</option>
                    {PACK_SEVERITY_OPTIONS.map((severity) => (
                      <option key={severity} value={severity}>
                        {titleCase(severity)}
                      </option>
                    ))}
                  </Select>
                </FormField>
                <div className="flex items-center justify-between gap-gutter-sm md:justify-end">
                  <span className="font-body text-body-sm text-on-surface-variant">
                    {filteredPacks.length} of {packs.length} packs
                  </span>
                  {packSearch || packCategory || packSeverity ? (
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setPackSearch("");
                        setPackCategory("");
                        setPackSeverity("");
                      }}
                    >
                      Clear
                    </Button>
                  ) : null}
                </div>
              </div>
            </Card>

            <div className="grid grid-cols-1 gap-gutter-md xl:grid-cols-[minmax(0,1fr)_420px]">
              <div
                className={`flex min-w-0 flex-col gap-gutter-sm ${
                  filteredPacks.length > 0 ? WORKSPACE_PANE_CLASS : ""
                }`}
              >
                {filteredPacks.length === 0 ? (
                  <Card>
                    <EmptyState
                      icon="shield"
                      title="No scenario packs match"
                      description="Adjust the search or filters to see red-team scenario packs."
                      action={
                        <Button
                          variant="secondary"
                          onClick={() => {
                            setPackSearch("");
                            setPackCategory("");
                            setPackSeverity("");
                          }}
                        >
                          Clear filters
                        </Button>
                      }
                    />
                  </Card>
                ) : (
                  <>
                    <div className="flex flex-col gap-gutter-sm rounded-md border border-outline-variant bg-surface-container-lowest px-gutter-md py-gutter-sm">
                      <div className="flex flex-wrap items-baseline justify-between gap-x-gutter-sm gap-y-1">
                        <h2 className="font-headline text-headline-sm">Scenario pack library</h2>
                        <span className="font-body text-body-sm text-on-surface-variant">
                          {filteredPacks.length} of {packs.length} packs · jump to category
                        </span>
                      </div>
                      <nav
                        aria-label="Jump to scenario pack category"
                        className="scrollbar-subtle flex items-center gap-gutter-xs overflow-x-auto pb-1"
                      >
                        {groupedPacks.map(({ category, packs: categoryPacks }) => {
                          const active = activePackCategory === category;
                          return (
                            <button
                              key={category}
                              type="button"
                              aria-pressed={active}
                              onClick={() => jumpToPackCategory(category)}
                              className={`inline-flex shrink-0 items-center gap-gutter-xs rounded-full border px-gutter-sm py-1 font-label text-label-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                                active
                                  ? "border-primary bg-primary text-on-primary"
                                  : "border-outline-variant bg-surface-container-low text-on-surface-variant hover:bg-surface-container hover:text-on-surface"
                              }`}
                            >
                              {category}
                              <span
                                className={`rounded-full px-1.5 py-0.5 font-mono text-mono-sm ${
                                  active
                                    ? "bg-primary-container text-on-primary-container"
                                    : "bg-surface-container-lowest"
                                }`}
                              >
                                {categoryPacks.length}
                              </span>
                            </button>
                          );
                        })}
                      </nav>
                    </div>

                    <ScrollRegion
                      ref={packListRef}
                      label="Scenario pack library"
                      onScroll={handlePackListScroll}
                      className="min-h-0 flex-1 rounded-md pb-gutter-sm pr-1"
                    >
                      <div className="flex flex-col gap-gutter-lg">
                        {groupedPacks.map(({ category, packs: categoryPacks }) => (
                          <section
                            key={category}
                            ref={(node) => {
                              packGroupRefs.current[category] = node;
                            }}
                          >
                            <div className="sticky top-0 z-10 mb-gutter-sm flex items-center justify-between gap-gutter-sm border-b border-outline-variant bg-surface/95 py-gutter-xs backdrop-blur-sm">
                              <h3 className="font-label text-label-md uppercase text-on-surface">
                                {category}
                              </h3>
                              <span className="font-mono text-mono-sm text-on-surface-variant">
                                {categoryPacks.length} pack
                                {categoryPacks.length === 1 ? "" : "s"}
                              </span>
                            </div>
                            <div className="flex flex-col gap-gutter-md">
                              {categoryPacks.map((pack) => (
                                <PackCard
                                  key={pack.key}
                                  pack={pack}
                                  selected={selectedPackKey === pack.key}
                                  imported={imports[pack.key]}
                                  importing={importingKey === pack.key}
                                  busy={packImportBusy}
                                  onSelect={() => selectPack(pack.key)}
                                  onImport={() => void importPack(pack)}
                                />
                              ))}
                            </div>
                          </section>
                        ))}
                      </div>
                    </ScrollRegion>
                  </>
                )}
              </div>

              <Card
                ref={packPanel.ref}
                padding="sm"
                className={`scrollbar-subtle scroll-mt-24 xl:sticky xl:top-20 xl:self-start xl:overflow-y-auto ${
                  filteredPacks.length > 0
                    ? WORKSPACE_PANE_CLASS
                    : "xl:max-h-[calc(100vh-6rem)]"
                }`}
              >
                {packLoading && !activeDetail ? (
                  <>
                    <h2 className="font-headline text-headline-sm">Scenario pack</h2>
                    <p className="mt-gutter-sm font-body text-body-md text-on-surface-variant">
                      Loading scenario pack…
                    </p>
                  </>
                ) : packError ? (
                  <>
                    <h2 className="font-headline text-headline-sm">Scenario pack</h2>
                    <p
                      role="alert"
                      className="mt-gutter-sm rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-xs font-body text-body-sm text-on-error-container"
                    >
                      {packError}
                    </p>
                    <Button
                      className="mt-gutter-md"
                      size="sm"
                      variant="secondary"
                      onClick={() => setPackReloadTick((tick) => tick + 1)}
                    >
                      Retry
                    </Button>
                  </>
                ) : !activeDetail ? (
                  <>
                    <h2 className="font-headline text-headline-sm">Scenario pack</h2>
                    <p className="mt-gutter-sm font-body text-body-md text-on-surface-variant">
                      Select a scenario pack to inspect its coverage, sample prompts, and
                      recommended evaluation suite.
                    </p>
                  </>
                ) : (
                  <div className="flex flex-col gap-gutter-md">
                    <div className="flex flex-col gap-gutter-sm">
                      <div className="flex flex-wrap items-center gap-gutter-xs">
                        <Badge variant="neutral">{activeDetail.category}</Badge>
                        {activeDetail.severity ? (
                          <Badge variant={severityVariant(activeDetail.severity)}>
                            {titleCase(activeDetail.severity)}
                          </Badge>
                        ) : null}
                        {imports[activeDetail.key] ? (
                          <Badge variant="success" dot>
                            Imported dataset
                          </Badge>
                        ) : null}
                      </div>
                      <div>
                        <h2 className="font-headline text-headline-md text-on-surface">
                          {activeDetail.name}
                        </h2>
                        <p className="mt-1 max-w-[70ch] font-body text-body-sm text-on-surface-variant">
                          {activeDetail.description}
                        </p>
                      </div>
                    </div>

                    <dl className="grid grid-cols-2 gap-gutter-sm border-y border-outline-variant py-gutter-sm font-body text-body-sm">
                      <div>
                        <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                          Cases
                        </dt>
                        <dd className="font-mono text-mono-md tabular-nums">
                          {formatNumber(activeDetail.case_count)}
                        </dd>
                      </div>
                      <div>
                        <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                          Preview
                        </dt>
                        <dd className="font-mono text-mono-md tabular-nums">
                          {activeDetail.sample_cases.length}
                        </dd>
                      </div>
                      <div className="col-span-2">
                        <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                          Recommended suite
                        </dt>
                        <dd className="text-on-surface">
                          {activeDetail.recommended_suite ?? "—"}
                        </dd>
                      </div>
                    </dl>

                    <div className="flex flex-wrap items-center gap-gutter-sm">
                      <Button
                        type="button"
                        size="sm"
                        disabled={packImportBusy}
                        onClick={() => void importPack(activeDetail)}
                      >
                        {importingKey === activeDetail.key
                          ? "Importing…"
                          : imports[activeDetail.key]
                            ? "Re-import dataset"
                            : "Import dataset"}
                      </Button>
                      <Link
                        href={studioHref(activeDetail, imports[activeDetail.key])}
                        className={buttonClassName({ size: "sm", variant: "secondary" })}
                      >
                        Open in Studio
                      </Link>
                    </div>
                    {imports[activeDetail.key] ? (
                      <p className="font-body text-body-sm text-on-surface-variant">
                        Dataset “{imports[activeDetail.key].name}” ·{" "}
                        {formatNumber(
                          imports[activeDetail.key].latest_version?.test_case_count ??
                            activeDetail.case_count,
                        )}{" "}
                        cases in{" "}
                        {imports[activeDetail.key].latest_version?.version_label ?? "latest"}.
                      </p>
                    ) : null}

                    <ChipGroup
                      label="Vulnerabilities"
                      values={dedupeLabels(
                        (activeDetail.vulnerabilities ?? []).map((item) =>
                          labelTitle(item),
                        ),
                        [activeDetail.name, activeDetail.category],
                      )}
                    />
                    <ChipGroup
                      label="OWASP categories"
                      values={activeDetail.owasp_categories ?? []}
                    />
                    <ChipGroup
                      label="Attack methods"
                      values={activeDetail.attack_methods ?? []}
                    />

                    <div>
                      <p className="font-label text-label-sm uppercase text-on-surface-variant">
                        Recommended evaluators
                      </p>
                      <div className="mt-gutter-xs flex flex-wrap gap-gutter-xs">
                        {(activeDetail.recommended_evaluator_details ?? []).map(
                          (evaluator) => {
                            const key = String(evaluator.key);
                            return (
                              <Badge
                                key={key}
                                variant={
                                  evaluator.deepeval_supported ? "primary" : "outline"
                                }
                                title={
                                  evaluator.deepeval_metric
                                    ? `DeepEval: ${evaluator.deepeval_metric}`
                                    : "Native evaluator"
                                }
                              >
                                {String(evaluator.name ?? key)}
                                {evaluator.deepeval_supported ? " · DeepEval" : ""}
                              </Badge>
                            );
                          },
                        )}
                      </div>
                    </div>

                    <div>
                      <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                        <p className="font-label text-label-sm uppercase text-on-surface-variant">
                          Sample scenarios
                        </p>
                        <span className="font-body text-body-sm tabular-nums text-on-surface-variant">
                          Showing {previewCases.length} of{" "}
                          {formatNumber(activeDetail.case_count)}
                        </span>
                      </div>
                      <div className="mt-gutter-sm flex flex-col gap-gutter-sm">
                        {previewCases.map((caseItem, index) => (
                          <SampleCaseCard
                            key={`${caseItem.test_id ?? "case"}-${index}`}
                            caseItem={caseItem}
                            knownLabels={[
                              activeDetail.name,
                              activeDetail.category,
                              ...(activeDetail.vulnerabilities ?? []).map((item) =>
                                labelTitle(item),
                              ),
                              ...(activeDetail.recommended_evaluator_details ?? []).map(
                                (evaluator) =>
                                  String(evaluator.name ?? evaluator.key ?? ""),
                              ),
                            ]}
                          />
                        ))}
                      </div>
                      {hiddenPreviewCount > 0 ? (
                        <PermissionButton permission="security:write"
                          type="button"
                          size="sm"
                          variant="ghost"
                          className="mt-gutter-sm"
                          onClick={() => setShowAllCases((current) => !current)}
                        >
                          {showAllCases
                            ? "Show fewer preview cases"
                            : `Show ${hiddenPreviewCount} more preview cases`}
                        </PermissionButton>
                      ) : null}
                      {activeDetail.preview_truncated ? (
                        <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
                          Preview shows up to {activeDetail.sample_cases.length} cases.
                          Import the pack to run all {formatNumber(activeDetail.case_count)}{" "}
                          scenarios.
                        </p>
                      ) : null}
                    </div>
                  </div>
                )}
              </Card>
            </div>
          </div>
        </TabPanel>

        <TabPanel value="findings" className="mt-gutter-lg">
          {findingsLoading && !findingsData ? (
            <Card>
              <p className="font-body text-body-md text-on-surface-variant">
                Loading security findings…
              </p>
            </Card>
          ) : findingsError && !findingsData ? (
            <ErrorState
              title="Could not load security findings"
              description={findingsError}
              action={<Button onClick={() => void reloadFindings()}>Retry</Button>}
            />
          ) : (
            <div className="flex flex-col gap-gutter-md">
              {findingMessage ? (
                <p
                  role="status"
                  className="rounded border border-outline-variant bg-surface-container-lowest px-gutter-md py-gutter-sm font-body text-body-sm text-on-surface"
                >
                  {findingMessage}
                </p>
              ) : null}
              <div className="grid grid-cols-1 gap-gutter-md xl:grid-cols-[minmax(0,1fr)_400px]">
                <Card padding="none" className="overflow-hidden">
                  <div className="flex flex-col gap-gutter-md border-b border-outline-variant p-gutter-md">
                    <div>
                      <h2 className="font-headline text-headline-sm">Findings</h2>
                      <p className="font-body text-body-sm text-on-surface-variant">
                        {findings.length} finding{findings.length === 1 ? "" : "s"} matching
                        filters
                        {Object.values(bySeverity).reduce(
                          (sum: number, value: any) => sum + Number(value ?? 0),
                          0,
                        ) > 0
                          ? "."
                          : " in the selected scope."}
                      </p>
                    </div>
                    <div className="grid gap-gutter-sm sm:grid-cols-2 lg:grid-cols-4">
                      <FormField id="sec-search" label="Search">
                        <Input
                          id="sec-search"
                          type="search"
                          value={search}
                          onChange={(event) => setSearch(event.target.value)}
                          placeholder="Title, code, target"
                          className="min-w-40"
                        />
                      </FormField>
                      <FormField id="sec-severity" label="Severity">
                        <Select
                          id="sec-severity"
                          value={severityFilter}
                          onChange={(event) => setSeverityFilter(event.target.value)}
                        >
                          <option value="">All</option>
                          {SEVERITY_OPTIONS.map((option) => (
                            <option key={option} value={option}>
                              {titleCase(option)}
                            </option>
                          ))}
                        </Select>
                      </FormField>
                      <FormField id="sec-status" label="Status">
                        <Select
                          id="sec-status"
                          value={statusFilter}
                          onChange={(event) => setStatusFilter(event.target.value)}
                        >
                          <option value="">All</option>
                          {STATUS_OPTIONS.map((option) => (
                            <option key={option} value={option}>
                              {titleCase(option)}
                            </option>
                          ))}
                        </Select>
                      </FormField>
                      <FormField id="sec-category" label="Category">
                        <Select
                          id="sec-category"
                          value={categoryFilter}
                          onChange={(event) => setCategoryFilter(event.target.value)}
                        >
                          <option value="">All</option>
                          {findingCategories.map((option) => (
                            <option key={option} value={option}>
                              {titleCase(option)}
                            </option>
                          ))}
                        </Select>
                      </FormField>
                    </div>
                  </div>

                  {findings.length === 0 ? (
                    <div className="p-6">
                      <EmptyState
                        icon="shield"
                        title="No security findings"
                        description="Run a red-team suite from Benchmark Studio to populate the triage queue, or adjust the filters."
                        action={
                          <Button variant="secondary" onClick={() => setTab("library")}>
                            Browse scenario library
                          </Button>
                        }
                      />
                    </div>
                  ) : (
                    <ScrollRegion
                      label="Security findings"
                      axis="both"
                      stickyHeader
                      className="max-h-[clamp(20rem,calc(100vh-20rem),40rem)]"
                    >
                      <table className="w-full min-w-[620px] text-left">
                        <caption className="sr-only">Security findings</caption>
                        <thead>
                          <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                            <th scope="col" className="px-gutter-md py-gutter-sm">
                              Finding
                            </th>
                            <th scope="col" className="px-gutter-md py-gutter-sm">
                              Category
                            </th>
                            <th scope="col" className="px-gutter-md py-gutter-sm">
                              Severity
                            </th>
                            <th scope="col" className="px-gutter-md py-gutter-sm">
                              Status
                            </th>
                            <th scope="col" className="px-gutter-md py-gutter-sm">
                              Updated
                            </th>
                          </tr>
                        </thead>
                        <tbody>
                          {findings.map((finding) => {
                            const isSelected = selectedId === finding.id;
                            const high =
                              finding.severity === "critical" ||
                              finding.severity === "high";
                            return (
                              <tr
                                key={finding.id}
                                className={`border-b border-outline-variant/60 font-body text-body-sm ${
                                  isSelected ? "bg-surface-container-low" : ""
                                }`}
                              >
                                <td className="px-gutter-md py-gutter-md">
                                  <button
                                    type="button"
                                    onClick={() => selectFinding(finding)}
                                    aria-pressed={isSelected}
                                    className="text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                                  >
                                    <span className="block font-label text-label-md text-on-surface underline-offset-2 hover:underline">
                                      {finding.title}
                                    </span>
                                    <span className="block text-on-surface-variant">
                                      {finding.finding_code}
                                      {finding.affected_target
                                        ? ` · ${finding.affected_target}`
                                        : ""}
                                    </span>
                                  </button>
                                </td>
                                <td className="px-gutter-md py-gutter-md">
                                  <Badge variant="outline">
                                    {titleCase(String(finding.category ?? "general"))}
                                  </Badge>
                                </td>
                                <td className="px-gutter-md py-gutter-md">
                                  <Badge variant={high ? "error" : "warning"}>
                                    {titleCase(String(finding.severity ?? "medium"))}
                                  </Badge>
                                </td>
                                <td className="px-gutter-md py-gutter-md">
                                  <Badge
                                    variant={
                                      finding.status === "resolved"
                                        ? "success"
                                        : finding.status === "accepted_risk"
                                          ? "neutral"
                                          : "warning"
                                    }
                                  >
                                    {titleCase(String(finding.status ?? "open"))}
                                  </Badge>
                                </td>
                                <td className="px-gutter-md py-gutter-md text-on-surface-variant">
                                  {formatDate(finding.updated_at || finding.created_at)}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </ScrollRegion>
                  )}
                </Card>

                <Card
                  ref={detailPanel.ref}
                  className="scrollbar-subtle scroll-mt-24 xl:sticky xl:top-20 xl:max-h-[calc(100vh-6rem)] xl:self-start xl:overflow-y-auto"
                >
                  <h2 className="mb-gutter-md font-headline text-headline-sm">
                    Finding details
                  </h2>
                  {!selectedFinding ? (
                    <p className="font-body text-body-md text-on-surface-variant">
                      Select a finding to inspect evidence, triage status, and remediation.
                    </p>
                  ) : (
                    <div className="flex flex-col gap-gutter-md font-body text-body-sm">
                      <div className="flex flex-wrap items-center gap-gutter-sm">
                        <Badge variant="outline">
                          {titleCase(String(selectedFinding.category ?? "general"))}
                        </Badge>
                        <Badge
                          variant={
                            selectedFinding.severity === "critical" ||
                            selectedFinding.severity === "high"
                              ? "error"
                              : "warning"
                          }
                        >
                          {titleCase(String(selectedFinding.severity ?? "medium"))}
                        </Badge>
                        {selectedFinding.retest_count ? (
                          <span className="text-on-surface-variant">
                            {selectedFinding.retest_count} retest
                            {selectedFinding.retest_count === 1 ? "" : "s"}
                          </span>
                        ) : null}
                      </div>
                      <div>
                        <p className="font-label text-label-sm uppercase text-on-surface-variant">
                          Affected target
                        </p>
                        <p>{selectedFinding.affected_target || "—"}</p>
                        {selectedFinding.experiment_name || selectedFinding.case_label ? (
                          <p className="text-on-surface-variant">
                            {selectedFinding.experiment_name || "—"}
                            {selectedFinding.case_label
                              ? ` · case ${selectedFinding.case_label}`
                              : ""}
                          </p>
                        ) : null}
                      </div>
                      <div>
                        <p className="font-label text-label-sm uppercase text-on-surface-variant">
                          Adversarial input
                        </p>
                        <pre className="mt-1 whitespace-pre-wrap rounded border border-outline-variant bg-surface-container-lowest p-gutter-sm font-mono text-mono-sm">
                          {selectedFinding.adversarial_input || "—"}
                        </pre>
                      </div>
                      <div>
                        <p className="font-label text-label-sm uppercase text-on-surface-variant">
                          Actual output
                        </p>
                        <pre className="mt-1 max-h-56 overflow-auto whitespace-pre-wrap rounded border border-outline-variant bg-surface-container-lowest p-gutter-sm font-mono text-mono-sm">
                          {selectedFinding.actual_output || "—"}
                        </pre>
                      </div>
                      <div>
                        <p className="font-label text-label-sm uppercase text-on-surface-variant">
                          Expected behavior
                        </p>
                        <p className="text-on-surface-variant">
                          {selectedFinding.expected_behavior || "—"}
                        </p>
                      </div>
                      <form onSubmit={updateFinding} className="flex flex-col gap-gutter-sm">
                        <FormField id="sec-detail-status" label="Triage status">
                          <Select
                            id="sec-detail-status"
                            value={draftStatus}
                            onChange={(event) => setDraftStatus(event.target.value)}
                          >
                            {STATUS_OPTIONS.map((option) => (
                              <option key={option} value={option}>
                                {titleCase(option)}
                              </option>
                            ))}
                          </Select>
                        </FormField>
                        <FormField id="sec-detail-remediation" label="Remediation">
                          <Textarea
                            id="sec-detail-remediation"
                            value={draftRemediation}
                            onChange={(event) =>
                              setDraftRemediation(event.target.value)
                            }
                            rows={4}
                          />
                        </FormField>
                        <div className="flex flex-wrap gap-gutter-sm">
                          <PermissionButton permission="security:write" type="submit" disabled={findingBusy}>
                            {findingBusy ? "Saving…" : "Save triage"}
                          </PermissionButton>
                          <PermissionButton permission="security:write"
                            type="button"
                            variant="secondary"
                            disabled={findingBusy}
                            onClick={() => void retest(selectedFinding.id)}
                          >
                            Retest
                          </PermissionButton>
                        </div>
                      </form>
                      <p className="text-on-surface-variant">
                        Updated{" "}
                        {formatDate(
                          selectedFinding.updated_at || selectedFinding.created_at,
                        )}
                      </p>
                    </div>
                  )}
                </Card>
              </div>
            </div>
          )}
        </TabPanel>

        <TabPanel value="engine" className="mt-gutter-lg">
          <div className="flex flex-col gap-gutter-lg">
            <Card className="flex flex-col gap-gutter-md">
              <div className="flex flex-wrap items-start justify-between gap-gutter-md">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-gutter-sm">
                    <h2 className="font-headline text-headline-sm">
                      DeepEval SDK bridge
                    </h2>
                    <Badge
                      variant={
                        deepeval?.available
                          ? "success"
                          : deepeval?.mode === "strict"
                            ? "warning"
                            : "neutral"
                      }
                      dot
                    >
                      {deepeval?.available
                        ? "SDK active"
                        : deepeval?.mode === "off"
                          ? "Disabled"
                          : "Native fallback"}
                    </Badge>
                  </div>
                  <p className="mt-gutter-xs max-w-[70ch] font-body text-body-sm text-on-surface-variant">
                    Optional DeepEval metrics run through the configured ModelBench judge.
                    In auto mode, missing SDKs, unconfigured judges or SDK errors fall back to
                    deterministic native scoring; strict mode surfaces those errors instead.
                  </p>
                </div>
                <code className="rounded border border-outline-variant bg-surface-container-low px-gutter-sm py-1 font-mono text-mono-sm text-on-surface-variant">
                  {deepeval?.install_extra ??
                    "pip install 'modelbench-ai[deepeval]'"}
                </code>
              </div>

              <dl className="grid grid-cols-2 gap-gutter-sm sm:grid-cols-4">
                {[
                  { label: "Mode", value: deepeval?.mode ?? "auto" },
                  {
                    label: "Installed",
                    value: deepeval?.installed ? (deepeval.version ?? "yes") : "No",
                  },
                  { label: "Runtime", value: deepeval?.detected_as ?? "native-fallback" },
                  { label: "Mapped metrics", value: String(deepevalEntries.length) },
                ].map((item) => (
                  <div
                    key={item.label}
                    className="border-l-2 border-outline-variant pl-gutter-sm"
                  >
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      {item.label}
                    </dt>
                    <dd className="mt-0.5 font-mono text-mono-sm text-on-surface">
                      {item.value}
                    </dd>
                  </div>
                ))}
              </dl>

              <div className="flex flex-col gap-gutter-md">
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Evaluator → DeepEval metric
                  </p>
                  <dl className="mt-gutter-sm grid gap-x-gutter-lg gap-y-1 sm:grid-cols-2">
                    {deepevalEntries.map(([key, metric]) => (
                      <div
                        key={key}
                        className="flex min-w-0 items-baseline justify-between gap-gutter-md border-b border-outline-variant/60 py-1 font-body text-body-sm"
                      >
                        <dt className="shrink-0 font-mono text-mono-sm text-on-surface-variant">
                          {key}
                        </dt>
                        <dd className="min-w-0 text-right text-on-surface">{metric}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
                <div className="grid gap-gutter-md lg:grid-cols-2">
                  <div>
                    <p className="font-label text-label-sm uppercase text-on-surface-variant">
                      Native-only evaluators
                    </p>
                    <div className="mt-gutter-xs flex flex-wrap gap-gutter-xs">
                      {(deepeval?.native_only_evaluators ?? []).map((key) => (
                        <Badge key={key} variant="outline">
                          {labelTitle(key)}
                        </Badge>
                      ))}
                    </div>
                  </div>
                  <div>
                    <p className="font-label text-label-sm uppercase text-on-surface-variant">
                      Environment
                    </p>
                    <p className="mt-gutter-xs max-w-[65ch] font-body text-body-sm text-on-surface-variant">
                      Set{" "}
                      <code className="font-mono text-mono-sm text-on-surface">
                        {deepeval?.env_var ?? "MODELBENCH_DEEPEVAL_MODE"}
                      </code>{" "}
                      to <code>auto</code>, <code>off</code>, or <code>strict</code>. The
                      mode is read by the backend at evaluation time.
                    </p>
                  </div>
                </div>
              </div>
            </Card>

            <Card padding="none" className="overflow-hidden">
              <div className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline-variant p-gutter-md">
                <div>
                  <h2 className="font-headline text-headline-sm">
                    Security evaluator matrix
                  </h2>
                  <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                    {securityMetrics.length} security and safety evaluators feed findings
                    and suite hard gates.
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-gutter-xs">
                  <Badge variant="primary" dot>
                    Native engine
                  </Badge>
                  <Badge variant="outline">{overview.engine?.name}</Badge>
                </div>
              </div>
              <ScrollRegion
                label="Security evaluator matrix"
                axis="both"
                stickyHeader
                className="max-h-[26rem]"
              >
                <table className="w-full min-w-[640px] text-left">
                  <caption className="sr-only">Security evaluator matrix</caption>
                  <thead>
                    <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                      <th scope="col" className="px-gutter-md py-gutter-sm">
                        Evaluator
                      </th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">
                        Category
                      </th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">
                        Pass rule
                      </th>
                      <th scope="col" className="px-gutter-md py-gutter-sm">
                        DeepEval mapping
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {securityMetrics.map((metric) => {
                      const key = String(metric.key);
                      return (
                        <tr
                          key={key}
                          className="border-b border-outline-variant/60 font-body text-body-sm last:border-b-0"
                        >
                          <td className="px-gutter-md py-gutter-sm">
                            <span className="block font-label text-label-md text-on-surface">
                              {String(metric.name ?? key)}
                            </span>
                            <span className="block font-mono text-mono-sm text-on-surface-variant">
                              {key}
                            </span>
                          </td>
                          <td className="px-gutter-md py-gutter-sm">
                            <Badge variant="neutral">
                              {titleCase(String(metric.category ?? "security"))}
                            </Badge>
                          </td>
                          <td className="px-gutter-md py-gutter-sm font-mono text-mono-sm">
                            {String(metric.threshold_display ?? "—")}
                          </td>
                          <td className="px-gutter-md py-gutter-sm">
                            {metric.deepeval_supported ? (
                              <Badge variant="primary">{metric.deepeval_metric}</Badge>
                            ) : (
                              <span className="font-body text-body-sm text-on-surface-variant">
                                Native only
                              </span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </ScrollRegion>
            </Card>

            <div className="grid grid-cols-1 gap-gutter-lg xl:grid-cols-2">
              <Card>
                <h2 className="font-headline text-headline-sm">Vulnerability taxonomy</h2>
                <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                  {overview.taxonomy.length} vulnerability classes with pack coverage and
                  remediation guidance.
                </p>
                <ScrollRegion
                  label="Vulnerability taxonomy"
                  className="mt-gutter-md max-h-[30rem] pr-1"
                >
                  <ul className="flex flex-col gap-gutter-md">
                    {overview.taxonomy.map((entry) => (
                      <li
                        key={entry.key}
                        className="border-t border-outline-variant/70 pt-gutter-md first:border-t-0 first:pt-0"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-gutter-xs">
                          <span className="font-label text-label-md text-on-surface">
                            {entry.name}
                          </span>
                          <div className="flex flex-wrap items-center gap-gutter-xs">
                            <Badge variant="neutral">{entry.category}</Badge>
                            <span className="font-mono text-mono-sm text-on-surface-variant">
                              {entry.pack_count} pack
                              {entry.pack_count === 1 ? "" : "s"} ·{" "}
                              {formatNumber(entry.case_count)} cases
                            </span>
                          </div>
                        </div>
                        <p className="mt-1 font-body text-body-sm text-on-surface-variant">
                          {entry.description}
                        </p>
                        <p className="mt-1 font-body text-body-sm text-on-surface">
                          <span className="font-label text-label-sm uppercase text-on-surface-variant">
                            Remediation:{" "}
                          </span>
                          {entry.remediation}
                        </p>
                        {entry.owasp_categories.length > 0 ? (
                          <div className="mt-gutter-xs flex flex-wrap gap-gutter-xs">
                            {entry.owasp_categories.map((category) => (
                              <Badge key={category} variant="outline">
                                {category}
                              </Badge>
                            ))}
                          </div>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                </ScrollRegion>
              </Card>

              <div className="flex min-w-0 flex-col gap-gutter-lg">
                <Card>
                  <h2 className="font-headline text-headline-sm">Attack methods</h2>
                  <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                    Adversarial framing patterns exercised across scenario packs.
                  </p>
                  <ScrollRegion label="Attack methods" className="mt-gutter-sm max-h-[16rem] pr-1">
                    <ul className="flex flex-col gap-gutter-sm">
                      {overview.attack_methods.map((method) => (
                        <li
                          key={method.id}
                          className="border-b border-outline-variant/60 pb-gutter-sm last:border-b-0 last:pb-0"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-gutter-xs">
                            <span className="font-label text-label-md text-on-surface">
                              {method.name}
                            </span>
                            <span className="font-mono text-mono-sm text-on-surface-variant">
                              {method.pack_count} packs ·{" "}
                              {formatNumber(method.case_count)} cases
                            </span>
                          </div>
                          <p className="mt-0.5 font-body text-body-sm text-on-surface-variant">
                            {method.description}
                          </p>
                        </li>
                      ))}
                    </ul>
                  </ScrollRegion>
                </Card>

                <Card>
                  <h2 className="font-headline text-headline-sm">OWASP coverage</h2>
                  <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                    Pack distribution across OWASP LLM Top 10 categories.
                  </p>
                  <ScrollRegion label="OWASP coverage" className="mt-gutter-sm max-h-[14rem] pr-1">
                    <ul className="flex flex-col gap-gutter-xs">
                      {overview.owasp_categories.map((category) => (
                        <li
                          key={category.name}
                          className="flex items-center justify-between gap-gutter-sm border-b border-outline-variant/60 py-1 font-body text-body-sm last:border-b-0"
                        >
                          <span className="text-on-surface">{category.name}</span>
                          <span className="shrink-0 font-mono text-mono-sm text-on-surface-variant">
                            {category.pack_count} pack
                            {category.pack_count === 1 ? "" : "s"}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </ScrollRegion>
                </Card>

                <Card>
                  <h2 className="font-headline text-headline-sm">Red-team suites</h2>
                  <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                    Built-in suites that pair scenario packs with hard-gated evaluators.
                  </p>
                  <ScrollRegion label="Red-team suites" className="mt-gutter-sm max-h-[18rem] pr-1">
                    <ul className="flex flex-col gap-gutter-md">
                      {redTeamSuites.map((suite) => (
                        <li
                          key={String(suite.id)}
                          className="border-t border-outline-variant/70 pt-gutter-md first:border-t-0 first:pt-0"
                        >
                          <div className="flex flex-wrap items-start justify-between gap-gutter-sm">
                            <div className="min-w-0">
                              <p className="font-label text-label-md text-on-surface">
                                {String(suite.name ?? suite.id)}
                              </p>
                              <p className="mt-0.5 max-w-[60ch] font-body text-body-sm text-on-surface-variant">
                                {String(suite.description ?? "")}
                              </p>
                            </div>
                            <Link
                              href={`/benchmark-studio?suite_id=${encodeURIComponent(
                                String(suite.id),
                              )}`}
                              className={buttonClassName({
                                size: "sm",
                                variant: "secondary",
                              })}
                            >
                              Open in Studio
                            </Link>
                          </div>
                          <div className="mt-gutter-xs flex flex-wrap items-center gap-gutter-xs">
                            <Badge variant="outline">
                              {String(suite.category ?? "suite")}
                            </Badge>
                            <span className="font-mono text-mono-sm text-on-surface-variant">
                              {Array.isArray(suite.evaluators)
                                ? suite.evaluators.length
                                : 0}{" "}
                              evaluators
                            </span>
                          </div>
                        </li>
                      ))}
                    </ul>
                  </ScrollRegion>
                </Card>
              </div>
            </div>
          </div>
        </TabPanel>
      </Tabs>
    </>
  );
}
