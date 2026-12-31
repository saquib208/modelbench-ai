"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { formatPct, titleCase } from "@/lib/format";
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
  ScrollRegion,
  Select,
  Textarea,
} from "@/components/ui";

const WORKSPACE_PANE_CLASS = "xl:h-[clamp(26rem,calc(100vh-29rem),48rem)]";

type EvaluatorForm = {
  threshold: string;
  threshold_operator: string;
  enabled: boolean;
  scoring_method: string;
  judge_model: string;
  calibration_dataset: string;
  instructions: string;
};

const EMPTY_FORM: EvaluatorForm = {
  threshold: "",
  threshold_operator: "gte",
  enabled: true,
  scoring_method: "",
  judge_model: "",
  calibration_dataset: "",
  instructions: "",
};

function formFromEvaluator(item: Record<string, any>): EvaluatorForm {
  const thresholdValue = item.threshold ?? item.default_threshold;
  return {
    threshold:
      thresholdValue == null || Number.isNaN(Number(thresholdValue))
        ? ""
        : String(thresholdValue),
    threshold_operator: String(item.threshold_operator ?? "gte"),
    enabled: item.enabled !== false,
    scoring_method: String(item.scoring_method ?? ""),
    judge_model: String(item.judge_model ?? ""),
    calibration_dataset: String(item.calibration_dataset ?? ""),
    instructions: String(item.instructions ?? ""),
  };
}

