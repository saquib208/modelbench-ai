"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { formatDate, formatPct, titleCase } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import { useDetailPanel } from "@/lib/use-detail-panel";
import {
  Badge,
  Button,
  PermissionButton,
  buttonClassName,
  Card,
  EmptyState,
  ErrorState,
  FormField,
  Icon,
  Input,
  PageHeader,
  ScrollRegion,
  Select,
} from "@/components/ui";
import { SuiteBuilder } from "./suite-builder";
import type {
  DatasetVersionOption,
  Requirement,
  SuiteForm,
  SuiteRecord,
} from "./suite-types";
import {
  EMPTY_FORM,
  buildStudioHref,
  evaluatorDisplayName,
  evaluatorRequirements,
  requirementsForSpecs,
  runStatusPresentation,
} from "./suite-types";

const VIEWS = [
  { id: "recommended", label: "Recommended for dataset" },
  { id: "all", label: "All suites" },
  { id: "custom", label: "Custom suites" },
] as const;

type ViewId = (typeof VIEWS)[number]["id"];

const WORKSPACE_PANE_CLASS = "xl:h-[clamp(26rem,calc(100vh-27rem),46rem)]";

function isTemplate(suite: SuiteRecord): boolean {
  return Boolean(suite.built_in || suite.is_template);
}

function RequirementChips({
  requirements,
  profile,
}: {
  requirements: Requirement[];
  profile: Record<string, any> | null;
}) {
  if (requirements.length === 0) {
    return <Badge variant="outline">No special case fields</Badge>;
  }
  return (
    <div className="flex flex-wrap gap-gutter-xs" aria-label="Required case fields">
      {requirements.map((requirement) => {
        const met = profile ? Boolean(profile.met?.[requirement.key]) : null;
        const status =
          met === true ? "present" : met === false ? "missing" : "not checked";
        return (
          <Badge
            key={requirement.key}
            variant={met === true ? "success" : met === false ? "error" : "outline"}
            title={`${requirement.label}: ${status} in selected dataset`}
          >
            {met === false ? "Missing: " : met === true ? "Ready: " : ""}
            {requirement.label}
          </Badge>
        );
      })}
    </div>
  );
}

