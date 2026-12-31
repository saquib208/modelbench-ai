"use client";

import { useMemo, useState } from "react";
import {
  Badge,
  Button,
  PermissionButton,
  Card,
  FormField,
  Input,
  Select,
  Textarea,
} from "@/components/ui";
import { formatPct } from "@/lib/format";
import type {
  DatasetVersionOption,
  SuiteForm,
  SuiteRecord,
} from "./suite-types";
import {
  evaluatorDisplayName,
  evaluatorRequirements,
  normalizedWeightPercent,
  requirementsForSpecs,
} from "./suite-types";

export interface SuiteBuilderProps {
  mode: "create" | "edit";
  form: SuiteForm;
  onChange: (next: SuiteForm) => void;
  evaluatorOptions: SuiteRecord[];
  datasetVersionOptions: DatasetVersionOption[];
  profile: Record<string, any> | null;
  profileLoading: boolean;
  formError: string | null;
  busy: boolean;
  onSubmit: (event: React.FormEvent) => void;
  onCancel: () => void;
}

const STEPS = ["Basics", "Evaluators", "Review"] as const;

export function SuiteBuilder({
  mode,
  form,
  onChange,
  evaluatorOptions,
  datasetVersionOptions,
  profile,
  profileLoading,
  formError,
  busy,
  onSubmit,
  onCancel,
}: SuiteBuilderProps) {
  const [step, setStep] = useState(0);
  const [localError, setLocalError] = useState<string | null>(null);

  const evaluatorMap = useMemo(() => {
    const map = new Map<string, SuiteRecord>();
    for (const evaluator of evaluatorOptions) {
      map.set(String(evaluator.key), evaluator);
    }
    return map;
  }, [evaluatorOptions]);

  const requirements = useMemo(
    () => requirementsForSpecs(form.specs, evaluatorMap),
    [form.specs, evaluatorMap],
  );

  const selectedDataset = datasetVersionOptions.find(
    (option) => option.id === form.dataset_version_id,
  );

  function toggleSpec(key: string) {
    const exists = form.specs.some((spec) => spec.key === key);
    if (exists) {
      onChange({
        ...form,
        specs: form.specs.filter((spec) => spec.key !== key),
        hard_gate_keys: form.hard_gate_keys.filter((item) => item !== key),
      });
      return;
    }
    onChange({
      ...form,
      specs: [...form.specs, { key, weight: "1", threshold: "" }],
    });
  }

  function toggleHardGate(key: string) {
    onChange({
      ...form,
      hard_gate_keys: form.hard_gate_keys.includes(key)
        ? form.hard_gate_keys.filter((item) => item !== key)
        : [...form.hard_gate_keys, key],
    });
  }

  function updateSpec(key: string, patch: Partial<SuiteForm["specs"][number]>) {
    onChange({
      ...form,
      specs: form.specs.map((spec) =>
        spec.key === key ? { ...spec, ...patch } : spec,
      ),
    });
  }

  function validateStep(targetStep: number): boolean {
    if (targetStep >= 0) {
      if (!form.name.trim()) {
        setLocalError("Enter a suite name before continuing.");
        setStep(0);
        return false;
      }
      const threshold = Number(form.pass_threshold);
      if (!Number.isFinite(threshold) || threshold < 0 || threshold > 1) {
        setLocalError("Pass threshold must be a number between 0 and 1.");
        setStep(0);
        return false;
      }
    }
    if (targetStep >= 1) {
      if (form.specs.length === 0) {
        setLocalError("Select at least one evaluator.");
        setStep(1);
        return false;
      }
      for (const spec of form.specs) {
        const weight = Number(spec.weight);
        if (!Number.isFinite(weight) || weight <= 0 || weight > 10) {
          setLocalError(
            `Weight for ${evaluatorDisplayName(spec.key, evaluatorMap)} must be between 0 and 10.`,
          );
          setStep(1);
          return false;
        }
        if (spec.threshold.trim() !== "") {
          const threshold = Number(spec.threshold);
          if (!Number.isFinite(threshold) || threshold < 0 || threshold > 1) {
            setLocalError(
              `Threshold for ${evaluatorDisplayName(spec.key, evaluatorMap)} must be between 0 and 1.`,
            );
            setStep(1);
            return false;
          }
        }
      }
    }
    setLocalError(null);
    return true;
  }

  function nextStep() {
    const target = Math.min(STEPS.length - 1, step + 1);
    if (validateStep(step)) setStep(target);
  }

  function previousStep() {
    setLocalError(null);
    setStep((current) => Math.max(0, current - 1));
  }

  function submit(event: React.FormEvent) {
    if (!validateStep(STEPS.length - 1)) {
      event.preventDefault();
      return;
    }
    onSubmit(event);
  }

  const selectedSpecs = form.specs;
  const hardGates = form.hard_gate_keys;

  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-gutter-sm">
        <div>
          <h2 className="font-headline text-headline-sm">
            {mode === "edit" ? "Edit test suite" : "Create test suite"}
          </h2>
          <p className="mt-1 font-body text-body-sm text-on-surface-variant">
            Build a reusable grading contract: what to check, how to score it, and what blocks
            release.
          </p>
        </div>
        <Badge variant="outline">Step {step + 1} of {STEPS.length}</Badge>
      </div>

      <div className="mt-gutter-md flex flex-wrap gap-gutter-xs" role="group" aria-label="Builder steps">
        {STEPS.map((label, index) => {
          const active = step === index;
          return (
            <button
              key={label}
              type="button"
              aria-current={active ? "step" : undefined}
              onClick={() => {
                if (index <= step || validateStep(index)) setStep(index);
              }}
              className={`rounded-full border px-gutter-md py-gutter-xs font-label text-label-md transition-colors ${
                active
                  ? "border-primary bg-primary text-on-primary"
                  : "border-outline-variant bg-surface-container-lowest text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface"
              }`}
            >
              {index + 1}. {label}
            </button>
          );
        })}
      </div>

      {(formError || localError) ? (
        <p
          role="alert"
          className="mt-gutter-md rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-sm font-body text-body-sm text-on-error-container"
        >
          {localError ?? formError}
        </p>
      ) : null}

      <form onSubmit={submit} className="mt-gutter-md flex flex-col gap-gutter-md">
        {step === 0 ? (
          <div className="flex flex-col gap-gutter-md">
            <div className="grid gap-gutter-md md:grid-cols-2">
              <FormField id="suite-name" label="Name" required>
                <Input
                  id="suite-name"
                  value={form.name}
                  onChange={(event) => onChange({ ...form, name: event.target.value })}
                  placeholder="e.g. Support Answer Grounding Gate"
                  required
                />
              </FormField>
              <FormField id="suite-category" label="Category">
                <Input
                  id="suite-category"
                  value={form.category}
                  onChange={(event) => onChange({ ...form, category: event.target.value })}
                  placeholder="RAG, Safety, Accuracy…"
                />
              </FormField>
              <FormField id="suite-version" label="Version label">
                <Input
                  id="suite-version"
                  value={form.version_label}
                  onChange={(event) =>
                    onChange({ ...form, version_label: event.target.value })
                  }
                />
              </FormField>
              <FormField
                id="suite-threshold"
                label="Overall pass threshold (0–1)"
                hint="Weighted score required to pass. Hard gates can still block release."
              >
                <Input
                  id="suite-threshold"
                  type="number"
                  min="0"
                  max="1"
                  step="0.01"
                  value={form.pass_threshold}
                  onChange={(event) =>
                    onChange({ ...form, pass_threshold: event.target.value })
                  }
                />
              </FormField>
              <FormField
                id="suite-dataset"
                label="Default dataset version (optional)"
                hint="Custom suites can bind a dataset here. Templates stay reusable across datasets."
                className="md:col-span-2"
              >
                <Select
                  id="suite-dataset"
                  value={form.dataset_version_id}
                  onChange={(event) =>
                    onChange({ ...form, dataset_version_id: event.target.value })
                  }
                >
                  <option value="">No dataset bound</option>
                  {datasetVersionOptions.map((option) => (
                    <option key={option.id} value={option.id}>
                      {option.label}
                    </option>
                  ))}
                </Select>
              </FormField>
              <FormField
                id="suite-description"
                label="Description"
                hint="Explain when a team should choose this suite."
                className="md:col-span-2"
              >
                <Textarea
                  id="suite-description"
                  rows={3}
                  value={form.description}
                  onChange={(event) =>
                    onChange({ ...form, description: event.target.value })
                  }
                />
              </FormField>
            </div>
            <div className="flex flex-wrap justify-between gap-gutter-sm border-t border-outline-variant pt-gutter-md">
              <Button variant="ghost" type="button" onClick={onCancel}>
                Cancel
              </Button>
              <Button type="button" onClick={nextStep}>
                Next: evaluators
              </Button>
            </div>
          </div>
        ) : null}

        {step === 1 ? (
          <div className="grid gap-gutter-md xl:grid-cols-[minmax(0,1fr)_280px]">
            <div className="flex min-w-0 flex-col gap-gutter-sm">
              <div>
                <p className="font-label text-label-md uppercase text-on-surface-variant">
                  Choose evaluators
                </p>
                <p className="mt-1 font-body text-body-sm text-on-surface-variant">
                  Each evaluator contributes to the weighted score. Mark an evaluator as a hard
                  gate when any failure should block release.
                </p>
              </div>
              <div className="grid gap-gutter-sm md:grid-cols-2">
                {evaluatorOptions.map((evaluator) => {
                  const key = String(evaluator.key);
                  const spec = form.specs.find((item) => item.key === key);
                  const checked = Boolean(spec);
                  const needs = evaluatorRequirements(key, evaluatorMap);
                  return (
                    <div
                      key={key}
                      className={`rounded border p-gutter-sm ${
                        checked
                          ? "border-primary bg-primary-soft"
                          : "border-outline-variant bg-surface-container-lowest"
                      }`}
                    >
                      <label className="flex cursor-pointer items-start gap-gutter-sm">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleSpec(key)}
                          className="mt-1 accent-primary"
                        />
                        <span className="min-w-0">
                          <span className="block font-label text-label-md">
                            {String(evaluator.name ?? key)}
                          </span>
                          <span className="block font-body text-body-sm text-on-surface-variant">
                            {String(evaluator.description ?? "")}
                          </span>
                          <span className="mt-0.5 block font-body text-body-sm text-on-surface-variant">
                            {needs.length > 0
                              ? `Needs: ${needs.map((item) => item.label).join(", ")}`
                              : "No special case fields needed"}
                          </span>
                        </span>
                      </label>
                      {spec ? (
                        <div className="mt-gutter-sm grid gap-gutter-sm sm:grid-cols-2">
                          <FormField id={`suite-weight-${key}`} label="Weight">
                            <Input
                              id={`suite-weight-${key}`}
                              type="number"
                              min="0.1"
                              max="10"
                              step="0.1"
                              value={spec.weight}
                              onChange={(event) =>
                                updateSpec(key, { weight: event.target.value })
                              }
                            />
                          </FormField>
                          <FormField id={`suite-spec-threshold-${key}`} label="Threshold (0–1)">
                            <Input
                              id={`suite-spec-threshold-${key}`}
                              type="number"
                              min="0"
                              max="1"
                              step="0.01"
                              value={spec.threshold}
                              placeholder={`Default ${formatPct(
                                evaluator.threshold ?? evaluator.default_threshold,
                              )}`}
                              onChange={(event) =>
                                updateSpec(key, { threshold: event.target.value })
                              }
                            />
                          </FormField>
                          <label className="flex items-center gap-gutter-sm font-body text-body-sm sm:col-span-2">
                            <input
                              type="checkbox"
                              checked={form.hard_gate_keys.includes(key)}
                              onChange={() => toggleHardGate(key)}
                              className="accent-primary"
                            />
                            Hard gate: block release when below threshold
                          </label>
                        </div>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            </div>

            <aside className="h-fit rounded-md border border-outline-variant bg-surface-container-low p-gutter-md">
              <p className="font-label text-label-sm uppercase text-on-surface-variant">
                Score preview
              </p>
              {selectedSpecs.length === 0 ? (
                <p className="mt-2 font-body text-body-sm text-on-surface-variant">
                  Select evaluators to see the weighted formula.
                </p>
              ) : (
                <ul className="mt-2 flex flex-col gap-gutter-xs">
                  {selectedSpecs.map((spec) => (
                    <li
                      key={spec.key}
                      className="flex items-center justify-between gap-gutter-sm font-body text-body-sm"
                    >
                      <span className="min-w-0 truncate">
                        {evaluatorDisplayName(spec.key, evaluatorMap)}
                      </span>
                      <span className="font-mono text-mono-sm">
                        {normalizedWeightPercent(selectedSpecs, spec.key)}%
                      </span>
                    </li>
                  ))}
                </ul>
              )}
              <div className="mt-gutter-md border-t border-outline-variant pt-gutter-sm">
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Hard gates
                </p>
                {hardGates.length === 0 ? (
                  <p className="mt-1 font-body text-body-sm text-on-surface-variant">
                    None. Overall score decides pass/fail.
                  </p>
                ) : (
                  <p className="mt-1 font-body text-body-sm text-on-surface">
                    {hardGates
                      .map((key) => evaluatorDisplayName(key, evaluatorMap))
                      .join(", ")}
                  </p>
                )}
              </div>
              <div className="mt-gutter-md border-t border-outline-variant pt-gutter-sm">
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Required case fields
                </p>
                <div className="mt-2 flex flex-wrap gap-gutter-xs">
                  {requirements.length === 0 ? (
                    <Badge variant="outline">No special fields</Badge>
                  ) : (
                    requirements.map((item) => {
                      const met = profile ? Boolean(profile.met?.[item.key]) : null;
                      return (
                        <Badge
                          key={item.key}
                          variant={
                            met === true ? "success" : met === false ? "error" : "outline"
                          }
                        >
                          {met === false ? "Missing: " : met === true ? "Ready: " : ""}
                          {item.label}
                        </Badge>
                      );
                    })
                  )}
                </div>
                {!form.dataset_version_id ? (
                  <p className="mt-2 font-body text-body-sm text-on-surface-variant">
                    Select a dataset in Basics to check field fit.
                  </p>
                ) : profileLoading ? (
                  <p className="mt-2 font-body text-body-sm text-on-surface-variant">
                    Checking dataset fields…
                  </p>
                ) : profile ? (
                  <p className="mt-2 font-body text-body-sm text-on-surface-variant">
                    Checked against {profile.dataset_name} ({profile.case_count} cases).
                  </p>
                ) : null}
              </div>
            </aside>

            <div className="flex flex-wrap justify-between gap-gutter-sm border-t border-outline-variant pt-gutter-md xl:col-span-2">
              <Button variant="ghost" type="button" onClick={previousStep}>
                Back
              </Button>
              <div className="flex flex-wrap gap-gutter-sm">
                <Button variant="secondary" type="button" onClick={onCancel}>
                  Cancel
                </Button>
                <Button type="button" onClick={nextStep}>
                  Review suite
                </Button>
              </div>
            </div>
          </div>
        ) : null}

        {step === 2 ? (
          <div className="flex flex-col gap-gutter-md">
            <div className="rounded-md border border-outline-variant bg-surface-container-low p-gutter-md">
              <p className="font-headline text-headline-sm">{form.name.trim() || "Untitled suite"}</p>
              <p className="mt-1 font-body text-body-sm text-on-surface-variant">
                {form.description.trim() || "No description yet."}
              </p>
              <div className="mt-2 flex flex-wrap gap-gutter-xs">
                <Badge variant="neutral">{form.category.trim() || "General"}</Badge>
                <Badge variant="outline">{form.version_label.trim() || "v1.0"}</Badge>
                <Badge variant="outline">
                  Pass threshold {formatPct(Number(form.pass_threshold))}
                </Badge>
                <Badge variant="outline">
                  {selectedDataset ? selectedDataset.label : "No dataset bound"}
                </Badge>
              </div>
            </div>

            <div className="grid gap-gutter-md md:grid-cols-2">
              <div className="rounded-md border border-outline-variant p-gutter-md">
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Weighted scoring
                </p>
                <ul className="mt-2 flex flex-col gap-gutter-xs">
                  {selectedSpecs.map((spec) => {
                    const evaluator = evaluatorMap.get(spec.key);
                    const threshold =
                      spec.threshold.trim() !== ""
                        ? Number(spec.threshold)
                        : Number(evaluator?.threshold ?? evaluator?.default_threshold ?? 0);
                    return (
                      <li
                        key={spec.key}
                        className="flex flex-wrap items-center justify-between gap-gutter-sm rounded border border-outline-variant px-gutter-sm py-gutter-xs font-body text-body-sm"
                      >
                        <span>
                          {evaluatorDisplayName(spec.key, evaluatorMap)}
                          {form.hard_gate_keys.includes(spec.key) ? (
                            <Badge variant="error" className="ml-2">
                              Hard gate
                            </Badge>
                          ) : null}
                        </span>
                        <span className="font-mono text-mono-sm text-on-surface-variant">
                          {normalizedWeightPercent(selectedSpecs, spec.key)}% · threshold{" "}
                          {formatPct(threshold)}
                        </span>
                      </li>
                    );
                  })}
                </ul>
                <p className="mt-2 font-body text-body-sm text-on-surface-variant">
                  Overall score must reach {formatPct(Number(form.pass_threshold))}.
                  {form.hard_gate_keys.length > 0
                    ? " Any hard-gate failure blocks release regardless of the overall score."
                    : " No hard gates are configured."}
                </p>
              </div>
              <div className="rounded-md border border-outline-variant p-gutter-md">
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Data fit
                </p>
                <div className="mt-2 flex flex-wrap gap-gutter-xs">
                  {requirements.length === 0 ? (
                    <Badge variant="outline">No special case fields</Badge>
                  ) : (
                    requirements.map((item) => {
                      const met = profile ? Boolean(profile.met?.[item.key]) : null;
                      return (
                        <Badge
                          key={item.key}
                          variant={
                            met === true ? "success" : met === false ? "error" : "outline"
                          }
                        >
                          {met === false ? "Missing: " : met === true ? "Ready: " : ""}
                          {item.label}
                        </Badge>
                      );
                    })
                  )}
                </div>
                {profile ? (
                  <p className="mt-2 font-body text-body-sm text-on-surface-variant">
                    {requirements.some((item) => !profile.met?.[item.key])
                      ? `${profile.dataset_name} is missing some required fields. The suite can still be saved, but those evaluators may return not-applicable results.`
                      : `${profile.dataset_name} provides every field this suite needs.`}
                  </p>
                ) : (
                  <p className="mt-2 font-body text-body-sm text-on-surface-variant">
                    {form.dataset_version_id
                      ? "Dataset field check unavailable right now."
                      : "No dataset selected. Field fit will be checked when you run the suite."}
                  </p>
                )}
              </div>
            </div>

            <div className="flex flex-wrap justify-between gap-gutter-sm border-t border-outline-variant pt-gutter-md">
              <Button variant="ghost" type="button" onClick={previousStep}>
                Back
              </Button>
              <div className="flex flex-wrap gap-gutter-sm">
                <Button variant="secondary" type="button" onClick={onCancel}>
                  Cancel
                </Button>
                <PermissionButton permission="suites:write" type="submit" disabled={busy}>
                  {busy ? "Saving…" : mode === "edit" ? "Update suite" : "Create suite"}
                </PermissionButton>
              </div>
            </div>
          </div>
        ) : null}
      </form>
    </Card>
  );
}