export function EvaluatorsScreen() {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [engineType, setEngineType] = useState("");
  const { data, error, loading, reload } = useApi(
    () =>
      api.evaluators.list({
        search: search || undefined,
        category: category || undefined,
        engine_type: engineType || undefined,
      }),
    [search, category, engineType],
  );

  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const detailPanel = useDetailPanel();
  const listRef = useRef<HTMLDivElement>(null);
  const groupRefs = useRef<Record<string, HTMLElement | null>>({});
  const [activeCategory, setActiveCategory] = useState("");

  function selectEvaluator(key: string) {
    setSelectedKey(key);
    setMessage(null);
    setErrorMessage(null);
    detailPanel.reveal();
  }
  const [detail, setDetail] = useState<Record<string, any> | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [form, setForm] = useState<EvaluatorForm>(EMPTY_FORM);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [previewInput, setPreviewInput] = useState("What is the capital of France?");
  const [previewOutput, setPreviewOutput] = useState("The capital of France is Paris.");
  const [previewExpected, setPreviewExpected] = useState("Paris");
  const [previewResult, setPreviewResult] = useState<Record<string, any> | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const redTeam = useApi(() => api.redTeam.overview(), []);
  const deepeval = redTeam.data?.engine?.deepeval;

  const items = useMemo(
    () => (Array.isArray(data) ? (data as Record<string, any>[]) : []),
    [data],
  );
  const categories = useMemo(
    () =>
      Array.from(new Set(items.map((item) => String(item.category ?? "")).filter(Boolean))).sort(),
    [items],
  );
  const engineTypes = useMemo(
    () =>
      Array.from(
        new Set(items.map((item) => String(item.engine_type ?? "")).filter(Boolean)),
      ).sort(),
    [items],
  );
  const groupedItems = useMemo(() => {
    const groups = new Map<string, Record<string, any>[]>();
    for (const item of items) {
      const category = String(item.category || "General");
      const existing = groups.get(category);
      if (existing) existing.push(item);
      else groups.set(category, [item]);
    }
    return Array.from(groups.entries())
      .sort(([left], [right]) => left.localeCompare(right))
      .map(([category, evaluators]) => ({ category, evaluators }));
  }, [items]);

  useEffect(() => {
    if (groupedItems.length === 0) {
      setActiveCategory("");
      return;
    }
    setActiveCategory((previous) =>
      groupedItems.some((group) => group.category === previous)
        ? previous
        : groupedItems[0].category,
    );
  }, [groupedItems]);

  useEffect(() => {
    if (groupedItems.length === 0) return;
    const first = String(groupedItems[0].evaluators[0].key);
    setSelectedKey((previous) =>
      previous && items.some((item) => String(item.key) === previous)
        ? previous
        : first,
    );
  }, [groupedItems, items]);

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
    if (!container || groupedItems.length === 0) return;
    const threshold = container.getBoundingClientRect().top + 28;
    let current = groupedItems[0].category;
    for (const group of groupedItems) {
      const element = groupRefs.current[group.category];
      if (element && element.getBoundingClientRect().top <= threshold) {
        current = group.category;
      }
    }
    setActiveCategory((previous) => (previous === current ? previous : current));
  }

  useEffect(() => {
    if (!selectedKey) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    (async () => {
      setDetailLoading(true);
      setErrorMessage(null);
      try {
        const record = await api.evaluators.get(selectedKey);
        if (!cancelled) {
          setDetail(record);
          setForm(formFromEvaluator(record));
          setPreviewResult(null);
        }
      } catch (err) {
        if (!cancelled) {
          setErrorMessage(
            err instanceof Error ? err.message : "Could not load evaluator configuration",
          );
        }
      } finally {
        if (!cancelled) setDetailLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [selectedKey]);

  async function saveConfig(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedKey) return;
    setBusy(true);
    setMessage(null);
    setErrorMessage(null);
    try {
      const payload: Record<string, any> = {
        threshold_operator: form.threshold_operator,
        enabled: form.enabled,
      };
      if (form.threshold.trim() !== "") payload.threshold = Number(form.threshold);
      if (form.scoring_method.trim() !== "") payload.scoring_method = form.scoring_method.trim();
      payload.judge_model = form.judge_model.trim();
      payload.calibration_dataset = form.calibration_dataset.trim();
      payload.instructions = form.instructions;
      const updated = await api.evaluators.update(selectedKey, payload);
      setDetail(updated);
      setForm(formFromEvaluator(updated));
      setMessage("Evaluator configuration saved.");
      await reload();
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  async function runPreview(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedKey) return;
    setPreviewing(true);
    setErrorMessage(null);
    try {
      const payload: Record<string, any> = {
        input: previewInput,
        output: previewOutput,
        expected_output: previewExpected,
      };
      if (form.threshold.trim() !== "") payload.threshold = Number(form.threshold);
      const result = await api.evaluators.preview(selectedKey, payload);
      setPreviewResult(result);
    } catch (err) {
      setPreviewResult(null);
      setErrorMessage(err instanceof Error ? err.message : "Preview failed");
    } finally {
      setPreviewing(false);
    }
  }

  if (loading && !data) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">
        Loading evaluators…
      </div>
    );
  }
  if (error && !data) {
    return (
      <ErrorState
        title="Could not load evaluators"
        description={error}
        action={<Button onClick={() => void reload()}>Retry</Button>}
      />
    );
  }

  return (
    <>
      <PageHeader
        title="Evaluators"
        description="Manage deterministic and LLM-based scoring engines, thresholds, judge configuration, and calibration."
        actions={
          <Button variant="secondary" onClick={() => void reload()}>
            Refresh
          </Button>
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
      {errorMessage ? (
        <p
          role="alert"
          className="rounded border border-error/30 bg-error-container px-gutter-md py-gutter-sm font-body text-body-sm text-on-error-container"
        >
          {errorMessage}
        </p>
      ) : null}

      {deepeval ? (
        <Card
          padding="sm"
          className="flex flex-wrap items-start justify-between gap-gutter-md"
        >
          <div className="flex min-w-0 items-start gap-gutter-sm">
            <Badge
              variant={
                deepeval.available
                  ? "success"
                  : deepeval.mode === "strict"
                    ? "warning"
                    : "neutral"
              }
              dot
              className="mt-0.5"
            >
              {deepeval.available
                ? "SDK active"
                : deepeval.mode === "off"
                  ? "SDK disabled"
                  : "Native fallback"}
            </Badge>
            <div className="min-w-0">
              <p className="font-label text-label-md text-on-surface">
                DeepEval SDK bridge · mode {deepeval.mode}
              </p>
              <p className="mt-0.5 max-w-[70ch] font-body text-body-sm text-on-surface-variant">
                {Object.keys(deepeval.metric_mapping ?? {}).length} evaluators map to DeepEval
                metrics when the optional SDK is installed and a judge is configured; native
                scoring runs otherwise. Configure with <code className="font-mono text-mono-sm">{deepeval.env_var}</code>.
              </p>
            </div>
          </div>
          <code className="rounded border border-outline-variant bg-surface-container-low px-gutter-sm py-1 font-mono text-mono-sm text-on-surface-variant">
            {deepeval.install_extra}
          </code>
        </Card>
      ) : null}

      <Card>
        <div className="grid gap-gutter-md md:grid-cols-3">
          <FormField id="eval-search" label="Search evaluators">
            <Input
              id="eval-search"
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Name, key, description"
            />
          </FormField>
          <FormField id="eval-category" label="Category">
            <Select
              id="eval-category"
              value={category}
              onChange={(event) => setCategory(event.target.value)}
            >
              <option value="">All categories</option>
              {categories.map((item) => (
                <option key={item} value={item}>
                  {titleCase(item)}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="eval-engine" label="Engine type">
            <Select
              id="eval-engine"
              value={engineType}
              onChange={(event) => setEngineType(event.target.value)}
            >
              <option value="">All engines</option>
              {engineTypes.map((item) => (
                <option key={item} value={item}>
                  {titleCase(item)}
                </option>
              ))}
            </Select>
          </FormField>
        </div>
        <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
          {items.length} evaluator{items.length === 1 ? "" : "s"} shown
        </p>
      </Card>

      <div className="grid grid-cols-1 gap-gutter-lg xl:grid-cols-[minmax(0,1fr)_440px]">
        <div
          className={`flex min-w-0 flex-col gap-gutter-sm ${
            items.length > 0 ? WORKSPACE_PANE_CLASS : ""
          }`}
        >
          {items.length === 0 ? (
            <Card>
              <EmptyState
                title="No evaluators match"
                description="Adjust the search or filters to see available scoring engines."
              />
            </Card>
          ) : (
            <>
              <div className="flex flex-col gap-gutter-sm rounded-md border border-outline-variant bg-surface-container-lowest px-gutter-md py-gutter-sm">
                <div className="flex flex-wrap items-baseline justify-between gap-x-gutter-sm gap-y-1">
                  <h2 className="font-headline text-headline-sm">Evaluator library</h2>
                  <span className="font-body text-body-sm text-on-surface-variant">
                    {items.length} evaluator{items.length === 1 ? "" : "s"} · jump to category
                  </span>
                </div>
                <nav
                  aria-label="Jump to evaluator category"
                  className="flex flex-wrap items-center gap-gutter-xs"
                >
                  {groupedItems.map(({ category: groupCategory, evaluators }) => {
                    const active = activeCategory === groupCategory;
                    return (
                      <button
                        key={groupCategory}
                        type="button"
                        aria-pressed={active}
                        onClick={() => jumpToCategory(groupCategory)}
                        className={`inline-flex shrink-0 items-center gap-gutter-xs rounded-full border px-gutter-sm py-1 font-label text-label-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                          active
                            ? "border-primary bg-primary text-on-primary"
                            : "border-outline-variant bg-surface-container-low text-on-surface-variant hover:bg-surface-container hover:text-on-surface"
                        }`}
                      >
                        {titleCase(groupCategory)}
                        <span
                          className={`rounded-full px-1.5 py-0.5 font-mono text-mono-sm ${
                            active
                              ? "bg-primary-container text-on-primary-container"
                              : "bg-surface-container-lowest"
                          }`}
                        >
                          {evaluators.length}
                        </span>
                      </button>
                    );
                  })}
                </nav>
              </div>

              <ScrollRegion
                ref={listRef}
                label="Evaluator library"
                onScroll={handleListScroll}
                className="min-h-0 flex-1 rounded-md pb-gutter-sm pr-1"
              >
                <div className="flex flex-col gap-gutter-md">
                  {groupedItems.map(({ category: groupCategory, evaluators }) => (
                    <section
                      key={groupCategory}
                      ref={(node) => {
                        groupRefs.current[groupCategory] = node;
                      }}
                      className="rounded-md border border-outline-variant bg-surface-container-lowest"
                    >
                      <div className="sticky top-0 z-10 flex items-center justify-between gap-gutter-sm rounded-t-md border-b border-outline-variant bg-surface-container-lowest/95 px-gutter-md py-gutter-xs backdrop-blur-sm">
                        <h3 className="font-label text-label-md uppercase text-on-surface">
                          {titleCase(groupCategory)}
                        </h3>
                        <span className="font-mono text-mono-sm text-on-surface-variant">
                          {evaluators.length} evaluator
                          {evaluators.length === 1 ? "" : "s"}
                        </span>
                      </div>
                      <ul className="divide-y divide-outline-variant overflow-hidden rounded-b-md">
                        {evaluators.map((evaluator) => {
                          const key = String(evaluator.key);
                          const selected = selectedKey === key;
                          return (
                            <li
                              key={key}
                              className={`relative transition-colors ${
                                selected
                                  ? "bg-primary-soft"
                                  : "hover:bg-surface-container-low/70"
                              }`}
                            >
                              {selected ? (
                                <span
                                  aria-hidden="true"
                                  className="absolute inset-y-0 left-0 w-0.5 bg-primary"
                                />
                              ) : null}
                              <div className="flex flex-col gap-gutter-sm px-gutter-md py-gutter-md">
                                <div className="min-w-0">
                                  <div className="flex flex-wrap items-center gap-x-gutter-sm gap-y-gutter-xs">
                                    <button
                                      type="button"
                                      aria-pressed={selected}
                                      onClick={() => selectEvaluator(key)}
                                      className={`text-left font-headline text-headline-sm underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                                        selected
                                          ? "text-primary"
                                          : "text-on-surface hover:underline"
                                      }`}
                                    >
                                      {String(evaluator.name ?? key)}
                                    </button>
                                    <Badge
                                      variant={
                                        evaluator.engine_type === "llm_judge"
                                          ? "primary"
                                          : "outline"
                                      }
                                    >
                                      {titleCase(
                                        String(evaluator.engine_type ?? "deterministic"),
                                      )}
                                    </Badge>
                                    {evaluator.hard_gate ? (
                                      <Badge variant="error">Hard gate</Badge>
                                    ) : null}
                                    {evaluator.enabled === false ? (
                                      <Badge variant="neutral">Disabled</Badge>
                                    ) : null}
                                  </div>
                                  <p className="mt-1 line-clamp-2 max-w-[68ch] font-body text-body-sm text-on-surface-variant">
                                    {String(evaluator.description ?? "No description")}
                                  </p>
                                  <div className="mt-2 flex flex-wrap gap-gutter-xs">
                                    <Badge variant="neutral">
                                      {titleCase(String(evaluator.category ?? "general"))}
                                    </Badge>
                                    {evaluator.deepeval_supported ? (
                                      <Badge
                                        variant="primary"
                                        title={`Maps to DeepEval ${evaluator.deepeval_metric}`}
                                      >
                                        DeepEval · {evaluator.deepeval_metric}
                                      </Badge>
                                    ) : null}
                                    {evaluator.red_team_vulnerability ? (
                                      <Badge
                                        variant="outline"
                                        title="Red-team vulnerability coverage"
                                      >
                                        Red team ·{" "}
                                        {titleCase(
                                          String(evaluator.red_team_vulnerability),
                                        )}
                                      </Badge>
                                    ) : null}
                                  </div>
                                </div>

                                <div className="flex flex-wrap items-center justify-between gap-x-gutter-md gap-y-gutter-xs border-t border-outline-variant/70 pt-gutter-sm font-body text-body-sm text-on-surface-variant">
                                  <dl className="flex flex-wrap items-center gap-x-gutter-md gap-y-1">
                                    <div className="flex items-baseline gap-1">
                                      <dt className="font-label text-label-sm uppercase">
                                        Threshold
                                      </dt>
                                      <dd className="font-mono text-mono-sm text-on-surface">
                                        {evaluator.threshold_display ||
                                          `${titleCase(
                                            String(
                                              evaluator.threshold_operator ?? "gte",
                                            ),
                                          )} ${formatPct(
                                            evaluator.threshold ??
                                              evaluator.default_threshold,
                                          )}`}
                                      </dd>
                                    </div>
                                    <div className="flex items-baseline gap-1">
                                      <dt className="font-label text-label-sm uppercase">
                                        Evaluations
                                      </dt>
                                      <dd className="font-mono text-mono-sm text-on-surface">
                                        {Number(evaluator.evaluation_count ?? 0)}
                                      </dd>
                                    </div>
                                  </dl>
                                  <div className="flex items-center gap-gutter-sm">
                                    <span className="font-mono text-mono-sm">
                                      {key}
                                    </span>
                                    <PermissionButton permission="evaluators:write"
                                      size="sm"
                                      variant="secondary"
                                      onClick={() => selectEvaluator(key)}
                                    >
                                      Configure
                                    </PermissionButton>
                                  </div>
                                </div>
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
          className={`scrollbar-subtle flex min-w-0 scroll-mt-24 flex-col gap-gutter-lg xl:sticky xl:top-20 xl:self-start xl:overflow-y-auto ${
            items.length > 0 ? WORKSPACE_PANE_CLASS : "xl:max-h-[calc(100vh-6rem)]"
          }`}
        >
          <Card>
            <h2 className="font-headline text-headline-sm">Evaluator configuration</h2>
            {!selectedKey ? (
              <p className="mt-gutter-sm font-body text-body-md text-on-surface-variant">
                Select an evaluator to configure thresholds, judge settings, and instructions.
              </p>
            ) : detailLoading ? (
              <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
                Loading configuration…
              </p>
            ) : !detail ? (
              <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
                Configuration unavailable.
              </p>
            ) : (
              <form onSubmit={saveConfig} className="mt-gutter-md flex flex-col gap-gutter-md">
                <div className="min-w-0">
                  <p className="font-label text-label-md text-on-surface">{detail.name}</p>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    {detail.description}
                  </p>
                  <div className="mt-gutter-sm flex flex-wrap gap-gutter-xs">
                    {detail.deepeval_supported ? (
                      <Badge variant="primary">
                        DeepEval mapping: {detail.deepeval_metric}
                      </Badge>
                    ) : (
                      <Badge variant="outline">Native only · no DeepEval mapping</Badge>
                    )}
                    {detail.red_team_vulnerability ? (
                      <Badge variant="outline">
                        Vulnerability: {titleCase(String(detail.red_team_vulnerability))}
                      </Badge>
                    ) : null}
                  </div>
                </div>

                <div className="grid gap-gutter-sm sm:grid-cols-2">
                  <FormField id="eval-threshold" label="Threshold (0-1)">
                    <Input
                      id="eval-threshold"
                      type="number"
                      min="0"
                      max="1"
                      step="0.01"
                      value={form.threshold}
                      onChange={(event) =>
                        setForm({ ...form, threshold: event.target.value })
                      }
                    />
                  </FormField>
                  <FormField id="eval-operator" label="Threshold operator">
                    <Select
                      id="eval-operator"
                      value={form.threshold_operator}
                      onChange={(event) =>
                        setForm({ ...form, threshold_operator: event.target.value })
                      }
                    >
                      <option value="gte">Score ≥ threshold passes</option>
                      <option value="lte">Score ≤ threshold passes</option>
                    </Select>
                  </FormField>
                </div>

                <label className="flex items-center gap-gutter-sm font-body text-body-md">
                  <input
                    type="checkbox"
                    checked={form.enabled}
                    onChange={(event) =>
                      setForm({ ...form, enabled: event.target.checked })
                    }
                    className="accent-primary"
                  />
                  Enabled for new experiments
                </label>

                <FormField id="eval-scoring" label="Scoring method">
                  <Input
                    id="eval-scoring"
                    value={form.scoring_method}
                    onChange={(event) =>
                      setForm({ ...form, scoring_method: event.target.value })
                    }
                    placeholder="e.g. 0-1 similarity"
                  />
                </FormField>

                {detail.supports_judge ? (
                  <>
                    <FormField id="eval-judge-model" label="Judge model">
                      <Input
                        id="eval-judge-model"
                        value={form.judge_model}
                        onChange={(event) =>
                          setForm({ ...form, judge_model: event.target.value })
                        }
                        placeholder="e.g. gpt-4.1-mini"
                      />
                    </FormField>
                    <FormField id="eval-calibration" label="Calibration dataset">
                      <Input
                        id="eval-calibration"
                        value={form.calibration_dataset}
                        onChange={(event) =>
                          setForm({ ...form, calibration_dataset: event.target.value })
                        }
                      />
                    </FormField>
                    <FormField id="eval-instructions" label="Judge instructions">
                      <Textarea
                        id="eval-instructions"
                        rows={5}
                        value={form.instructions}
                        onChange={(event) =>
                          setForm({ ...form, instructions: event.target.value })
                        }
                      />
                    </FormField>
                  </>
                ) : null}

                <div className="flex flex-wrap gap-gutter-sm">
                  <PermissionButton permission="evaluators:write" type="submit" disabled={busy}>
                    {busy ? "Saving…" : "Save configuration"}
                  </PermissionButton>
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => {
                      setSelectedKey(null);
                      setDetail(null);
                      setPreviewResult(null);
                    }}
                  >
                    Close
                  </Button>
                </div>
              </form>
            )}
          </Card>

          {selectedKey ? (
            <Card>
              <h2 className="font-headline text-headline-sm">Preview evaluator</h2>
              <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                Test the evaluator against sample input, output, and expected answer without
                persisting a score.
              </p>
              <form onSubmit={runPreview} className="mt-gutter-md flex flex-col gap-gutter-sm">
                <FormField id="eval-preview-input" label="Input">
                  <Textarea
                    id="eval-preview-input"
                    rows={2}
                    value={previewInput}
                    onChange={(event) => setPreviewInput(event.target.value)}
                  />
                </FormField>
                <FormField id="eval-preview-output" label="Output">
                  <Textarea
                    id="eval-preview-output"
                    rows={2}
                    value={previewOutput}
                    onChange={(event) => setPreviewOutput(event.target.value)}
                  />
                </FormField>
                <FormField id="eval-preview-expected" label="Expected output">
                  <Input
                    id="eval-preview-expected"
                    value={previewExpected}
                    onChange={(event) => setPreviewExpected(event.target.value)}
                  />
                </FormField>
                <div>
                  <PermissionButton permission="evaluators:write" type="submit" size="sm" disabled={previewing}>
                    {previewing ? "Scoring…" : "Run preview"}
                  </PermissionButton>
                </div>
              </form>
              {previewResult ? (
                <div className="mt-gutter-md rounded border border-outline-variant p-gutter-md font-body text-body-sm">
                  <div className="flex flex-wrap items-center gap-gutter-sm">
                    <Badge variant={previewResult.passed ? "success" : "error"}>
                      {previewResult.passed ? "Passed" : "Failed"}
                    </Badge>
                    <span className="font-mono text-mono-sm">
                      Score {formatPct(previewResult.score)}
                    </span>
                    <span className="text-on-surface-variant">
                      Threshold {formatPct(previewResult.threshold)}
                    </span>
                    <span className="text-on-surface-variant">
                      {titleCase(String(previewResult.verdict ?? ""))}
                    </span>
                  </div>
                  {previewResult.label ? (
                    <p className="mt-1 text-on-surface-variant">
                      Label: {previewResult.label}
                    </p>
                  ) : null}
                  <p className="mt-2 text-on-surface">
                    {previewResult.rationale || "No rationale returned."}
                  </p>
                </div>
              ) : null}
            </Card>
          ) : null}
        </aside>
      </div>
    </>
  );
}
