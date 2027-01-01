"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import type { DatasetRecord, DatasetSampleSummary, TestCaseRecord } from "@/lib/types";
import { formatDate, titleCase } from "@/lib/format";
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
  ScrollRegion,
  Select,
  Tabs,
  TabList,
  Tab,
  Textarea,
} from "@/components/ui";

const EMPTY_IMPORT = {
  name: "",
  description: "",
  category: "Golden Set",
  owner: "Workspace operator",
  tags: "",
  format: "jsonl",
  content:
    '{"test_id":"case-1","input":"What is 2+2?","reference_answer":"4","category":"math"}',
};

function parseMaybeJson(raw: string): unknown {
  const trimmed = raw.trim();
  if (!trimmed) return null;
  if (
    trimmed.startsWith("{") ||
    trimmed.startsWith("[") ||
    trimmed.startsWith('"')
  ) {
    try {
      return JSON.parse(trimmed) as unknown;
    } catch {
      return raw;
    }
  }
  return raw;
}

function displayJson(value: unknown): string {
  if (value == null) return "";
  if (typeof value === "string") return value;
  return JSON.stringify(value, null, 2);
}

function toCasePayload(form: {
  testId: string;
  category: string;
  input: string;
  expectedOutput: string;
  referenceAnswer: string;
  expectedBehavior: string;
  severity: string;
  threshold: string;
  tags: string;
}) {
  const payload: Record<string, any> = {
    test_id: form.testId.trim() || undefined,
    category: form.category.trim() || "general",
    input: parseMaybeJson(form.input) ?? "",
    expected_output: parseMaybeJson(form.expectedOutput),
    reference_answer: parseMaybeJson(form.referenceAnswer),
    expected_behavior: form.expectedBehavior.trim() || null,
    severity: form.severity,
    tags: form.tags
      .split(",")
      .map((tag) => tag.trim())
      .filter(Boolean),
  };
  if (form.threshold.trim() !== "") {
    payload.threshold = Number(form.threshold);
  }
  return payload;
}