export function TestSuitesScreen() {
  const suites = useApi(() => api.testSuites.list(), []);
  const datasets = useApi(() => api.datasets.list(), []);
  const evaluators = useApi(() => api.evaluators.list(), []);

  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [dataNeedFilter, setDataNeedFilter] = useState("all");
  const [view, setView] = useState<ViewId>("recommended");
  const [selectedDatasetVersionId, setSelectedDatasetVersionId] = useState("");

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const detailPanel = useDetailPanel();
  const listRef = useRef<HTMLDivElement>(null);
  const groupRefs = useRef<Record<string, HTMLElement | null>>({});
  const [activeCategory, setActiveCategory] = useState("");

  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<SuiteForm>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [historyTick, setHistoryTick] = useState(0);
  const [versionHistory, setVersionHistory] = useState<Record<string, any> | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  const items = useMemo(
    () => (Array.isArray(suites.data) ? (suites.data as SuiteRecord[]) : []),
    [suites.data],
  );
  const evaluatorOptions = useMemo(
    () => (evaluators.data ?? []) as SuiteRecord[],
    [evaluators.data],
  );
  const evaluatorMap = useMemo(() => {
    const map = new Map<string, SuiteRecord>();
    for (const evaluator of evaluatorOptions) {
      map.set(String(evaluator.key), evaluator);
    }
    return map;
  }, [evaluatorOptions]);

  const datasetVersionOptions = useMemo<DatasetVersionOption[]>(() => {
    const options: DatasetVersionOption[] = [];
    for (const dataset of datasets.data ?? []) {
      const seen = new Set<string>();
      const versions = [
        ...(dataset.version_history ?? []),
        ...(dataset.latest_version ? [dataset.latest_version] : []),
      ];
      for (const version of versions) {
        if (!version?.id || seen.has(version.id)) continue;
        seen.add(version.id);
        options.push({
          id: version.id,
          label: `${dataset.name} — ${version.version_label} (${version.test_case_count} cases)`,
          datasetName: dataset.name,
          caseCount: version.test_case_count,
        });
      }
    }
    return options;
  }, [datasets.data]);

  useEffect(() => {
    if (selectedDatasetVersionId) return;
    if (datasetVersionOptions.length > 0) {
      setSelectedDatasetVersionId(datasetVersionOptions[0].id);
    }
  }, [datasetVersionOptions, selectedDatasetVersionId]);

  const recommendationState = useApi(
    () =>
      selectedDatasetVersionId
        ? api.testSuites.recommendations(selectedDatasetVersionId)
        : Promise.resolve(null),
    [selectedDatasetVersionId],
  );
  const recommendationMatchesSelection =
    Boolean(selectedDatasetVersionId) &&
    recommendationState.data?.dataset?.version_id === selectedDatasetVersionId;
  const profile = recommendationMatchesSelection
    ? recommendationState.data?.profile ?? null
    : null;
  const recommendationMap = useMemo(() => {
    const map = new Map<string, Record<string, any>>();
    if (!recommendationMatchesSelection) return map;
    const list = (recommendationState.data?.recommendations ?? []) as SuiteRecord[];
    for (const item of list) {
      if (item.recommendation) map.set(String(item.id), item.recommendation);
    }
    return map;
  }, [recommendationMatchesSelection, recommendationState.data]);

  const builderProfileState = useApi(
    () =>
      showForm && form.dataset_version_id
        ? api.testSuites
            .recommendations(form.dataset_version_id)
            .then((result) => (result.profile ?? null) as Record<string, any> | null)
        : Promise.resolve(null),
    [showForm, form.dataset_version_id],
  );
  const builderProfile =
    builderProfileState.data &&
    builderProfileState.data.dataset_version_id === form.dataset_version_id
      ? builderProfileState.data
      : null;

  const selected = items.find((item) => item.id === selectedId) ?? null;

  useEffect(() => {
    if (!selectedId) return;
    if (!items.some((item) => item.id === selectedId)) {
      setSelectedId(null);
    }
  }, [items, selectedId]);

  useEffect(() => {
    if (!selectedId) {
      setVersionHistory(null);
      setHistoryError(null);
      setHistoryLoading(false);
      return;
    }
    let cancelled = false;
    setHistoryLoading(true);
    setHistoryError(null);
    api.testSuites
      .versions(selectedId)
      .then((result) => {
        if (!cancelled) setVersionHistory(result);
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setHistoryError(
            error instanceof Error ? error.message : "Could not load version history",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setHistoryLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId, historyTick]);

  const templates = useMemo(() => items.filter(isTemplate), [items]);
  const customSuites = useMemo(() => items.filter((item) => !isTemplate(item)), [items]);
  const categories = useMemo(
    () =>
      Array.from(
        new Set(items.map((item) => String(item.category ?? "")).filter(Boolean)),
      ).sort(),
    [items],
  );
  const dataNeedOptions = useMemo(() => {
    const map = new Map<string, string>();
    for (const suite of items) {
      for (const requirement of (suite.data_requirements ?? []) as Requirement[]) {
        map.set(requirement.key, requirement.label);
      }
    }
    return Array.from(map.entries()).map(([key, label]) => ({ key, label }));
  }, [items]);

  const recommendedTotal = useMemo(
    () =>
      items.filter((suite) => recommendationMap.get(String(suite.id))?.compatible)
        .length,
    [items, recommendationMap],
  );

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    let list = items.filter((suite) => {
      const category = String(suite.category ?? "");
      if (categoryFilter && category !== categoryFilter) return false;
      const requirementKeys = ((suite.data_requirements ?? []) as Requirement[]).map(
        (requirement) => requirement.key,
      );
      if (dataNeedFilter === "none") {
        if (requirementKeys.length > 0) return false;
      } else if (dataNeedFilter !== "all" && !requirementKeys.includes(dataNeedFilter)) {
        return false;
      }
      if (query) {
        const evaluatorNames = ((suite.evaluators ?? []) as SuiteRecord[])
          .map((spec) => evaluatorDisplayName(String(spec.key ?? spec), evaluatorMap))
          .join(" ");
        const hardGates = ((suite.hard_gates ?? []) as SuiteRecord[])
          .map((gate) =>
            evaluatorDisplayName(String(gate.evaluator_key ?? gate), evaluatorMap),
          )
          .join(" ");
        const haystack = [
          suite.name,
          suite.description,
          suite.category,
          suite.dataset_name ?? "",
          suite.dataset_hint ?? "",
          evaluatorNames,
          hardGates,
          ...((suite.data_requirements ?? []) as Requirement[]).map(
            (requirement) => requirement.label,
          ),
        ]
          .join(" ")
          .toLowerCase();
        if (!query || !haystack.includes(query)) return false;
      }
      return true;
    });

    if (view === "custom") {
      list = list.filter((suite) => !isTemplate(suite));
    }
    if (view === "recommended") {
      if (!selectedDatasetVersionId) {
        list = [];
      } else {
        list = list.filter(
          (suite) => recommendationMap.get(String(suite.id))?.compatible,
        );
        list = [...list].sort((left, right) => {
          const leftScore = Number(
            recommendationMap.get(String(left.id))?.score ?? 0,
          );
          const rightScore = Number(
            recommendationMap.get(String(right.id))?.score ?? 0,
          );
          return rightScore - leftScore;
        });
      }
    }
    return list;
  }, [
    items,
    view,
    search,
    categoryFilter,
    dataNeedFilter,
    evaluatorMap,
    selectedDatasetVersionId,
    recommendationMap,
  ]);

  const groupedSuites = useMemo(() => {
    const groups = new Map<string, SuiteRecord[]>();
    for (const suite of filtered) {
      const category = String(suite.category || "General");
      const existing = groups.get(category);
      if (existing) existing.push(suite);
      else groups.set(category, [suite]);
    }
    return Array.from(groups.entries())
      .sort(([left], [right]) => left.localeCompare(right))
      .map(([category, suites]) => ({ category, suites }));
  }, [filtered]);

  useEffect(() => {
    if (groupedSuites.length === 0) return;
    const first = String(groupedSuites[0].suites[0].id);
    setSelectedId((previous) =>
      previous && filtered.some((item) => item.id === previous) ? previous : first,
    );
  }, [groupedSuites, filtered]);

  useEffect(() => {
    if (groupedSuites.length === 0) {
      setActiveCategory("");
      return;
    }
    setActiveCategory((previous) =>
      groupedSuites.some((group) => group.category === previous)
        ? previous
        : groupedSuites[0].category,
    );
  }, [groupedSuites]);

  function jumpToCategory(category: string) {
    const container = listRef.current;
    const target = groupRefs.current[category];
    if (!container || !target) return;
    const containerTop = container.getBoundingClientRect().top;
    const targetTop = target.getBoundingClientRect().top;
    container.scrollTo({
      top: container.scrollTop + targetTop - containerTop,
      behavior: "smooth",
    });
    setActiveCategory(category);
  }

  function handleListScroll() {
    const container = listRef.current;
    if (!container || groupedSuites.length === 0) return;
    const threshold = container.getBoundingClientRect().top + 28;
    let current = groupedSuites[0].category;
    for (const group of groupedSuites) {
      const element = groupRefs.current[group.category];
      if (element && element.getBoundingClientRect().top <= threshold) {
        current = group.category;
      }
    }
    setActiveCategory((previous) => (previous === current ? previous : current));
  }

  const pendingRecommendation =
    view === "recommended" &&
    Boolean(selectedDatasetVersionId) &&
    !recommendationMatchesSelection &&
    !recommendationState.error;
  const showLibraryList =
    items.length > 0 && !pendingRecommendation && filtered.length > 0;

  const selectedRequirementProfile = selectedDatasetVersionId ? profile : null;

  const selectedRecommendation = selectedId
    ? recommendationMap.get(String(selectedId)) ?? null
    : null;
  const selectedDataset = datasetVersionOptions.find(
    (option) => option.id === selectedDatasetVersionId,
  );

  const studioHrefFor = (suite: SuiteRecord) => {
    const boundDatasetId =
      !isTemplate(suite) && suite.dataset_version_id
        ? String(suite.dataset_version_id)
        : selectedDatasetVersionId || undefined;
    return buildStudioHref(String(suite.id), boundDatasetId);
  };

  function clearFilters() {
    setSearch("");
    setCategoryFilter("");
    setDataNeedFilter("all");
  }

  function startCreate() {
    setEditingId(null);
    setForm({
      ...EMPTY_FORM,
      dataset_version_id: selectedDatasetVersionId || "",
    });
    setFormError(null);
    setShowForm(true);
    setActionError(null);
    setMessage(null);
  }

  function startEdit(suite: SuiteRecord) {
    setEditingId(String(suite.id));
    setForm({
      name: String(suite.name ?? ""),
      description: String(suite.description ?? ""),
      category: String(suite.category ?? "General"),
      version_label: String(suite.version_label ?? "v1.0"),
      status: String(suite.status ?? "ready"),
      pass_threshold: String(suite.pass_threshold ?? 0.9),
      dataset_version_id: String(suite.dataset_version_id ?? ""),
      specs: ((suite.evaluators ?? []) as SuiteRecord[]).map((spec) => ({
        key: String(spec.key ?? spec),
        weight: String(spec.weight ?? 1),
        threshold:
          spec.threshold == null || spec.threshold === ""
            ? ""
            : String(spec.threshold),
      })),
      hard_gate_keys: ((suite.hard_gates ?? []) as SuiteRecord[]).map((gate) =>
        String(gate.evaluator_key ?? gate.key ?? gate),
      ),
    });
    setFormError(null);
    setShowForm(true);
    setActionError(null);
    setMessage(null);
  }

  async function submitSuite(event: React.FormEvent) {
    event.preventDefault();
    setFormError(null);
    setMessage(null);
    setActionError(null);
    if (!form.name.trim()) {
      setFormError("Enter a suite name.");
      return;
    }
    if (form.specs.length === 0) {
      setFormError("Select at least one evaluator for the suite.");
      return;
    }
    setBusy(true);
    try {
      const payload: Record<string, any> = {
        name: form.name.trim(),
        description: form.description,
        category: form.category.trim() || "General",
        version_label: form.version_label.trim() || "v1.0",
        dataset_version_id: form.dataset_version_id || null,
        evaluators: form.specs.map((spec) => {
          const entry: Record<string, any> = {
            key: spec.key,
            weight: Number(spec.weight) > 0 ? Number(spec.weight) : 1,
          };
          if (spec.threshold.trim() !== "") entry.threshold = Number(spec.threshold);
          return entry;
        }),
        hard_gates: form.hard_gate_keys.map((key) => ({
          evaluator_key: key,
          reason: "Hard gate failed",
        })),
        pass_threshold: Number(form.pass_threshold),
      };
      if (editingId) {
        payload.status = form.status;
        await api.testSuites.update(editingId, payload);
        setMessage("Test suite updated and a new immutable version was recorded.");
      } else {
        const created = await api.testSuites.create(payload);
        setMessage("Test suite created.");
        if (created?.id) setSelectedId(String(created.id));
      }
      setShowForm(false);
      setEditingId(null);
      setHistoryTick((tick) => tick + 1);
      await suites.reload();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  async function duplicateSuite(suite: SuiteRecord) {
    setBusy(true);
    setMessage(null);
    setActionError(null);
    try {
      const copy = await api.testSuites.duplicate(String(suite.id), {});
      setMessage(`Cloned "${suite.name}" as a custom suite.`);
      await suites.reload();
      if (copy?.id) setSelectedId(String(copy.id));
      setHistoryTick((tick) => tick + 1);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Clone failed");
    } finally {
      setBusy(false);
    }
  }

  async function deleteSuite(suite: SuiteRecord) {
    if (!window.confirm(`Delete test suite "${suite.name}"?`)) return;
    setBusy(true);
    setMessage(null);
    setActionError(null);
    try {
      await api.testSuites.remove(String(suite.id));
      if (selectedId === suite.id) setSelectedId(null);
      setMessage("Test suite deleted.");
      await suites.reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Delete failed");
    } finally {
      setBusy(false);
    }
  }

  if (suites.loading && !suites.data) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">
        Loading test suites…
      </div>
    );
  }
  if (suites.error && !suites.data) {
    return (
      <ErrorState
        title="Could not load test suites"
        description={suites.error}
        action={<Button onClick={() => void suites.reload()}>Retry</Button>}
      />
    );
  }

  const totalRuns = items.reduce(
    (sum, suite) => sum + Number(suite.usage_count ?? 0),
    0,
  );
  const linkedSuites = items.filter((suite) => Boolean(suite.dataset_version_id)).length;
  const visibleHistory = versionHistory?.versions ?? [];
  const selectedHardGates = (selected?.hard_gates ?? []) as SuiteRecord[];
  const selectedEvaluators = (selected?.evaluators ?? []) as SuiteRecord[];
  const selectedWeightTotal = selectedEvaluators.reduce(
    (sum, spec) => sum + Math.max(0, Number(spec.weight ?? 1)),
    0,
  );

  return (
    <>
      <PageHeader
        title="Test Suites"
        description="Reusable grading standards for Benchmark Studio. Pick a suite that fits your dataset, inspect exactly how it scores, then run it."
        actions={
          <div className="flex flex-wrap gap-gutter-sm">
            <Button
              variant="secondary"
              onClick={() => {
                void suites.reload();
                setHistoryTick((tick) => tick + 1);
              }}
            >
              Refresh
            </Button>
            <PermissionButton permission="suites:write" onClick={showForm ? () => setShowForm(false) : startCreate}>
              {showForm ? "Close builder" : "New test suite"}
            </PermissionButton>
          </div>
        }
      />

      <Card padding="none">
        <dl className="grid grid-cols-2 divide-y divide-outline-variant sm:grid-cols-4 sm:divide-x sm:divide-y-0">
          <div className="px-gutter-md py-gutter-sm">
            <dt className="font-label text-label-sm uppercase text-on-surface-variant">
              Built-in templates
            </dt>
            <dd className="mt-0.5 font-headline text-headline-md tabular-nums">
              {templates.length}
            </dd>
          </div>
          <div className="px-gutter-md py-gutter-sm">
            <dt className="font-label text-label-sm uppercase text-on-surface-variant">
              Custom suites
            </dt>
            <dd className="mt-0.5 font-headline text-headline-md tabular-nums">
              {customSuites.length}
            </dd>
          </div>
          <div className="px-gutter-md py-gutter-sm">
            <dt className="font-label text-label-sm uppercase text-on-surface-variant">
              Datasets available
            </dt>
            <dd className="mt-0.5 font-headline text-headline-md tabular-nums">
              {datasetVersionOptions.length}
            </dd>
          </div>
          <div className="px-gutter-md py-gutter-sm">
            <dt className="font-label text-label-sm uppercase text-on-surface-variant">
              Suite runs recorded
            </dt>
            <dd className="mt-0.5 flex flex-wrap items-baseline gap-x-gutter-sm">
              <span className="font-headline text-headline-md tabular-nums">{totalRuns}</span>
              <span className="font-body text-body-sm text-on-surface-variant">
                {linkedSuites} suite{linkedSuites === 1 ? "" : "s"} bound to a dataset
              </span>
            </dd>
          </div>
        </dl>
      </Card>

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
        <SuiteBuilder
          key={editingId ?? "new-suite"}
          mode={editingId ? "edit" : "create"}
          form={form}
          onChange={setForm}
          evaluatorOptions={evaluatorOptions}
          datasetVersionOptions={datasetVersionOptions}
          profile={builderProfile}
          profileLoading={builderProfileState.loading}
          formError={formError}
          busy={busy}
          onSubmit={submitSuite}
          onCancel={() => {
            setShowForm(false);
            setEditingId(null);
            setFormError(null);
          }}
        />
      ) : null}

      <Card padding="sm">
        <div className="flex flex-col gap-gutter-sm">
          <div
            className="inline-flex w-fit max-w-full flex-wrap items-center gap-1 rounded-md border border-outline-variant bg-surface-container-low p-1"
            role="group"
            aria-label="Suite library views"
          >
            {VIEWS.map((item) => {
              const active = view === item.id;
              const count =
                item.id === "recommended"
                  ? recommendedTotal
                  : item.id === "custom"
                    ? customSuites.length
                    : items.length;
              return (
                <button
                  key={item.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setView(item.id)}
                  className={`inline-flex items-center gap-gutter-xs rounded px-gutter-sm py-1 font-label text-label-md transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                    active
                      ? "bg-primary text-on-primary"
                      : "text-on-surface-variant hover:bg-surface-container-lowest hover:text-on-surface"
                  }`}
                >
                  {item.label}
                  <span
                    className={`rounded-full px-1.5 py-0.5 font-mono text-mono-sm ${
                      active
                        ? "bg-primary-container text-on-primary-container"
                        : "bg-surface-container-lowest text-on-surface-variant"
                    }`}
                  >
                    {count}
                  </span>
                </button>
              );
            })}
          </div>

          <div className="grid gap-gutter-md md:grid-cols-2 xl:grid-cols-4">
            <FormField id="suite-search" label="Search suites">
              <Input
                id="suite-search"
                type="search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Name, evaluator, dataset…"
              />
            </FormField>
            <FormField id="suite-dataset-fit" label="Check fit for dataset">
              <Select
                id="suite-dataset-fit"
                value={selectedDatasetVersionId}
                onChange={(event) => setSelectedDatasetVersionId(event.target.value)}
              >
                <option value="">No dataset selected</option>
                {datasetVersionOptions.map((option) => (
                  <option key={option.id} value={option.id}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField id="suite-category-filter" label="Category">
              <Select
                id="suite-category-filter"
                value={categoryFilter}
                onChange={(event) => setCategoryFilter(event.target.value)}
              >
                <option value="">All categories</option>
                {categories.map((category) => (
                  <option key={category} value={category}>
                    {titleCase(category)}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField id="suite-data-filter" label="Case data needed">
              <Select
                id="suite-data-filter"
                value={dataNeedFilter}
                onChange={(event) => setDataNeedFilter(event.target.value)}
              >
                <option value="all">Any data need</option>
                <option value="none">No special case fields</option>
                {dataNeedOptions.map((option) => (
                  <option key={option.key} value={option.key}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </FormField>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-gutter-sm border-t border-outline-variant pt-gutter-sm">
            <p className="font-body text-body-sm text-on-surface-variant">
              Showing {filtered.length} of {items.length} suites
              {selectedDataset
                ? ` · ${recommendedTotal} compatible with ${selectedDataset.datasetName}`
                : ""}
            </p>
            {recommendationState.loading && selectedDatasetVersionId ? (
              <span className="font-body text-body-sm text-on-surface-variant" role="status">
                Checking dataset compatibility…
              </span>
            ) : recommendationState.error ? (
              <span className="font-body text-body-sm text-error" role="alert">
                Fit check failed: {recommendationState.error}
              </span>
            ) : null}
          </div>
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-gutter-lg xl:grid-cols-[minmax(0,1fr)_440px]">
        <div
          className={`flex min-w-0 flex-col gap-gutter-sm ${
            showLibraryList ? WORKSPACE_PANE_CLASS : ""
          }`}
        >
          {items.length === 0 ? (
            <Card>
              <EmptyState
                title="No test suites"
                description="Create a custom suite or clone a built-in template to get started."
                action={<PermissionButton permission="suites:write" onClick={startCreate}>New test suite</PermissionButton>}
              />
            </Card>
          ) : pendingRecommendation ? (
            <Card>
              <p
                role="status"
                className="font-body text-body-md text-on-surface-variant"
              >
                Checking which suites fit{" "}
                {selectedDataset ? selectedDataset.datasetName : "this dataset"}…
              </p>
            </Card>
          ) : filtered.length === 0 ? (
            <Card>
              {view === "recommended" && !selectedDatasetVersionId ? (
                <EmptyState
                  title="Choose a dataset to see recommendations"
                  description="Pick a dataset version above and this view will rank suites that have every field your cases need."
                />
              ) : view === "recommended" ? (
                <EmptyState
                  title="No compatible suites for this dataset"
                  description="The suites that remain need fields your selected dataset does not provide. Open All suites to inspect what is missing."
                  action={
                    <Button variant="secondary" onClick={() => setView("all")}>
                      Show all suites
                    </Button>
                  }
                />
              ) : (
                <EmptyState
                  compact
                  title="No matching suites"
                  description="Adjust your search, category, or case data filters."
                  action={
                    <Button variant="secondary" onClick={clearFilters}>
                      Clear filters
                    </Button>
                  }
                />
              )}
            </Card>
          ) : (
            <>
              <div className="flex flex-col gap-gutter-sm rounded-md border border-outline-variant bg-surface-container-lowest px-gutter-md py-gutter-sm">
                <div className="flex flex-wrap items-baseline justify-between gap-x-gutter-sm gap-y-1">
                  <h2 className="font-headline text-headline-sm">Suite library</h2>
                  <span className="font-body text-body-sm text-on-surface-variant">
                    {filtered.length} suite{filtered.length === 1 ? "" : "s"} · jump to
                    category
                  </span>
                </div>
                <nav
                  aria-label="Jump to suite category"
                  className="flex flex-wrap items-center gap-gutter-xs"
                >
                  {groupedSuites.map(({ category, suites: groupSuites }) => {
                    const active = activeCategory === category;
                    return (
                      <button
                        key={category}
                        type="button"
                        aria-pressed={active}
                        onClick={() => jumpToCategory(category)}
                        className={`inline-flex shrink-0 items-center gap-gutter-xs rounded-full border px-gutter-sm py-1 font-label text-label-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                          active
                            ? "border-primary bg-primary text-on-primary"
                            : "border-outline-variant bg-surface-container-low text-on-surface-variant hover:bg-surface-container hover:text-on-surface"
                        }`}
                      >
                        {titleCase(category)}
                        <span
                          className={`rounded-full px-1.5 py-0.5 font-mono text-mono-sm ${
                            active
                              ? "bg-primary-container text-on-primary-container"
                              : "bg-surface-container-lowest"
                          }`}
                        >
                          {groupSuites.length}
                        </span>
                      </button>
                    );
                  })}
                </nav>
              </div>

              <ScrollRegion
                ref={listRef}
                label="Test suite library"
                onScroll={handleListScroll}
                className="min-h-0 flex-1 rounded-md pb-gutter-sm pr-1"
              >
                <div className="flex flex-col gap-gutter-md">
                  {groupedSuites.map(({ category, suites: groupSuites }) => (
                    <section
                      key={category}
                      ref={(node) => {
                        groupRefs.current[category] = node;
                      }}
                      className="rounded-md border border-outline-variant bg-surface-container-lowest"
                    >
                      <div className="sticky top-0 z-10 flex items-center justify-between gap-gutter-sm rounded-t-md border-b border-outline-variant bg-surface-container-lowest/95 px-gutter-md py-gutter-xs backdrop-blur-sm">
                        <h3 className="font-label text-label-md uppercase text-on-surface">
                          {titleCase(category)}
                        </h3>
                        <span className="font-mono text-mono-sm text-on-surface-variant">
                          {groupSuites.length} suite
                          {groupSuites.length === 1 ? "" : "s"}
                        </span>
                      </div>
                      <ul className="divide-y divide-outline-variant overflow-hidden rounded-b-md">
                        {groupSuites.map((suite) => {
                          const builtIn = isTemplate(suite);
                          const isSelected = selectedId === suite.id;
                          const suiteId = String(suite.id);
                          const recommendation = selectedDatasetVersionId
                            ? recommendationMap.get(suiteId)
                            : null;
                          const status = runStatusPresentation(suite.run_status);
                          const suiteEvaluators = (suite.evaluators ?? []) as SuiteRecord[];
                          const evaluatorNames = suiteEvaluators.map((spec) =>
                            evaluatorDisplayName(String(spec.key ?? spec), evaluatorMap),
                          );
                          const hardGateCount = ((suite.hard_gates ?? []) as SuiteRecord[])
                            .length;
                          const requirements = (suite.data_requirements ??
                            []) as Requirement[];
                          const lastRun = suite.last_run as
                            | Record<string, any>
                            | null
                            | undefined;
                          return (
                            <li
                              key={suiteId}
                              className={`relative transition-colors ${
                                isSelected
                                  ? "bg-primary-soft"
                                  : "hover:bg-surface-container-low/70"
                              }`}
                            >
                              {isSelected ? (
                                <span
                                  aria-hidden="true"
                                  className="absolute inset-y-0 left-0 w-0.5 bg-primary"
                                />
                              ) : null}
                              <div className="flex flex-col gap-gutter-sm px-gutter-md py-gutter-md">
                                <div className="flex flex-col gap-gutter-sm md:flex-row md:items-start md:justify-between">
                                  <div className="min-w-0">
                                    <div className="flex flex-wrap items-center gap-x-gutter-sm gap-y-gutter-xs">
                                      <button
                                        type="button"
                                        aria-pressed={isSelected}
                                        onClick={() => {
                                          setSelectedId(suiteId);
                                          setMessage(null);
                                          detailPanel.reveal();
                                        }}
                                        className={`text-left font-headline text-headline-sm underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                                          isSelected
                                            ? "text-primary"
                                            : "text-on-surface hover:underline"
                                        }`}
                                      >
                                        {suite.name}
                                      </button>
                                      <Badge variant="outline">
                                        {String(suite.version_label || "v1.0")}
                                      </Badge>
                                      <Badge variant={builtIn ? "outline" : "primary"}>
                                        {builtIn ? "Template" : "Custom"}
                                      </Badge>
                                      <Badge variant={status.variant} dot>
                                        {status.label}
                                      </Badge>
                                      {recommendation ? (
                                        <Badge
                                          variant={
                                            recommendation.compatible
                                              ? "success"
                                              : "warning"
                                          }
                                        >
                                          {recommendation.compatible
                                            ? `Fits · ${recommendation.score}`
                                            : "Missing fields"}
                                        </Badge>
                                      ) : null}
                                    </div>
                                    <p className="mt-1 line-clamp-2 max-w-[68ch] font-body text-body-sm text-on-surface-variant">
                                      {suite.description || "No description provided."}
                                    </p>
                                  </div>
                                  <div className="flex shrink-0 flex-wrap items-center gap-gutter-xs">
                                    {builtIn ? (
                                      <PermissionButton permission="suites:write"
                                        size="sm"
                                        variant="secondary"
                                        disabled={busy}
                                        onClick={() => void duplicateSuite(suite)}
                                      >
                                        Clone
                                      </PermissionButton>
                                    ) : null}
                                    <Link
                                      href={studioHrefFor(suite)}
                                      className={buttonClassName({ size: "sm" })}
                                    >
                                      Use in Studio →
                                    </Link>
                                  </div>
                                </div>

                                <div className="grid gap-gutter-sm lg:grid-cols-2">
                                  <div className="flex min-w-0 flex-wrap items-center gap-gutter-xs">
                                    <span className="font-label text-label-sm uppercase text-on-surface-variant">
                                      Needs
                                    </span>
                                    <RequirementChips
                                      requirements={requirements}
                                      profile={selectedRequirementProfile}
                                    />
                                  </div>
                                  <p className="min-w-0 font-body text-body-sm text-on-surface-variant">
                                    <span className="font-label text-label-sm uppercase">
                                      Checks ·{" "}
                                    </span>
                                    {evaluatorNames.length > 0
                                      ? evaluatorNames.slice(0, 3).join(" · ") +
                                        (evaluatorNames.length > 3
                                          ? ` +${evaluatorNames.length - 3} more`
                                          : "")
                                      : "No evaluators"}
                                  </p>
                                </div>

                                <div className="flex flex-wrap items-center justify-between gap-x-gutter-md gap-y-gutter-xs border-t border-outline-variant/70 pt-gutter-sm font-body text-body-sm text-on-surface-variant">
                                  <dl className="flex flex-wrap items-center gap-x-gutter-md gap-y-1">
                                    <div className="flex items-baseline gap-1">
                                      <dt className="font-label text-label-sm uppercase">
                                        Evaluators
                                      </dt>
                                      <dd className="font-mono text-mono-sm text-on-surface">
                                        {suiteEvaluators.length}
                                      </dd>
                                    </div>
                                    <div className="flex items-baseline gap-1">
                                      <dt className="font-label text-label-sm uppercase">
                                        Hard gates
                                      </dt>
                                      <dd className="font-mono text-mono-sm text-on-surface">
                                        {hardGateCount}
                                      </dd>
                                    </div>
                                    <div className="flex items-baseline gap-1">
                                      <dt className="font-label text-label-sm uppercase">
                                        Pass ≥
                                      </dt>
                                      <dd className="font-mono text-mono-sm text-on-surface">
                                        {formatPct(suite.pass_threshold ?? 0)}
                                      </dd>
                                    </div>
                                  </dl>
                                  {formatDate(suite.updated_at || suite.created_at) !==
                                  "—" ? (
                                    <span>
                                      Updated{" "}
                                      {formatDate(suite.updated_at || suite.created_at)}
                                    </span>
                                  ) : null}
                                </div>

                                <p className="font-body text-body-sm text-on-surface-variant">
                                  {lastRun ? (
                                    <>
                                      Last run:{" "}
                                      <span className="text-on-surface">
                                        {String(lastRun.name ?? "Run")}
                                      </span>
                                      {lastRun.quality_score != null
                                        ? ` · quality ${formatPct(lastRun.quality_score)}`
                                        : ""}
                                      {lastRun.pass_rate != null
                                        ? ` · pass rate ${formatPct(lastRun.pass_rate)}`
                                        : ""}
                                    </>
                                  ) : (
                                    "No runs recorded yet."
                                  )}
                                </p>
                              </div>
                            </li>
                          );
                        })}
                      </ul>
                    </section>
                  ))}
                </div>
              </ScrollRegion>
            </>
          )}
        </div>

        <aside
          ref={detailPanel.ref}
          className={`scrollbar-subtle scroll-mt-24 xl:sticky xl:top-20 xl:self-start xl:overflow-y-auto ${
            showLibraryList ? WORKSPACE_PANE_CLASS : "xl:max-h-[calc(100vh-6rem)]"
          }`}
        >
          <Card>
            <h2 className="font-headline text-headline-sm">Suite decision panel</h2>
            {!selected ? (
              <p className="mt-gutter-sm font-body text-body-md text-on-surface-variant">
                Select a suite to see why to choose it, what it checks, which data it needs,
                how scoring works, and where it has run.
              </p>
            ) : (
              <div className="mt-gutter-md flex flex-col gap-gutter-md font-body text-body-sm">
                <div>
                  <p className="font-headline text-headline-sm text-on-surface">
                    {selected.name}
                  </p>
                  <p className="mt-1 text-on-surface-variant">
                    {selected.description || "No description provided."}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-gutter-xs">
                    <Badge variant="neutral">
                      {titleCase(String(selected.category || "general"))}
                    </Badge>
                    <Badge variant="outline">
                      {String(selected.version_label || "v1.0")}
                    </Badge>
                    <Badge variant={isTemplate(selected) ? "outline" : "primary"}>
                      {isTemplate(selected) ? "Template" : "Custom"}
                    </Badge>
                    {isTemplate(selected) ? (
                      <Badge variant="neutral">Immutable</Badge>
                    ) : null}
                  </div>
                </div>

                <div className="flex flex-wrap gap-gutter-sm border-b border-outline-variant pb-gutter-md">
                  <Link
                    href={studioHrefFor(selected)}
                    className={buttonClassName({ size: "sm" })}
                  >
                    Run in Benchmark Studio →
                  </Link>
                  {isTemplate(selected) ? (
                    <PermissionButton permission="suites:write"
                      size="sm"
                      variant="secondary"
                      disabled={busy}
                      onClick={() => void duplicateSuite(selected)}
                    >
                      Clone as custom
                    </PermissionButton>
                  ) : (
                    <>
                      <PermissionButton permission="suites:write"
                        size="sm"
                        variant="secondary"
                        onClick={() => startEdit(selected)}
                      >
                        Edit
                      </PermissionButton>
                      <PermissionButton permission="suites:write"
                        size="sm"
                        variant="ghost"
                        disabled={busy}
                        onClick={() => void duplicateSuite(selected)}
                      >
                        Duplicate
                      </PermissionButton>
                      <PermissionButton permission="suites:write"
                        size="sm"
                        variant="ghost"
                        disabled={busy}
                        onClick={() => void deleteSuite(selected)}
                      >
                        Delete
                      </PermissionButton>
                    </>
                  )}
                </div>

                {selectedDatasetVersionId ? (
                  selectedRecommendation ? (
                    <div
                      className={`rounded-md border p-gutter-sm ${
                        selectedRecommendation.compatible
                          ? "border-primary-tint bg-primary-soft"
                          : "border-warning bg-warning-container/50"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                        <p className="font-label text-label-md">
                          {selectedRecommendation.compatible
                            ? "Fits selected dataset"
                            : "Not fully compatible with selected dataset"}
                        </p>
                        <Badge
                          variant={
                            selectedRecommendation.compatible ? "success" : "warning"
                          }
                        >
                          Score {selectedRecommendation.score}/100
                        </Badge>
                      </div>
                      <p className="mt-1 text-on-surface-variant">
                        {selectedRecommendation.reason}
                        {selectedDataset
                          ? ` · ${selectedDataset.datasetName}`
                          : ""}
                      </p>
                    </div>
                  ) : null
                ) : (
                  <p className="text-on-surface-variant">
                    Select a dataset above to check whether this suite fits its case fields.
                  </p>
                )}

                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    What it checks
                  </p>
                  {selectedEvaluators.length === 0 ? (
                    <p className="mt-1 text-on-surface-variant">
                      No evaluators configured.
                    </p>
                  ) : (
                    <ul className="mt-2 flex flex-col gap-gutter-xs">
                      {selectedEvaluators.map((spec) => {
                        const key = String(spec.key ?? spec);
                        const evaluator = evaluatorMap.get(key);
                        const weight = Math.max(0, Number(spec.weight ?? 1));
                        const weightPct =
                          selectedWeightTotal > 0
                            ? Math.round((weight / selectedWeightTotal) * 100)
                            : 0;
                        const threshold =
                          spec.threshold != null
                            ? Number(spec.threshold)
                            : Number(
                                evaluator?.threshold ?? evaluator?.default_threshold ?? 0,
                              );
                        const needs = evaluatorRequirements(key, evaluatorMap);
                        const isHardGate = selectedHardGates.some(
                          (gate) =>
                            String(gate.evaluator_key ?? gate.key ?? gate) === key,
                        );
                        return (
                          <li
                            key={key}
                            className="rounded border border-outline-variant px-gutter-sm py-gutter-xs"
                          >
                            <div className="flex flex-wrap items-start justify-between gap-gutter-sm">
                              <span className="font-label text-label-md">
                                {evaluatorDisplayName(key, evaluatorMap)}
                              </span>
                              <span className="font-mono text-mono-sm text-on-surface-variant">
                                {weightPct}% weight · threshold {formatPct(threshold)}
                              </span>
                            </div>
                            <p className="mt-0.5 text-on-surface-variant">
                              {String(evaluator?.description ?? "Custom evaluator")}
                            </p>
                            <div className="mt-1 flex flex-wrap items-center gap-gutter-xs">
                              <Badge variant="outline">
                                {needs.length > 0
                                  ? `Needs: ${needs.map((item) => item.label).join(", ")}`
                                  : "No special fields"}
                              </Badge>
                              {isHardGate ? (
                                <Badge variant="error">Hard gate</Badge>
                              ) : null}
                            </div>
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </div>

                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Scoring rule
                  </p>
                  <dl className="mt-2 grid grid-cols-2 gap-gutter-sm">
                    <div className="rounded border border-outline-variant px-gutter-sm py-gutter-xs">
                      <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                        Overall pass
                      </dt>
                      <dd className="mt-0.5 font-mono text-mono-sm">
                        {formatPct(selected.pass_threshold ?? 0)} weighted score
                      </dd>
                    </div>
                    <div className="rounded border border-outline-variant px-gutter-sm py-gutter-xs">
                      <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                        Hard gates
                      </dt>
                      <dd className="mt-0.5">
                        {selectedHardGates.length > 0
                          ? `${selectedHardGates.length} blocking check${
                              selectedHardGates.length === 1 ? "" : "s"
                            }`
                          : "None"}
                      </dd>
                    </div>
                  </dl>
                  {selectedHardGates.length > 0 ? (
                    <ul className="mt-2 flex flex-col gap-gutter-xs">
                      {selectedHardGates.map((gate) => {
                        const key = String(gate.evaluator_key ?? gate);
                        return (
                          <li
                            key={key}
                            className="rounded border border-error/30 bg-error-container/40 px-gutter-sm py-gutter-xs text-on-error-container"
                          >
                            <span className="font-label text-label-md">
                              {evaluatorDisplayName(key, evaluatorMap)}
                            </span>
                            {gate.reason
                              ? ` — ${String(gate.reason)}. Failure blocks release even if the weighted score passes.`
                              : " — Failure blocks release even if the weighted score passes."}
                          </li>
                        );
                      })}
                    </ul>
                  ) : (
                    <p className="mt-2 text-on-surface-variant">
                      Only the overall weighted score decides pass/fail.
                    </p>
                  )}
                </div>

                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Required case fields
                  </p>
                  <div className="mt-2">
                    <RequirementChips
                      requirements={(selected.data_requirements ?? []) as Requirement[]}
                      profile={selectedRequirementProfile}
                    />
                  </div>
                  {selected.dataset_version_id ? (
                    <div className="mt-2 rounded border border-outline-variant px-gutter-sm py-gutter-xs">
                      <p className="font-label text-label-sm uppercase text-on-surface-variant">
                        Bound dataset
                      </p>
                      <p className="mt-0.5">
                        {selected.dataset_name || "Unknown dataset"}
                        {selected.dataset_version_label
                          ? ` · ${selected.dataset_version_label}`
                          : ""}{" "}
                        · {selected.case_count ?? 0} cases
                      </p>
                    </div>
                  ) : (
                    <p className="mt-2 text-on-surface-variant">
                      No dataset bound.{" "}
                      {isTemplate(selected)
                        ? "Templates are reusable across datasets."
                        : "Edit this suite to bind a default dataset version."}
                    </p>
                  )}
                </div>

                {((selected.dataset_recommendations ?? []) as SuiteRecord[]).length >
                0 ? (
                  <div>
                    <p className="font-label text-label-sm uppercase text-on-surface-variant">
                      Best-fit datasets in this workspace
                    </p>
                    <ul className="mt-2 flex flex-col gap-gutter-xs">
                      {((selected.dataset_recommendations ?? []) as SuiteRecord[]).map(
                        (recommendation) => (
                          <li
                            key={String(recommendation.dataset_version_id)}
                            className="flex flex-wrap items-start justify-between gap-gutter-sm rounded border border-outline-variant px-gutter-sm py-gutter-xs"
                          >
                            <div className="min-w-0">
                              <p className="font-label text-label-md">
                                {String(recommendation.dataset_name)}
                              </p>
                              <p className="text-on-surface-variant">
                                {String(recommendation.version_label)} ·{" "}
                                {recommendation.case_count} cases ·{" "}
                                {recommendation.compatible
                                  ? `compatible (${recommendation.score})`
                                  : `needs ${(recommendation.missing_fields ?? []).join(
                                      ", ",
                                    )}`}
                              </p>
                            </div>
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => {
                                setSelectedDatasetVersionId(
                                  String(recommendation.dataset_version_id),
                                );
                                setView("recommended");
                              }}
                            >
                              Check fit
                            </Button>
                          </li>
                        ),
                      )}
                    </ul>
                  </div>
                ) : null}

                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Last run
                  </p>
                  {selected.last_run ? (
                    <div className="mt-2 rounded border border-outline-variant px-gutter-sm py-gutter-xs">
                      <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                        <p className="font-label text-label-md">
                          {String(selected.last_run.name ?? "Run")}
                        </p>
                        <Badge
                          variant={runStatusPresentation(selected.last_run.run_status).variant}
                          dot
                        >
                          {runStatusPresentation(selected.last_run.run_status).label}
                        </Badge>
                      </div>
                      <p className="mt-1 text-on-surface-variant">
                        {selected.last_run.code ? `${selected.last_run.code} · ` : ""}
                        {selected.last_run.quality_score != null
                          ? `Quality ${formatPct(selected.last_run.quality_score)} · `
                          : ""}
                        {selected.last_run.pass_rate != null
                          ? `Pass rate ${formatPct(selected.last_run.pass_rate)} · `
                          : ""}
                        {formatDate(
                          selected.last_run.completed_at ||
                            selected.last_run.created_at,
                        )}
                      </p>
                      <div className="mt-1 flex flex-wrap gap-gutter-sm">
                        {selected.last_run.report_id ? (
                          <Link
                            href={`/reports?report_id=${encodeURIComponent(
                              String(selected.last_run.report_id),
                            )}`}
                            className="font-label text-label-sm text-primary underline-offset-2 hover:underline"
                          >
                            Open report
                          </Link>
                        ) : null}
                        <Link
                          href={`/executions?experiment_id=${encodeURIComponent(
                            String(selected.last_run.experiment_id),
                          )}`}
                          className="font-label text-label-sm text-primary underline-offset-2 hover:underline"
                        >
                          Open experiment
                        </Link>
                      </div>
                    </div>
                  ) : (
                    <p className="mt-1 text-on-surface-variant">
                      No run has used this suite yet. Recorded runs:{" "}
                      {selected.usage_count ?? 0}.
                    </p>
                  )}
                </div>

                <div className="border-t border-outline-variant pt-gutter-md">
                  <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                    <p className="font-label text-label-sm uppercase text-on-surface-variant">
                      Version history
                    </p>
                    <Badge variant="outline">
                      {selected.versions_count ?? visibleHistory.length ?? 1} version
                      {(selected.versions_count ?? 1) === 1 ? "" : "s"}
                    </Badge>
                  </div>
                  <p className="mt-1 text-on-surface-variant">
                    Versions are immutable snapshots of scoring configuration.
                  </p>
                  {historyLoading ? (
                    <p className="mt-2 text-on-surface-variant">
                      Loading version history…
                    </p>
                  ) : historyError ? (
                    <div className="mt-2 flex flex-wrap items-center gap-gutter-sm">
                      <p role="alert" className="text-error">
                        {historyError}
                      </p>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => setHistoryTick((tick) => tick + 1)}
                      >
                        Retry
                      </Button>
                    </div>
                  ) : (
                    <ul className="mt-2 flex flex-col gap-gutter-xs">
                      {visibleHistory.map((version: SuiteRecord) => (
                        <li
                          key={String(version.id)}
                          className="rounded border border-outline-variant px-gutter-sm py-gutter-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                            <span className="font-label text-label-md">
                              {String(version.version_label)}
                            </span>
                            <div className="flex flex-wrap items-center gap-gutter-xs">
                              {version.current ? (
                                <Badge variant="success">Current</Badge>
                              ) : null}
                              <Badge variant="neutral">
                                Immutable · rev {version.revision}
                              </Badge>
                            </div>
                          </div>
                          <p className="mt-1 text-on-surface-variant">
                            {(version.evaluators ?? []).length} evaluators ·{" "}
                            {(version.hard_gates ?? []).length} hard gates · pass{" "}
                            {formatPct(version.pass_threshold)} ·{" "}
                            {version.created_at
                              ? formatDate(version.created_at)
                              : "Built-in template release"}
                          </p>
                          <p className="mt-0.5 font-mono text-mono-sm text-on-surface-variant">
                            {(version.content_hash ?? "").slice(0, 12)}
                          </p>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            )}
          </Card>
        </aside>
      </div>
    </>
  );
}
