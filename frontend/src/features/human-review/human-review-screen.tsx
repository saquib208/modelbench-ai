"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { formatDate, formatPct, titleCase } from "@/lib/format";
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
  Select,
  Textarea,
} from "@/components/ui";

const STATUS_OPTIONS = ["pending", "in_review", "resolved", "escalated"];
const PRIORITY_OPTIONS = ["low", "medium", "high", "critical"];
const DECISION_OPTIONS = [
  { value: "accept_ai", label: "Accept AI score" },
  { value: "override_correct", label: "Override — AI was too harsh" },
  { value: "override_incorrect", label: "Override — AI was too lenient" },
  { value: "escalate", label: "Escalate to reviewer" },
];

const EMPTY_MANUAL = {
  case_label: "",
  model_label: "",
  evaluator_key: "",
  ai_score: "0.5",
  priority: "medium",
  prompt: "",
  expected_answer: "",
  model_output: "",
  judge_rationale: "",
  disagreement_note: "",
};

export function HumanReviewScreen() {
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [search, setSearch] = useState("");
  const { data, error, loading, reload } = useApi(
    () =>
      api.humanReviews.list({
        status: statusFilter || undefined,
        priority: priorityFilter || undefined,
        search: search || undefined,
      }),
    [statusFilter, priorityFilter, search],
  );
  const evaluators = useApi(() => api.evaluators.list(), []);
  const experiments = useApi(() => api.experiments.list({ limit: 100 }), []);

  const items = useMemo(
    () => (Array.isArray(data) ? (data as Record<string, any>[]) : []),
    [data],
  );
  const experimentNames = useMemo(() => {
    const map = new Map<string, string>();
    for (const experiment of experiments.data ?? []) {
      map.set(experiment.id, experiment.name);
    }
    return map;
  }, [experiments.data]);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const detailPanel = useDetailPanel<HTMLDivElement>();
  const selected = items.find((item) => item.id === selectedId) ?? null;

  const [decision, setDecision] = useState("");
  const [status, setStatus] = useState("pending");
  const [finalScore, setFinalScore] = useState("");
  const [reviewer, setReviewer] = useState("");
  const [priority, setPriority] = useState("medium");
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [showManual, setShowManual] = useState(false);
  const [manual, setManual] = useState(EMPTY_MANUAL);

  useEffect(() => {
    if (!selected) return;
    setDecision(selected.decision ? String(selected.decision) : "");
    setStatus(String(selected.status ?? "pending"));
    setFinalScore(selected.final_score == null ? "" : String(selected.final_score));
    setReviewer(String(selected.reviewer ?? ""));
    setPriority(String(selected.priority ?? "medium"));
    setComment(String(selected.comment ?? ""));
    setActionError(null);
  }, [selectedId]); // eslint-disable-line react-hooks/exhaustive-deps

  const counts = useMemo(() => {
    const pending = items.filter((item) => item.status === "pending").length;
    const escalated = items.filter((item) => item.status === "escalated").length;
    const resolved = items.filter((item) => item.status === "resolved").length;
    const highPriority = items.filter(
      (item) => item.priority === "high" || item.priority === "critical",
    ).length;
    return { pending, escalated, resolved, highPriority };
  }, [items]);

  async function submitDecision(event: React.FormEvent) {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setMessage(null);
    setActionError(null);
    try {
      const payload: Record<string, any> = {
        priority,
        reviewer: reviewer.trim(),
        comment,
      };
      if (finalScore.trim() !== "") payload.final_score = Number(finalScore);
      if (decision) {
        payload.decision = decision;
      } else {
        payload.status = status;
      }
      await api.humanReviews.update(selected.id, payload);
      setMessage("Review updated.");
      await reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Update failed");
    } finally {
      setBusy(false);
    }
  }

  async function submitManual(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    setActionError(null);
    try {
      const created = await api.humanReviews.create({
        case_label: manual.case_label.trim(),
        model_label: manual.model_label.trim(),
        evaluator_key: manual.evaluator_key.trim(),
        ai_score: Number(manual.ai_score),
        priority: manual.priority,
        prompt: manual.prompt,
        expected_answer: manual.expected_answer,
        model_output: manual.model_output,
        judge_rationale: manual.judge_rationale,
        disagreement_note: manual.disagreement_note,
      });
      setMessage("Manual review item created.");
      setShowManual(false);
      setManual(EMPTY_MANUAL);
      await reload();
      if (created?.id) setSelectedId(created.id);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Create failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading && !data) {
    return (
      <div className="font-body text-body-md text-on-surface-variant">
        Loading human reviews…
      </div>
    );
  }
  if (error && !data) {
    return (
      <ErrorState
        title="Could not load human reviews"
        description={error}
        action={<Button onClick={() => void reload()}>Retry</Button>}
      />
    );
  }

  const evaluatorItems = evaluators.data ?? [];

  return (
    <>
      <PageHeader
        title="Human Review Queue"
        description="Adjudicate uncertain LLM-judge scores, override false positives, and escalate reviewer disagreements."
        actions={
          <div className="flex flex-wrap gap-gutter-sm">
            <a
              href={api.humanReviews.calibrationExportUrl()}
              download
              className="inline-flex items-center rounded border border-outline-variant bg-surface-container-lowest px-gutter-md py-gutter-xs font-label text-label-md text-on-surface hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              Export calibration CSV
            </a>
            <PermissionButton permission="reviews:write" onClick={() => setShowManual((value) => !value)}>
              {showManual ? "Close form" : "New manual review"}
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
      {actionError ? (
        <p
          role="alert"
          className="rounded border border-error/30 bg-error-container px-gutter-md py-gutter-sm font-body text-body-sm text-on-error-container"
        >
          {actionError}
        </p>
      ) : null}

      <div className="grid grid-cols-2 gap-gutter-sm sm:gap-gutter-md sm:grid-cols-2 xl:grid-cols-4">
        {[
          { label: "Pending", value: counts.pending },
          { label: "Escalated", value: counts.escalated },
          { label: "Resolved", value: counts.resolved },
          { label: "High / critical priority", value: counts.highPriority },
        ].map((card) => (
          <Card key={card.label} className="flex min-w-0 flex-col gap-gutter-sm">
            <p className="font-label text-label-sm uppercase text-on-surface-variant">
              {card.label}
            </p>
            <p className="font-headline text-headline-lg tabular-nums text-on-surface">
              {card.value}
            </p>
          </Card>
        ))}
      </div>

      {showManual ? (
        <Card>
          <h2 className="font-headline text-headline-sm">Create manual review item</h2>
          <form onSubmit={submitManual} className="mt-gutter-md grid gap-gutter-md md:grid-cols-2">
            <FormField id="hr-case" label="Case label" required>
              <Input
                id="hr-case"
                value={manual.case_label}
                onChange={(event) =>
                  setManual({ ...manual, case_label: event.target.value })
                }
                required
              />
            </FormField>
            <FormField id="hr-model" label="Model label" required>
              <Input
                id="hr-model"
                value={manual.model_label}
                onChange={(event) =>
                  setManual({ ...manual, model_label: event.target.value })
                }
                required
              />
            </FormField>
            <FormField id="hr-evaluator" label="Evaluator" required>
              <Select
                id="hr-evaluator"
                value={manual.evaluator_key}
                onChange={(event) =>
                  setManual({ ...manual, evaluator_key: event.target.value })
                }
                required
              >
                <option value="">Select evaluator</option>
                {evaluatorItems.map((evaluator: any) => (
                  <option key={String(evaluator.key)} value={String(evaluator.key)}>
                    {String(evaluator.name ?? evaluator.key)}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField id="hr-score" label="AI score (0-1)" required>
              <Input
                id="hr-score"
                type="number"
                min="0"
                max="1"
                step="0.01"
                value={manual.ai_score}
                onChange={(event) =>
                  setManual({ ...manual, ai_score: event.target.value })
                }
                required
              />
            </FormField>
            <FormField id="hr-priority" label="Priority">
              <Select
                id="hr-priority"
                value={manual.priority}
                onChange={(event) =>
                  setManual({ ...manual, priority: event.target.value })
                }
              >
                {PRIORITY_OPTIONS.map((option) => (
                  <option key={option} value={option}>
                    {titleCase(option)}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField id="hr-prompt" label="Prompt">
              <Textarea
                id="hr-prompt"
                rows={2}
                value={manual.prompt}
                onChange={(event) =>
                  setManual({ ...manual, prompt: event.target.value })
                }
              />
            </FormField>
            <FormField id="hr-expected" label="Expected answer">
              <Textarea
                id="hr-expected"
                rows={2}
                value={manual.expected_answer}
                onChange={(event) =>
                  setManual({ ...manual, expected_answer: event.target.value })
                }
              />
            </FormField>
            <FormField id="hr-output" label="Model output">
              <Textarea
                id="hr-output"
                rows={2}
                value={manual.model_output}
                onChange={(event) =>
                  setManual({ ...manual, model_output: event.target.value })
                }
              />
            </FormField>
            <FormField id="hr-rationale" label="Judge rationale">
              <Textarea
                id="hr-rationale"
                rows={2}
                value={manual.judge_rationale}
                onChange={(event) =>
                  setManual({ ...manual, judge_rationale: event.target.value })
                }
              />
            </FormField>
            <FormField id="hr-note" label="Disagreement note" className="md:col-span-2">
              <Textarea
                id="hr-note"
                rows={2}
                value={manual.disagreement_note}
                onChange={(event) =>
                  setManual({ ...manual, disagreement_note: event.target.value })
                }
              />
            </FormField>
            <div className="md:col-span-2">
              <PermissionButton permission="reviews:write" type="submit" disabled={busy}>
                {busy ? "Creating…" : "Create review"}
              </PermissionButton>
            </div>
          </form>
        </Card>
      ) : null}

      <div className="grid grid-cols-1 gap-gutter-md xl:grid-cols-[minmax(0,1fr)_440px]">
        <Card padding="none" className="overflow-hidden">
          <div className="flex flex-col gap-gutter-md border-b border-outline-variant p-gutter-md">
            <div>
              <h2 className="font-headline text-headline-sm">Review queue</h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                {items.length} review item{items.length === 1 ? "" : "s"} matching filters.
              </p>
            </div>
            <div className="grid gap-gutter-sm sm:grid-cols-3">
              <FormField id="hr-search" label="Search">
                <Input
                  id="hr-search"
                  type="search"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Code, model, evaluator"
                />
              </FormField>
              <FormField id="hr-status-filter" label="Status">
                <Select
                  id="hr-status-filter"
                  value={statusFilter}
                  onChange={(event) => setStatusFilter(event.target.value)}
                >
                  <option value="">All statuses</option>
                  {STATUS_OPTIONS.map((option) => (
                    <option key={option} value={option}>
                      {titleCase(option)}
                    </option>
                  ))}
                </Select>
              </FormField>
              <FormField id="hr-priority-filter" label="Priority">
                <Select
                  id="hr-priority-filter"
                  value={priorityFilter}
                  onChange={(event) => setPriorityFilter(event.target.value)}
                >
                  <option value="">All priorities</option>
                  {PRIORITY_OPTIONS.map((option) => (
                    <option key={option} value={option}>
                      {titleCase(option)}
                    </option>
                  ))}
                </Select>
              </FormField>
            </div>
          </div>

          {items.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="No review items"
                description="Low-confidence or disputed evaluations will appear here for adjudication. You can also create a manual review item."
              />
            </div>
          ) : (
            <div className="scrollbar-subtle overflow-x-auto">
              <table className="w-full min-w-[820px] text-left">
                <caption className="sr-only">Human review queue</caption>
                <thead>
                  <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                    <th scope="col" className="px-gutter-md py-gutter-sm">Case</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Model</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Evaluator</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">AI score</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Priority</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Status</th>
                    <th scope="col" className="px-gutter-md py-gutter-sm">Created</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((review) => {
                    const isSelected = selectedId === review.id;
                    return (
                      <tr
                        key={review.id}
                        className={`border-b border-outline-variant/60 font-body text-body-sm ${
                          isSelected ? "bg-surface-container-low" : ""
                        }`}
                      >
                        <td className="px-gutter-md py-gutter-md">
                          <button
                            type="button"
                            aria-pressed={isSelected}
                            onClick={() => {
                              setSelectedId(review.id);
                              setMessage(null);
                              detailPanel.reveal();
                            }}
                            className="text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                          >
                            <span className="block font-mono text-mono-sm text-on-surface underline-offset-2 hover:underline">
                              {review.case_label || review.test_case_label || "—"}
                            </span>
                            <span className="block text-on-surface-variant">
                              {review.review_code}
                              {review.experiment_id
                                ? ` · ${experimentNames.get(review.experiment_id) ?? "Experiment"}`
                                : ""}
                            </span>
                          </button>
                        </td>
                        <td className="px-gutter-md py-gutter-md">{review.model_label || "—"}</td>
                        <td className="px-gutter-md py-gutter-md">
                          {review.evaluator_name || review.evaluator_key}
                        </td>
                        <td className="px-gutter-md py-gutter-md font-mono text-mono-sm">
                          {formatPct(review.ai_score)}
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          <Badge
                            variant={
                              review.priority === "critical" || review.priority === "high"
                                ? "error"
                                : "warning"
                            }
                          >
                            {titleCase(review.priority || "medium")}
                          </Badge>
                        </td>
                        <td className="px-gutter-md py-gutter-md">
                          <Badge
                            variant={
                              review.status === "resolved"
                                ? "success"
                                : review.status === "escalated"
                                  ? "warning"
                                  : "neutral"
                            }
                          >
                            {titleCase(review.status || "pending")}
                          </Badge>
                        </td>
                        <td className="px-gutter-md py-gutter-md text-on-surface-variant">
                          {formatDate(review.created_at)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card ref={detailPanel.ref} className="scrollbar-subtle scroll-mt-24 xl:sticky xl:top-20 xl:max-h-[calc(100vh-6rem)] xl:self-start xl:overflow-y-auto">
          <h2 className="mb-gutter-md font-headline text-headline-sm">Review details</h2>
          {!selected ? (
            <p className="font-body text-body-md text-on-surface-variant">
              Select a review item to inspect the prompt, model output, judge rationale, and
              record an adjudication.
            </p>
          ) : (
            <div className="flex flex-col gap-gutter-md font-body text-body-sm">
              <div className="flex flex-wrap items-center gap-gutter-sm">
                <span className="font-mono text-mono-sm">{selected.review_code}</span>
                <Badge variant={selected.status === "resolved" ? "success" : "neutral"}>
                  {titleCase(selected.status || "pending")}
                </Badge>
                {selected.decision ? (
                  <Badge variant="outline">{titleCase(selected.decision)}</Badge>
                ) : null}
              </div>

              <div className="grid gap-gutter-sm sm:grid-cols-2">
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Model
                  </p>
                  <p>{selected.model_label || "—"}</p>
                </div>
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Evaluator
                  </p>
                  <p>{selected.evaluator_name || selected.evaluator_key}</p>
                </div>
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    AI score
                  </p>
                  <p className="font-mono text-mono-sm">{formatPct(selected.ai_score)}</p>
                </div>
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Final score
                  </p>
                  <p className="font-mono text-mono-sm">
                    {selected.final_score == null ? "—" : formatPct(selected.final_score)}
                  </p>
                </div>
              </div>

              {selected.prompt ? (
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Prompt
                  </p>
                  <pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap rounded border border-outline-variant bg-surface-container-lowest p-gutter-sm font-mono text-mono-sm">
                    {selected.prompt}
                  </pre>
                </div>
              ) : null}
              {selected.expected_answer || selected.expected_answer === 0 ? (
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Expected answer
                  </p>
                  <p className="mt-1 whitespace-pre-wrap text-on-surface-variant">
                    {String(selected.expected_answer)}
                  </p>
                </div>
              ) : null}
              {selected.model_output ? (
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Model output
                  </p>
                  <pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap rounded border border-outline-variant bg-surface-container-lowest p-gutter-sm font-mono text-mono-sm">
                    {selected.model_output}
                  </pre>
                </div>
              ) : null}
              {selected.judge_rationale ? (
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Judge rationale
                  </p>
                  <p className="mt-1 whitespace-pre-wrap text-on-surface-variant">
                    {selected.judge_rationale}
                  </p>
                </div>
              ) : null}
              {selected.disagreement_note ? (
                <div>
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    Disagreement note
                  </p>
                  <p className="mt-1 whitespace-pre-wrap text-on-surface-variant">
                    {selected.disagreement_note}
                  </p>
                </div>
              ) : null}

              <form
                onSubmit={submitDecision}
                className="flex flex-col gap-gutter-sm border-t border-outline-variant pt-gutter-md"
              >
                <h3 className="font-headline text-headline-sm">Adjudication</h3>
                <FormField
                  id="hr-decision"
                  label="Decision"
                  hint="Selecting a decision updates the review status automatically."
                >
                  <Select
                    id="hr-decision"
                    value={decision}
                    onChange={(event) => setDecision(event.target.value)}
                  >
                    <option value="">No decision selected</option>
                    {DECISION_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </Select>
                </FormField>
                {!decision ? (
                  <FormField id="hr-detail-status" label="Status">
                    <Select
                      id="hr-detail-status"
                      value={status}
                      onChange={(event) => setStatus(event.target.value)}
                    >
                      {STATUS_OPTIONS.map((option) => (
                        <option key={option} value={option}>
                          {titleCase(option)}
                        </option>
                      ))}
                    </Select>
                  </FormField>
                ) : null}
                <div className="grid gap-gutter-sm sm:grid-cols-2">
                  <FormField id="hr-final-score" label="Final score (0-1)">
                    <Input
                      id="hr-final-score"
                      type="number"
                      min="0"
                      max="1"
                      step="0.01"
                      value={finalScore}
                      onChange={(event) => setFinalScore(event.target.value)}
                    />
                  </FormField>
                  <FormField id="hr-detail-priority" label="Priority">
                    <Select
                      id="hr-detail-priority"
                      value={priority}
                      onChange={(event) => setPriority(event.target.value)}
                    >
                      {PRIORITY_OPTIONS.map((option) => (
                        <option key={option} value={option}>
                          {titleCase(option)}
                        </option>
                      ))}
                    </Select>
                  </FormField>
                </div>
                <FormField id="hr-reviewer" label="Reviewer">
                  <Input
                    id="hr-reviewer"
                    value={reviewer}
                    onChange={(event) => setReviewer(event.target.value)}
                    placeholder="Reviewer name"
                  />
                </FormField>
                <FormField id="hr-comment" label="Comment">
                  <Textarea
                    id="hr-comment"
                    rows={3}
                    value={comment}
                    onChange={(event) => setComment(event.target.value)}
                  />
                </FormField>
                <div>
                  <PermissionButton permission="reviews:write" type="submit" disabled={busy}>
                    {busy ? "Saving…" : "Save adjudication"}
                  </PermissionButton>
                </div>
              </form>

              {Array.isArray(selected.history) && selected.history.length > 0 ? (
                <div className="border-t border-outline-variant pt-gutter-md">
                  <p className="font-label text-label-sm uppercase text-on-surface-variant">
                    History
                  </p>
                  <ol className="mt-2 flex flex-col gap-gutter-sm">
                    {selected.history.map((entry: any, index: number) => (
                      <li key={`${entry.action}-${index}`} className="text-on-surface-variant">
                        <span className="font-label text-label-md text-on-surface">
                          {titleCase(String(entry.action ?? ""))}
                        </span>{" "}
                        · {formatDate(entry.created_at)}
                        <div>{entry.detail}</div>
                      </li>
                    ))}
                  </ol>
                </div>
              ) : null}
            </div>
          )}
        </Card>
      </div>
    </>
  );
}