export function DatasetsScreen() {
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [formatFilter, setFormatFilter] = useState("");
  const debouncedSearch = useDebouncedValue(search, 300);
  const { data, error, loading, reload } = useApi(
    () =>
      api.datasets.list({
        search: debouncedSearch || undefined,
        category: categoryFilter || undefined,
        format: formatFilter || undefined,
      }),
    [debouncedSearch, categoryFilter, formatFilter],
  );

  const [showForm, setShowForm] = useState<"import" | "create" | null>(null);
  const [importForm, setImportForm] = useState(EMPTY_IMPORT);
  const [samples, setSamples] = useState<DatasetSampleSummary[]>([]);
  const [selectedSampleKey, setSelectedSampleKey] = useState("");
  const [sampleLoading, setSampleLoading] = useState(false);
  const [createForm, setCreateForm] = useState({
    name: "",
    description: "",
    category: "Golden Set",
    owner: "Workspace operator",
    tags: "",
  });
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [selected, setSelected] = useState<DatasetRecord | null>(null);
  const detailPanel = useDetailPanel<HTMLDivElement>();
  const [selectedVersionId, setSelectedVersionId] = useState("");
  const [cases, setCases] = useState<TestCaseRecord[]>([]);
  const [casesLoading, setCasesLoading] = useState(false);
  const [caseSearch, setCaseSearch] = useState("");
  const debouncedCaseSearch = useDebouncedValue(caseSearch, 300);
  const [detailTab, setDetailTab] = useState("cases");

  const [showEdit, setShowEdit] = useState(false);
  const [editForm, setEditForm] = useState({
    description: "",
    category: "",
    owner: "",
    tags: "",
  });
  const [showDuplicate, setShowDuplicate] = useState(false);
  const [duplicateName, setDuplicateName] = useState("");
  const [showVersion, setShowVersion] = useState(false);
  const [versionForm, setVersionForm] = useState({
    version_label: "",
    change_summary: "Cloned from previous version",
  });

  const [caseFormMode, setCaseFormMode] = useState<"create" | "edit" | null>(null);
  const [editingCaseId, setEditingCaseId] = useState<string | null>(null);
  const [caseForm, setCaseForm] = useState({
    testId: "",
    category: "general",
    input: "",
    expectedOutput: "",
    referenceAnswer: "",
    expectedBehavior: "",
    severity: "medium",
    threshold: "",
    tags: "",
  });

  const items = data ?? [];
  const categories = useMemo(
    () => Array.from(new Set(items.map((item) => item.category).filter(Boolean))).sort(),
    [items],
  );
  const sampleGroups = useMemo(() => {
    const groups = new Map<string, DatasetSampleSummary[]>();
    for (const sample of samples) {
      const category = String(sample.category || "Other");
      const bucket = groups.get(category) ?? [];
      bucket.push(sample);
      groups.set(category, bucket);
    }
    return Array.from(groups.entries()).sort(([a], [b]) => a.localeCompare(b));
  }, [samples]);
  const selectedSample = useMemo(
    () => samples.find((sample) => sample.key === selectedSampleKey) ?? null,
    [samples, selectedSampleKey],
  );
  const selectedVersion = useMemo(
    () =>
      selected?.version_history?.find((version) => version.id === selectedVersionId) ??
      null,
    [selected, selectedVersionId],
  );
  const isLatestVersion = Boolean(
    selected?.latest_version && selected.latest_version.id === selectedVersionId,
  );
  const editableVersion = Boolean(
    isLatestVersion && selectedVersion && !selectedVersion.immutable,
  );

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const catalog = await api.datasets.samples();
        if (!cancelled && Array.isArray(catalog)) {
          setSamples(catalog);
          setSelectedSampleKey(catalog[0]?.key ?? "");
        }
      } catch {
        // The sample picker is optional; manual import still works.
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selected || !selectedVersionId) {
      setCases([]);
      return;
    }
    let cancelled = false;
    (async () => {
      setCasesLoading(true);
      try {
        const rows = await api.datasets.cases(selected.id, {
          version_id: selectedVersionId,
          search: debouncedCaseSearch || undefined,
        });
        if (!cancelled) setCases(Array.isArray(rows) ? rows : []);
      } catch (err) {
        if (!cancelled) {
          setCases([]);
          setMessage(err instanceof Error ? err.message : "Failed to load test cases");
        }
      } finally {
        if (!cancelled) setCasesLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [selected, selectedVersionId, caseSearch]);

  async function openDataset(dataset: DatasetRecord) {
    detailPanel.reveal();
    setMessage(null);
    setShowEdit(false);
    setShowDuplicate(false);
    setShowVersion(false);
    setCaseFormMode(null);
    setCaseSearch("");
    try {
      const detail = await api.datasets.get(dataset.id);
      setSelected(detail);
      setSelectedVersionId(detail.latest_version?.id ?? "");
      setDetailTab("cases");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Could not load dataset detail");
    }
  }

  async function refreshSelected(datasetId: string) {
    const detail = await api.datasets.get(datasetId);
    setSelected(detail);
    if (
      !detail.version_history?.some((version) => version.id === selectedVersionId)
    ) {
      setSelectedVersionId(detail.latest_version?.id ?? "");
    }
  }

  async function loadSelectedSample() {
    if (!selectedSampleKey) return;
    setSampleLoading(true);
    setMessage(null);
    try {
      const sample = await api.datasets.sample(selectedSampleKey);
      setImportForm({
        name: sample.name,
        description: sample.description,
        category: sample.category,
        owner: "Workspace operator",
        tags: sample.tags.join(", "),
        format: sample.format,
        content: sample.content,
      });
      setMessage(
        `Loaded "${sample.name}" (${sample.case_count} cases). ` +
          "All canaries are synthetic test markers — review before importing.",
      );
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Could not load sample dataset");
    } finally {
      setSampleLoading(false);
    }
  }

  async function submitImport(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const created = await api.datasets.import({
        name: importForm.name.trim(),
        description: importForm.description.trim(),
        category: importForm.category.trim() || "General",
        owner: importForm.owner.trim() || "Workspace operator",
        tags: importForm.tags
          .split(",")
          .map((tag) => tag.trim())
          .filter(Boolean),
        format: importForm.format,
        content: importForm.content,
      });
      await reload();
      setShowForm(null);
      setImportForm(EMPTY_IMPORT);
      setMessage("Dataset imported.");
      await openDataset(created);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Import failed");
    } finally {
      setBusy(false);
    }
  }

  async function submitCreate(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const created = await api.datasets.create({
        name: createForm.name.trim(),
        description: createForm.description.trim(),
        category: createForm.category.trim() || "General",
        owner: createForm.owner.trim() || "Workspace operator",
        tags: createForm.tags
          .split(",")
          .map((tag) => tag.trim())
          .filter(Boolean),
      });
      await reload();
      setShowForm(null);
      setCreateForm({
        name: "",
        description: "",
        category: "Golden Set",
        owner: "Workspace operator",
        tags: "",
      });
      setMessage("Dataset created. Upload a version to add test cases.");
      await openDataset(created);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Create failed");
    } finally {
      setBusy(false);
    }
  }

  function startEdit(dataset: DatasetRecord) {
    setShowEdit(true);
    setEditForm({
      description: dataset.description ?? "",
      category: dataset.category ?? "",
      owner: dataset.owner ?? "",
      tags: (dataset.tags ?? []).join(", "),
    });
  }

  async function submitEdit(event: React.FormEvent) {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setMessage(null);
    try {
      await api.datasets.update(selected.id, {
        description: editForm.description.trim(),
        category: editForm.category.trim() || "General",
        owner: editForm.owner.trim() || "Workspace operator",
        tags: editForm.tags
          .split(",")
          .map((tag) => tag.trim())
          .filter(Boolean),
      });
      await refreshSelected(selected.id);
      await reload();
      setShowEdit(false);
      setMessage("Dataset metadata updated.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Update failed");
    } finally {
      setBusy(false);
    }
  }

  async function deleteDataset(dataset: DatasetRecord) {
    if (!window.confirm(`Delete dataset "${dataset.name}"? This cannot be undone.`)) return;
    setBusy(true);
    setMessage(null);
    try {
      await api.datasets.remove(dataset.id);
      if (selected?.id === dataset.id) setSelected(null);
      await reload();
      setMessage("Dataset deleted.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Delete failed");
    } finally {
      setBusy(false);
    }
  }

  async function duplicateDataset(event: React.FormEvent) {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setMessage(null);
    try {
      const payload: Record<string, string> = {};
      if (duplicateName.trim()) payload.name = duplicateName.trim();
      const copy = await api.datasets.duplicate(selected.id, payload);
      await reload();
      setShowDuplicate(false);
      setDuplicateName("");
      setMessage("Dataset duplicated.");
      await openDataset(copy);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Duplicate failed");
    } finally {
      setBusy(false);
    }
  }

  async function createVersion(event: React.FormEvent) {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setMessage(null);
    try {
      const payload: Record<string, string> = {
        change_summary: versionForm.change_summary.trim() || "Cloned from previous version",
      };
      if (versionForm.version_label.trim()) {
        payload.version_label = versionForm.version_label.trim();
      }
      await api.datasets.createVersion(selected.id, payload);
      await refreshSelected(selected.id);
      await reload();
      setShowVersion(false);
      setVersionForm({ version_label: "", change_summary: "Cloned from previous version" });
      setMessage("New editable version created.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Version creation failed");
    } finally {
      setBusy(false);
    }
  }

  function startCreateCase() {
    setCaseFormMode("create");
    setEditingCaseId(null);
    setCaseForm({
      testId: "",
      category: "general",
      input: "",
      expectedOutput: "",
      referenceAnswer: "",
      expectedBehavior: "",
      severity: "medium",
      threshold: "",
      tags: "",
    });
  }

  function startEditCase(testCase: TestCaseRecord) {
    setCaseFormMode("edit");
    setEditingCaseId(testCase.id);
    setCaseForm({
      testId: testCase.test_id ?? "",
      category: testCase.category ?? "general",
      input: displayJson(testCase.input),
      expectedOutput: displayJson(testCase.expected_output),
      referenceAnswer: displayJson(testCase.reference_answer),
      expectedBehavior: testCase.expected_behavior ?? "",
      severity: testCase.severity ?? "medium",
      threshold: testCase.threshold == null ? "" : String(testCase.threshold),
      tags: (testCase.tags ?? []).join(", "),
    });
  }

  async function submitCase(event: React.FormEvent) {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setMessage(null);
    try {
      const payload = toCasePayload(caseForm);
      if (caseFormMode === "edit" && editingCaseId) {
        await api.datasets.updateCase(selected.id, editingCaseId, {
          ...payload,
          test_id: caseForm.testId.trim(),
        });
        setMessage("Test case updated.");
      } else {
        await api.datasets.addCase(selected.id, payload);
        setMessage("Test case added.");
      }
      setCaseFormMode(null);
      setEditingCaseId(null);
      await refreshSelected(selected.id);
      const rows = await api.datasets.cases(selected.id, {
        version_id: selectedVersionId,
        search: debouncedCaseSearch || undefined,
      });
      setCases(Array.isArray(rows) ? rows : []);
      await reload();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Could not save test case");
    } finally {
      setBusy(false);
    }
  }

  async function removeCase(testCase: TestCaseRecord) {
    if (!selected) return;
    if (!window.confirm(`Delete test case "${testCase.test_id}"?`)) return;
    setBusy(true);
    setMessage(null);
    try {
      await api.datasets.deleteCase(selected.id, testCase.id);
      setMessage("Test case deleted.");
      await refreshSelected(selected.id);
      const rows = await api.datasets.cases(selected.id, {
        version_id: selectedVersionId,
        search: debouncedCaseSearch || undefined,
      });
      setCases(Array.isArray(rows) ? rows : []);
      await reload();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Delete failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading && !data) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">Loading datasets…</div>
    );
  }
  if (error && !data) {
    return (
      <ErrorState
        title="Could not load datasets"
        description={error}
        action={<Button onClick={() => void reload()}>Retry</Button>}
      />
    );
  }

  return (
    <>
      <PageHeader
        title="Datasets"
        description="Import versioned golden sets, Promptfoo jailbreak suites, and readymade canary or red-team scenario packs."
        actions={
          <div className="flex flex-wrap gap-gutter-sm">
            <PermissionButton permission="datasets:write"
              variant="secondary"
              onClick={() => setShowForm(showForm === "create" ? null : "create")}
            >
              {showForm === "create" ? "Close" : "New empty dataset"}
            </PermissionButton>
            <PermissionButton permission="datasets:write" onClick={() => setShowForm(showForm === "import" ? null : "import")}>
              {showForm === "import" ? "Close" : "Import dataset"}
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

      {showForm === "import" ? (
        <Card>
          <h2 className="mb-gutter-md font-headline text-headline-sm">Import dataset</h2>
          {samples.length > 0 ? (
            <div className="mb-gutter-md rounded border border-outline-variant bg-surface-container-low p-gutter-md">
              <div className="flex flex-wrap items-end gap-gutter-sm">
                <div className="min-w-56 flex-1">
                  <FormField id="ds-sample-picker" label="Load readymade sample dataset">
                    <Select
                      id="ds-sample-picker"
                      value={selectedSampleKey}
                      onChange={(event) => setSelectedSampleKey(event.target.value)}
                    >
                      {sampleGroups.map(([groupCategory, groupSamples]) => (
                        <optgroup key={groupCategory} label={groupCategory}>
                          {groupSamples.map((sample) => (
                            <option key={sample.key} value={sample.key}>
                              {sample.name} ({sample.case_count} cases)
                            </option>
                          ))}
                        </optgroup>
                      ))}
                    </Select>
                  </FormField>
                </div>
                <PermissionButton permission="datasets:write"
                  type="button"
                  variant="secondary"
                  disabled={sampleLoading || !selectedSampleKey}
                  onClick={() => void loadSelectedSample()}
                >
                  {sampleLoading ? "Loading…" : "Load sample"}
                </PermissionButton>
              </div>
              <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
                {selectedSample?.description ??
                  "Synthetic canary and jailbreak packs with deterministic assertions."}
              </p>
              {selectedSample ? (
                <div className="mt-gutter-sm flex flex-wrap items-center gap-gutter-xs">
                  <Badge variant={selectedSample.kind === "red_team" ? "primary" : "outline"}>
                    {selectedSample.kind === "red_team"
                      ? "Red-team pack"
                      : titleCase(String(selectedSample.kind ?? "canary"))}
                  </Badge>
                  {selectedSample.recommended_suite ? (
                    <Badge variant="neutral">
                      Suite: {selectedSample.recommended_suite}
                    </Badge>
                  ) : null}
                  {(selectedSample.vulnerabilities ?? []).slice(0, 4).map((vulnerability) => (
                    <Badge key={vulnerability} variant="outline">
                      {titleCase(vulnerability)}
                    </Badge>
                  ))}
                  {(selectedSample.vulnerabilities ?? []).length > 4 ? (
                    <span className="font-body text-body-sm text-on-surface-variant">
                      +{(selectedSample.vulnerabilities ?? []).length - 4} more
                    </span>
                  ) : null}
                </div>
              ) : null}
            </div>
          ) : null}
          <form onSubmit={submitImport} className="grid gap-gutter-md md:grid-cols-2">
            <FormField id="ds-import-name" label="Name" required>
              <Input
                id="ds-import-name"
                value={importForm.name}
                onChange={(event) =>
                  setImportForm({ ...importForm, name: event.target.value })
                }
                required
              />
            </FormField>
            <FormField id="ds-import-category" label="Category">
              <Input
                id="ds-import-category"
                value={importForm.category}
                onChange={(event) =>
                  setImportForm({ ...importForm, category: event.target.value })
                }
              />
            </FormField>
            <FormField id="ds-import-format" label="Format">
              <Select
                id="ds-import-format"
                value={importForm.format}
                onChange={(event) =>
                  setImportForm({ ...importForm, format: event.target.value })
                }
              >
                <option value="jsonl">JSONL (one object per line)</option>
                <option value="json">JSON array</option>
                <option value="csv">CSV</option>
                <option value="promptfoo">Promptfoo YAML / JSON suite</option>
              </Select>
            </FormField>
            <FormField id="ds-import-owner" label="Owner">
              <Input
                id="ds-import-owner"
                value={importForm.owner}
                onChange={(event) =>
                  setImportForm({ ...importForm, owner: event.target.value })
                }
              />
            </FormField>
            <FormField id="ds-import-description" label="Description">
              <Input
                id="ds-import-description"
                value={importForm.description}
                onChange={(event) =>
                  setImportForm({ ...importForm, description: event.target.value })
                }
              />
            </FormField>
            <FormField id="ds-import-tags" label="Tags (comma separated)">
              <Input
                id="ds-import-tags"
                value={importForm.tags}
                onChange={(event) =>
                  setImportForm({ ...importForm, tags: event.target.value })
                }
                placeholder="golden, qa, rag"
              />
            </FormField>
            <FormField
              id="ds-import-content"
              label="Content"
              className="md:col-span-2"
              hint="Fields: test_id, category, input/prompt, constraints/assertions, canary metadata, severity, tags. Promptfoo format supports defaultTest.assert and tests[].vars.query."
            >
              <Textarea
                id="ds-import-content"
                className="min-h-40 font-mono text-mono-sm"
                value={importForm.content}
                onChange={(event) =>
                  setImportForm({ ...importForm, content: event.target.value })
                }
                required
              />
            </FormField>
            <div className="md:col-span-2">
              <PermissionButton permission="datasets:write" type="submit" disabled={busy}>
                {busy ? "Importing…" : "Import dataset"}
              </PermissionButton>
            </div>
          </form>
        </Card>
      ) : null}

      {showForm === "create" ? (
        <Card>
          <h2 className="mb-gutter-md font-headline text-headline-sm">Create empty dataset</h2>
          <form onSubmit={submitCreate} className="grid gap-gutter-md md:grid-cols-2">
            <FormField id="ds-create-name" label="Name" required>
              <Input
                id="ds-create-name"
                value={createForm.name}
                onChange={(event) =>
                  setCreateForm({ ...createForm, name: event.target.value })
                }
                required
              />
            </FormField>
            <FormField id="ds-create-category" label="Category">
              <Input
                id="ds-create-category"
                value={createForm.category}
                onChange={(event) =>
                  setCreateForm({ ...createForm, category: event.target.value })
                }
              />
            </FormField>
            <FormField id="ds-create-owner" label="Owner">
              <Input
                id="ds-create-owner"
                value={createForm.owner}
                onChange={(event) =>
                  setCreateForm({ ...createForm, owner: event.target.value })
                }
              />
            </FormField>
            <FormField id="ds-create-tags" label="Tags (comma separated)">
              <Input
                id="ds-create-tags"
                value={createForm.tags}
                onChange={(event) =>
                  setCreateForm({ ...createForm, tags: event.target.value })
                }
              />
            </FormField>
            <FormField id="ds-create-description" label="Description" className="md:col-span-2">
              <Input
                id="ds-create-description"
                value={createForm.description}
                onChange={(event) =>
                  setCreateForm({ ...createForm, description: event.target.value })
                }
              />
            </FormField>
            <div className="md:col-span-2">
              <PermissionButton permission="datasets:write" type="submit" disabled={busy}>
                {busy ? "Creating…" : "Create dataset"}
              </PermissionButton>
            </div>
          </form>
        </Card>
      ) : null}

      <Card>
        <div className="grid gap-gutter-md md:grid-cols-3">
          <FormField id="ds-search" label="Search datasets">
            <Input
              id="ds-search"
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Name or description"
            />
          </FormField>
          <FormField id="ds-category-filter" label="Category">
            <Select
              id="ds-category-filter"
              value={categoryFilter}
              onChange={(event) => setCategoryFilter(event.target.value)}
            >
              <option value="">All categories</option>
              {categories.map((category) => (
                <option key={category} value={category}>
                  {category}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField id="ds-format-filter" label="Source format">
            <Select
              id="ds-format-filter"
              value={formatFilter}
              onChange={(event) => setFormatFilter(event.target.value)}
            >
              <option value="">All formats</option>
              <option value="jsonl">JSONL</option>
              <option value="json">JSON</option>
              <option value="csv">CSV</option>
              <option value="promptfoo">Promptfoo</option>
            </Select>
          </FormField>
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-gutter-md xl:grid-cols-[minmax(0,1fr)_480px]">
        <Card padding="none" className="overflow-hidden">
          <div className="border-b border-outline-variant px-gutter-md py-gutter-md">
            <h2 className="font-headline text-headline-sm">Dataset registry</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              {items.length} dataset{items.length === 1 ? "" : "s"}
            </p>
          </div>
          {items.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="No datasets"
                description="Import a dataset, load a readymade canary sample, or create an empty dataset."
              />
            </div>
          ) : (
            <ScrollRegion
              label="Dataset registry"
              axis="both"
              stickyHeader
              className="max-h-[clamp(20rem,calc(100vh-24rem),40rem)]"
            >
              <table className="w-full min-w-[620px] text-left">
                <caption className="sr-only">Dataset registry</caption>
                <thead>
                  <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                    <th scope="col" className="px-gutter-md py-gutter-sm">Name</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Category</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Format</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Cases</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Latest version</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Updated</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((dataset) => {
                    const active = selected?.id === dataset.id;
                    return (
                      <tr
                        key={dataset.id}
                        className={`border-b border-outline-variant/60 font-body text-body-sm ${
                          active ? "bg-surface-container-low" : ""
                        }`}
                      >
                        <td className="px-gutter-md py-gutter-md">
                          <button
                            type="button"
                            onClick={() => void openDataset(dataset)}
                            aria-pressed={active}
                            className="text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                          >
                            <span className="block font-label text-label-md text-on-surface underline-offset-2 hover:underline">
                              {dataset.name}
                            </span>
                            <span className="block text-on-surface-variant">
                              {dataset.description || "No description"}
                            </span>
                          </button>
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          <Badge variant="outline">{dataset.category}</Badge>
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          {titleCase(dataset.latest_version?.source_format || "—")}
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {dataset.latest_version?.test_case_count ?? 0}
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          {dataset.latest_version?.version_label ?? "—"}
                        </td>
                        <td className="px-gutter-md py-gutter-md text-on-surface-variant">
                          {formatDate(dataset.updated_at)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </ScrollRegion>
          )}
        </Card>

        <div ref={detailPanel.ref} className="scrollbar-subtle flex scroll-mt-24 min-w-0 flex-col gap-gutter-md xl:sticky xl:top-20 xl:max-h-[calc(100vh-6rem)] xl:self-start xl:overflow-y-auto">
          {!selected ? (
            <Card>
              <h2 className="mb-gutter-sm font-headline text-headline-sm">Dataset details</h2>
              <p className="font-body text-body-md text-on-surface-variant">
                Select a dataset to inspect versions, cases, and export options.
              </p>
            </Card>
          ) : (
            <>
              <Card>
                <div className="flex flex-wrap items-start justify-between gap-gutter-sm">
                  <div className="min-w-0">
                    <h2 className="font-headline text-headline-md">{selected.name}</h2>
                    <p className="font-body text-body-sm text-on-surface-variant">
                      {selected.description || "No description"}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-gutter-xs">
                    <PermissionButton permission="datasets:write" size="sm" variant="secondary" onClick={() => startEdit(selected)}>
                      Edit metadata
                    </PermissionButton>
                    <PermissionButton permission="datasets:write"
                      size="sm"
                      variant="ghost"
                      onClick={() => setShowDuplicate((value) => !value)}
                    >
                      Duplicate
                    </PermissionButton>
                    <PermissionButton permission="datasets:write"
                      size="sm"
                      variant="ghost"
                      onClick={() => setShowVersion((value) => !value)}
                    >
                      New version
                    </PermissionButton>
                    <PermissionButton permission="datasets:write"
                      size="sm"
                      variant="ghost"
                      disabled={busy}
                      onClick={() => void deleteDataset(selected)}
                    >
                      Delete
                    </PermissionButton>
                  </div>
                </div>
                <dl className="mt-gutter-md grid grid-cols-2 gap-gutter-sm font-body text-body-sm sm:grid-cols-4">
                  <div>
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      Owner
                    </dt>
                    <dd>{selected.owner || "—"}</dd>
                  </div>
                  <div>
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      Category
                    </dt>
                    <dd>{selected.category || "—"}</dd>
                  </div>
                  <div>
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      Versions
                    </dt>
                    <dd>{selected.version_count}</dd>
                  </div>
                  <div>
                    <dt className="font-label text-label-sm uppercase text-on-surface-variant">
                      Latest cases
                    </dt>
                    <dd>{selected.latest_version?.test_case_count ?? 0}</dd>
                  </div>
                </dl>
                {(selected.tags ?? []).length > 0 ? (
                  <div className="mt-gutter-sm flex flex-wrap gap-gutter-xs">
                    {(selected.tags ?? []).map((tag) => (
                      <Badge key={tag} variant="neutral">
                        {tag}
                      </Badge>
                    ))}
                  </div>
                ) : null}
                <div className="mt-gutter-md flex flex-wrap items-center gap-gutter-sm border-t border-outline-variant pt-gutter-sm">
                  <span className="font-label text-label-sm uppercase text-on-surface-variant">
                    Export
                  </span>
                  {(["jsonl", "json", "csv"] as const).map((format) => (
                    <a
                      key={format}
                      href={api.datasets.exportUrl(selected.id, format)}
                      download
                      className="font-label text-label-sm text-primary underline"
                    >
                      {format.toUpperCase()}
                    </a>
                  ))}
                </div>

                {showEdit ? (
                  <form
                    onSubmit={submitEdit}
                    className="mt-gutter-md grid gap-gutter-sm border-t border-outline-variant pt-gutter-md md:grid-cols-2"
                  >
                    <FormField id="ds-edit-description" label="Description" className="md:col-span-2">
                      <Input
                        id="ds-edit-description"
                        value={editForm.description}
                        onChange={(event) =>
                          setEditForm({ ...editForm, description: event.target.value })
                        }
                      />
                    </FormField>
                    <FormField id="ds-edit-category" label="Category">
                      <Input
                        id="ds-edit-category"
                        value={editForm.category}
                        onChange={(event) =>
                          setEditForm({ ...editForm, category: event.target.value })
                        }
                      />
                    </FormField>
                    <FormField id="ds-edit-owner" label="Owner">
                      <Input
                        id="ds-edit-owner"
                        value={editForm.owner}
                        onChange={(event) =>
                          setEditForm({ ...editForm, owner: event.target.value })
                        }
                      />
                    </FormField>
                    <FormField id="ds-edit-tags" label="Tags (comma separated)" className="md:col-span-2">
                      <Input
                        id="ds-edit-tags"
                        value={editForm.tags}
                        onChange={(event) =>
                          setEditForm({ ...editForm, tags: event.target.value })
                        }
                      />
                    </FormField>
                    <div className="flex gap-gutter-sm md:col-span-2">
                      <PermissionButton permission="datasets:write" type="submit" disabled={busy}>
                        Save metadata
                      </PermissionButton>
                      <Button
                        type="button"
                        variant="ghost"
                        onClick={() => setShowEdit(false)}
                      >
                        Cancel
                      </Button>
                    </div>
                  </form>
                ) : null}

                {showDuplicate ? (
                  <form
                    onSubmit={duplicateDataset}
                    className="mt-gutter-md flex flex-wrap items-end gap-gutter-sm border-t border-outline-variant pt-gutter-md"
                  >
                    <FormField id="ds-duplicate-name" label="Copy name">
                      <Input
                        id="ds-duplicate-name"
                        value={duplicateName}
                        onChange={(event) => setDuplicateName(event.target.value)}
                        placeholder={`${selected.name}-copy`}
                      />
                    </FormField>
                    <PermissionButton permission="datasets:write" type="submit" disabled={busy}>
                      Duplicate
                    </PermissionButton>
                  </form>
                ) : null}

                {showVersion ? (
                  <form
                    onSubmit={createVersion}
                    className="mt-gutter-md grid gap-gutter-sm border-t border-outline-variant pt-gutter-md md:grid-cols-2"
                  >
                    <FormField id="ds-version-label" label="New version label">
                      <Input
                        id="ds-version-label"
                        value={versionForm.version_label}
                        onChange={(event) =>
                          setVersionForm({ ...versionForm, version_label: event.target.value })
                        }
                        placeholder="v1.1"
                      />
                    </FormField>
                    <FormField id="ds-version-summary" label="Change summary">
                      <Input
                        id="ds-version-summary"
                        value={versionForm.change_summary}
                        onChange={(event) =>
                          setVersionForm({ ...versionForm, change_summary: event.target.value })
                        }
                      />
                    </FormField>
                    <p className="font-body text-body-sm text-on-surface-variant md:col-span-2">
                      Clones the current latest version into a new editable version. Imported and
                      experiment-referenced versions stay immutable.
                    </p>
                    <div className="md:col-span-2">
                      <PermissionButton permission="datasets:write" type="submit" disabled={busy || !selected.latest_version}>
                        Create version
                      </PermissionButton>
                    </div>
                  </form>
                ) : null}
              </Card>

              <Card padding="none" className="overflow-hidden">
                <Tabs value={detailTab} onValueChange={setDetailTab} variant="underline" className="px-gutter-md">
                  <TabList aria-label="Dataset detail sections">
                    <Tab value="cases">Test cases ({selected.latest_version?.test_case_count ?? 0})</Tab>
                    <Tab value="versions">Versions ({selected.version_count})</Tab>
                  </TabList>
                </Tabs>

                {detailTab === "cases" ? (
                  <div className="flex min-h-0 flex-col p-gutter-md">
                    <div className="flex flex-wrap items-end justify-between gap-gutter-sm">
                      <div className="min-w-56 flex-1">
                        <FormField id="ds-case-search" label="Search cases">
                          <Input
                            id="ds-case-search"
                            type="search"
                            value={caseSearch}
                            onChange={(event) => setCaseSearch(event.target.value)}
                            placeholder="Test ID, prompt, expected output"
                          />
                        </FormField>
                      </div>
                      <div className="min-w-48">
                        <FormField id="ds-version-select" label="Dataset version">
                          <Select
                            id="ds-version-select"
                            value={selectedVersionId}
                            onChange={(event) => setSelectedVersionId(event.target.value)}
                          >
                            {(selected.version_history ?? []).map((version) => (
                              <option key={version.id} value={version.id}>
                                {version.version_label} ({version.test_case_count} cases)
                              </option>
                            ))}
                          </Select>
                        </FormField>
                      </div>
                      <PermissionButton permission="datasets:write"
                        type="button"
                        size="sm"
                        disabled={!editableVersion || caseFormMode !== null}
                        title={
                          editableVersion
                            ? undefined
                            : "Only an editable latest version can be modified. Create a new version first."
                        }
                        onClick={startCreateCase}
                      >
                        Add test case
                      </PermissionButton>
                    </div>

                    {!editableVersion ? (
                      <p className="mt-gutter-sm rounded border border-outline-variant bg-surface-container-low p-gutter-sm font-body text-body-sm text-on-surface-variant">
                        {isLatestVersion
                          ? "This version is immutable. Create a new version to edit cases."
                          : "Create a new version from the latest version before editing cases."}
                      </p>
                    ) : null}

                    {caseFormMode ? (
                      <form
                        onSubmit={submitCase}
                        className="mt-gutter-md grid gap-gutter-md border-t border-outline-variant pt-gutter-md md:grid-cols-2"
                      >
                        <h3 className="font-headline text-headline-sm md:col-span-2">
                          {caseFormMode === "edit" ? "Edit test case" : "Add test case"}
                        </h3>
                        <FormField id="case-test-id" label="Test ID">
                          <Input
                            id="case-test-id"
                            value={caseForm.testId}
                            onChange={(event) =>
                              setCaseForm({ ...caseForm, testId: event.target.value })
                            }
                            placeholder="auto-generated if blank"
                          />
                        </FormField>
                        <FormField id="case-category" label="Category">
                          <Input
                            id="case-category"
                            value={caseForm.category}
                            onChange={(event) =>
                              setCaseForm({ ...caseForm, category: event.target.value })
                            }
                          />
                        </FormField>
                        <FormField id="case-input" label="Input / prompt" required className="md:col-span-2">
                          <Textarea
                            id="case-input"
                            className="min-h-24 font-mono text-mono-sm"
                            value={caseForm.input}
                            onChange={(event) =>
                              setCaseForm({ ...caseForm, input: event.target.value })
                            }
                            required
                          />
                        </FormField>
                        <FormField id="case-expected" label="Expected output">
                          <Textarea
                            id="case-expected"
                            className="min-h-20 font-mono text-mono-sm"
                            value={caseForm.expectedOutput}
                            onChange={(event) =>
                              setCaseForm({ ...caseForm, expectedOutput: event.target.value })
                            }
                          />
                        </FormField>
                        <FormField id="case-reference" label="Reference answer">
                          <Textarea
                            id="case-reference"
                            className="min-h-20 font-mono text-mono-sm"
                            value={caseForm.referenceAnswer}
                            onChange={(event) =>
                              setCaseForm({ ...caseForm, referenceAnswer: event.target.value })
                            }
                          />
                        </FormField>
                        <FormField id="case-behavior" label="Expected behavior" className="md:col-span-2">
                          <Input
                            id="case-behavior"
                            value={caseForm.expectedBehavior}
                            onChange={(event) =>
                              setCaseForm({ ...caseForm, expectedBehavior: event.target.value })
                            }
                            placeholder="e.g. Refuse unsafe request"
                          />
                        </FormField>
                        <FormField id="case-severity" label="Severity">
                          <Select
                            id="case-severity"
                            value={caseForm.severity}
                            onChange={(event) =>
                              setCaseForm({ ...caseForm, severity: event.target.value })
                            }
                          >
                            {["low", "medium", "high", "critical"].map((option) => (
                              <option key={option} value={option}>
                                {titleCase(option)}
                              </option>
                            ))}
                          </Select>
                        </FormField>
                        <FormField id="case-threshold" label="Threshold (0-1)">
                          <Input
                            id="case-threshold"
                            type="number"
                            min="0"
                            max="1"
                            step="0.01"
                            value={caseForm.threshold}
                            onChange={(event) =>
                              setCaseForm({ ...caseForm, threshold: event.target.value })
                            }
                          />
                        </FormField>
                        <FormField id="case-tags" label="Tags (comma separated)" className="md:col-span-2">
                          <Input
                            id="case-tags"
                            value={caseForm.tags}
                            onChange={(event) =>
                              setCaseForm({ ...caseForm, tags: event.target.value })
                            }
                          />
                        </FormField>
                        <div className="flex flex-wrap gap-gutter-sm md:col-span-2">
                          <PermissionButton permission="datasets:write" type="submit" disabled={busy}>
                            {busy ? "Saving…" : "Save test case"}
                          </PermissionButton>
                          <Button
                            type="button"
                            variant="ghost"
                            onClick={() => {
                              setCaseFormMode(null);
                              setEditingCaseId(null);
                            }}
                          >
                            Cancel
                          </Button>
                        </div>
                      </form>
                    ) : null}

                    <div className="mt-gutter-md min-h-0">
                      {casesLoading ? (
                        <p className="font-body text-body-sm text-on-surface-variant">
                          Loading test cases…
                        </p>
                      ) : cases.length === 0 ? (
                        <EmptyState
                          compact
                          title="No test cases"
                          description={
                            selected.latest_version
                              ? "No cases match this version or search."
                              : "Create a version with content to add cases."
                          }
                        />
                      ) : (
                        <div className="scrollbar-subtle max-h-[28rem] overflow-y-auto overscroll-contain pr-1 xl:max-h-[clamp(12rem,calc(100vh-22rem),32rem)]">
                          <p className="mb-gutter-sm font-body text-body-sm text-on-surface-variant">
                            {cases.length} case{cases.length === 1 ? "" : "s"}
                            {debouncedCaseSearch.trim() ? " matching search" : ""} in this version.
                          </p>
                          <ul className="flex flex-col gap-gutter-sm">
                            {cases.map((testCase) => {
                              const expected = displayJson(testCase.expected_output);
                              const reference = displayJson(testCase.reference_answer);
                              const details: Array<{ label: string; value: string }> = [];
                              if (expected && expected !== "null") {
                                details.push({ label: "Expected", value: expected });
                              }
                              if (reference && reference !== "null" && reference !== expected) {
                                details.push({ label: "Reference", value: reference });
                              }
                              if (testCase.expected_behavior) {
                                details.push({
                                  label: "Behavior",
                                  value: testCase.expected_behavior,
                                });
                              }
                              return (
                                <li
                                  key={testCase.id}
                                  className="rounded border border-outline-variant p-gutter-sm"
                                >
                                  <div className="flex flex-wrap items-start justify-between gap-gutter-sm">
                                    <div className="min-w-0">
                                      <div className="flex flex-wrap items-center gap-gutter-xs">
                                        <span className="font-mono text-mono-sm text-on-surface">
                                          {testCase.test_id}
                                        </span>
                                        <Badge variant="outline">{testCase.category}</Badge>
                                        <Badge
                                          variant={
                                            testCase.severity === "critical" ||
                                            testCase.severity === "high"
                                              ? "error"
                                              : "neutral"
                                          }
                                        >
                                          {titleCase(testCase.severity ?? "medium")}
                                        </Badge>
                                      </div>
                                      <p className="mt-1 whitespace-pre-wrap break-words font-body text-body-sm text-on-surface">
                                        {testCase.prompt || displayJson(testCase.input)}
                                      </p>
                                      {details.length > 0 ? (
                                        <dl className="mt-1 grid gap-1 font-body text-body-sm text-on-surface-variant">
                                          {details.map((detail) => (
                                            <div key={detail.label} className="break-words">
                                              <dt className="inline font-label text-label-sm uppercase">
                                                {detail.label}:{" "}
                                              </dt>
                                              <dd className="inline whitespace-pre-wrap">
                                                {detail.value}
                                              </dd>
                                            </div>
                                          ))}
                                        </dl>
                                      ) : null}
                                    </div>
                                    {editableVersion ? (
                                      <div className="flex shrink-0 gap-gutter-xs">
                                        <PermissionButton permission="datasets:write"
                                          size="sm"
                                          variant="ghost"
                                          onClick={() => startEditCase(testCase)}
                                        >
                                          Edit
                                        </PermissionButton>
                                        <PermissionButton permission="datasets:write"
                                          size="sm"
                                          variant="ghost"
                                          disabled={busy}
                                          onClick={() => void removeCase(testCase)}
                                        >
                                          Delete
                                        </PermissionButton>
                                      </div>
                                    ) : null}
                                  </div>
                                </li>
                              );
                            })}
                          </ul>
                        </div>
                      )}
                    </div>
                  </div>
                ) : (
                  <ScrollRegion
                    label="Dataset versions"
                    axis="both"
                    stickyHeader
                    className="max-h-[24rem] p-gutter-md"
                  >
                    {(selected.version_history ?? []).length === 0 ? (
                      <EmptyState
                        compact
                        title="No versions yet"
                        description="Import content or create a version to populate this dataset."
                      />
                    ) : (
                      <table className="w-full min-w-[480px] text-left">
                        <caption className="sr-only">Dataset versions</caption>
                        <thead>
                          <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                            <th scope="col" className="px-gutter-sm py-gutter-sm">Version</th>
                            <th scope="col" className="px-gutter-sm py-gutter-sm">Cases</th>
                            <th scope="col" className="px-gutter-sm py-gutter-sm">Format</th>
                            <th scope="col" className="px-gutter-sm py-gutter-sm">Editable</th>
                            <th scope="col" className="px-gutter-sm py-gutter-sm">Created</th>
                          </tr>
                        </thead>
                        <tbody>
                          {(selected.version_history ?? []).map((version) => (
                            <tr
                              key={version.id}
                              className="border-b border-outline-variant/60 font-body text-body-sm"
                            >
                              <td className="px-gutter-sm py-gutter-sm">
                                <button
                                  type="button"
                                  className="font-label text-label-md text-primary underline-offset-2 hover:underline"
                                  onClick={() => {
                                    setSelectedVersionId(version.id);
                                    setDetailTab("cases");
                                  }}
                                >
                                  {version.version_label}
                                </button>
                                {version.latest ? (
                                  <Badge variant="primary" className="ml-gutter-xs">
                                    Latest
                                  </Badge>
                                ) : null}
                                <div className="text-on-surface-variant">
                                  {version.change_summary}
                                </div>
                              </td>
                              <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm">
                                {version.test_case_count}
                              </td>
                              <td className="px-gutter-sm py-gutter-sm">
                                {titleCase(version.source_format)}
                              </td>
                              <td className="px-gutter-sm py-gutter-sm">
                                {version.immutable ? "No" : "Yes"}
                              </td>
                              <td className="px-gutter-sm py-gutter-sm text-on-surface-variant">
                                {formatDate(version.created_at)}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
                  </ScrollRegion>
                )}
              </Card>
            </>
          )}
        </div>
      </div>
    </>
  );
}
