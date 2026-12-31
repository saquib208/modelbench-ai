"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import {
  Badge,
  Button,
  Card,
  CardContent,
  EmptyState,
  FormField,
  Icon,
  Input,
  PageHeader,
  type BadgeVariant,
} from "@/components/ui";
import { useAuth } from "@/features/auth/auth-provider";
import { api } from "@/lib/api";
import { formatDate, titleCase } from "@/lib/format";
import type {
  AccessRequestApproveResult,
  AccessRequestRecord,
  PasswordResetLinkResult,
} from "@/lib/types";

type Filter = "all" | "pending" | "approved" | "rejected";

const FILTERS: { key: Filter; label: string }[] = [
  { key: "all", label: "All requests" },
  { key: "pending", label: "Needs review" },
  { key: "approved", label: "Approved" },
  { key: "rejected", label: "Rejected" },
];

const ROLE_LABELS: Record<string, string> = {
  admin: "Admin",
  qa_engineer: "QA Engineer",
  security_reviewer: "Security Reviewer",
  viewer: "Viewer",
};

function roleLabel(role: string): string {
  return ROLE_LABELS[role] ?? titleCase(role);
}

function statusVariant(status: string): BadgeVariant {
  if (status === "approved") return "success";
  if (status === "rejected") return "error";
  return "warning";
}

function statusLabel(status: string): string {
  if (status === "pending") return "Pending";
  return titleCase(status);
}

async function copyToClipboard(text: string): Promise<void> {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.appendChild(area);
  area.select();
  document.execCommand("copy");
  document.body.removeChild(area);
}

function CopyButton({
  text,
  label,
  copyKey,
  copied,
  onCopy,
}: {
  text: string;
  label: string;
  copyKey?: string;
  copied: string;
  onCopy: (text: string, key: string) => void;
}) {
  const key = copyKey ?? label;
  const isCopied = copied === key;
  return (
    <Button
      type="button"
      variant="secondary"
      size="sm"
      onClick={() => onCopy(text, key)}
      aria-label={isCopied ? `${label} copied` : label}
      className="shrink-0"
    >
      <Icon
        name={isCopied ? "check" : "copy"}
        className="h-3.5 w-3.5"
      />
      {isCopied ? "Copied" : "Copy"}
    </Button>
  );
}

function ApproveResultPanel({
  result,
  copied,
  onCopy,
  onResend,
  resending,
}: {
  result: AccessRequestApproveResult;
  copied: string;
  onCopy: (text: string, key: string) => void;
  onResend: () => void;
  resending: boolean;
}) {
  const { account } = result;
  const shareText = [
    "Your ModelBench AI account is ready",
    `Sign in: ${window.location.origin}/login`,
    `Email: ${account.email}`,
    `Role: ${roleLabel(account.role)}`,
    `Set your password: ${account.password_reset_url}`,
  ].join("\n");
  return (
    <div
      className="mt-gutter-md rounded-md border border-success/30 bg-success-container/50 p-gutter-md"
      role="status"
    >
      <div className="flex flex-wrap items-start justify-between gap-gutter-sm">
        <div>
          <p className="font-label text-label-lg text-on-surface">
            Account created
          </p>
          <p className="mt-0.5 font-body text-body-sm text-on-surface-variant">
            {result.message}
          </p>
        </div>
        <CopyButton
          text={shareText}
          label="Copy sign-in details"
          copyKey={`share:${account.id}`}
          copied={copied}
          onCopy={onCopy}
        />
      </div>
      <dl className="mt-gutter-md grid gap-gutter-md sm:grid-cols-2">
        <div>
          <dt className="font-label text-label-sm text-on-surface-variant">
            Email
          </dt>
          <dd className="mt-1 break-all font-body text-body-sm text-on-surface">
            {account.email}
          </dd>
        </div>
        <div>
          <dt className="font-label text-label-sm text-on-surface-variant">
            Role
          </dt>
          <dd className="mt-1 font-body text-body-sm text-on-surface">
            {roleLabel(account.role)}
          </dd>
        </div>
        <div className="sm:col-span-2">
          <dt className="font-label text-label-sm text-on-surface-variant">
            Password-setting link
          </dt>
          <dd className="mt-1 flex flex-wrap items-start gap-gutter-sm">
            <a
              href={account.password_reset_url}
              target="_blank"
              rel="noreferrer"
              className="min-w-0 flex-1 break-all font-body text-body-sm text-primary hover:underline"
            >
              {account.password_reset_url}
            </a>
            <CopyButton
              text={account.password_reset_url}
              label="Copy password link"
              copyKey={`password-link:${account.id}`}
              copied={copied}
              onCopy={onCopy}
            />
          </dd>
          <p className="mt-1 font-body text-body-sm text-on-surface-variant">
            Share this link securely if the email was not delivered. It expires
            after 24 hours and can be used once.
          </p>
        </div>
      </dl>
      <div className="mt-gutter-md flex flex-wrap items-center gap-gutter-sm">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          onClick={onResend}
          disabled={resending}
        >
          <Icon name="mail" className="h-3.5 w-3.5" />
          {resending ? "Sending…" : "Resend password-setting email"}
        </Button>
        <span className="font-body text-body-sm text-on-surface-variant">
          Sends a fresh link and shows a copyable link if delivery fails.
        </span>
      </div>
    </div>
  );
}

function ResetLinkPanel({
  result,
  copied,
  onCopy,
}: {
  result: PasswordResetLinkResult;
  copied: string;
  onCopy: (text: string, key: string) => void;
}) {
  return (
    <div
      className="mt-gutter-md rounded-md border border-outline-variant bg-surface-container-low p-gutter-md"
      role="status"
    >
      <div className="flex flex-wrap items-start justify-between gap-gutter-sm">
        <div>
          <p className="font-label text-label-lg text-on-surface">
            New password-setting link
          </p>
          <p className="mt-0.5 font-body text-body-sm text-on-surface-variant">
            {result.message}
          </p>
        </div>
        <CopyButton
          text={result.password_reset_url}
          label="Copy password link"
          copyKey={`reset-link:${result.email}`}
          copied={copied}
          onCopy={onCopy}
        />
      </div>
      <a
        href={result.password_reset_url}
        target="_blank"
        rel="noreferrer"
        className="mt-gutter-sm block break-all font-body text-body-sm text-primary hover:underline"
      >
        {result.password_reset_url}
      </a>
      <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
        {result.email_sent
          ? `The link was emailed to ${result.email}. It expires after 24 hours.`
          : `Email was not sent. Share the link with ${result.email} securely. It expires after 24 hours.`}
      </p>
    </div>
  );
}

export function AccessRequestsScreen() {
  const { can } = useAuth();
  const canRead = can("access_requests:read");
  const [items, setItems] = useState<AccessRequestRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [acting, setActing] = useState<string | null>(null);
  const [copied, setCopied] = useState("");
  const [approveResults, setApproveResults] = useState<
    Record<string, AccessRequestApproveResult>
  >({});
  const [resetResults, setResetResults] = useState<
    Record<string, PasswordResetLinkResult>
  >({});

  const loadRequests = useCallback(async () => {
    try {
      const data = await api.accessRequests.list();
      setItems(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not load access requests.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!canRead) {
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    api.accessRequests
      .list()
      .then((data) => {
        if (active) setItems(data);
      })
      .catch((err: unknown) => {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Could not load access requests.",
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [canRead]);

  const pendingItems = useMemo(
    () =>
      items.filter(
        (item) =>
          !item.is_provisioned &&
          item.status !== "rejected" &&
          item.status !== "approved",
      ),
    [items],
  );
  const approvedItems = useMemo(
    () => items.filter((item) => item.is_provisioned || item.status === "approved"),
    [items],
  );
  const rejectedItems = useMemo(
    () =>
      items.filter(
        (item) => !item.is_provisioned && item.status === "rejected",
      ),
    [items],
  );
  const filtered = useMemo(
    () =>
      items.filter((item) => {
        if (filter === "pending") {
          return pendingItems.includes(item) || Boolean(approveResults[item.id]);
        }
        if (filter === "approved") return approvedItems.includes(item);
        if (filter === "rejected") return rejectedItems.includes(item);
        return true;
      }),
    [items, filter, pendingItems, approvedItems, rejectedItems, approveResults],
  );
  const counts: Record<Filter, number> = {
    all: items.length,
    pending: pendingItems.length,
    approved: approvedItems.length,
    rejected: rejectedItems.length,
  };

  async function onCopy(text: string, key: string) {
    try {
      await copyToClipboard(text);
      setCopied(key);
      window.setTimeout(
        () => setCopied((current) => (current === key ? "" : current)),
        2000,
      );
    } catch {
      setError("Could not copy to clipboard. Select the text and copy it manually.");
    }
  }

  async function approve(item: AccessRequestRecord) {
    setActing(item.id);
    setError(null);
    setNotice(null);
    try {
      const note = (notes[item.id] ?? "").trim();
      const result = await api.accessRequests.approve(
        item.id,
        note ? { admin_notes: note } : {},
      );
      setApproveResults((previous) => ({ ...previous, [item.id]: result }));
      setResetResults((previous) => {
        const next = { ...previous };
        delete next[item.id];
        return next;
      });
      setNotes((previous) => ({ ...previous, [item.id]: "" }));
      setItems((previous) =>
        previous.map((row) =>
          row.id === item.id ? result.request : row,
        ),
      );
      await loadRequests();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not approve this request.",
      );
    } finally {
      setActing(null);
    }
  }

  async function reject(item: AccessRequestRecord) {
    setActing(item.id);
    setError(null);
    setNotice(null);
    try {
      const note = (notes[item.id] ?? "").trim();
      const updated = await api.accessRequests.update(item.id, {
        status: "rejected",
        admin_notes: note || "Request rejected.",
      });
      setItems((previous) =>
        previous.map((row) => (row.id === item.id ? updated : row)),
      );
      setNotes((previous) => ({ ...previous, [item.id]: "" }));
      setNotice(`Request from ${item.name} was rejected.`);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not reject this request.",
      );
    } finally {
      setActing(null);
    }
  }

  async function createResetLink(item: AccessRequestRecord) {
    setActing(item.id);
    setError(null);
    setNotice(null);
    try {
      const result = await api.accessRequests.createPasswordResetLink(item.id);
      setResetResults((previous) => ({ ...previous, [item.id]: result }));
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not create a password-setting link.",
      );
    } finally {
      setActing(null);
    }
  }

  if (!canRead) {
    return (
      <div className="flex flex-col gap-gutter-xl">
        <PageHeader
          title="Access Requests"
          description="Review account requests, approve workspace accounts, and share one-time password-setting links securely."
        />
        <EmptyState
          icon="shield"
          title="Access denied"
          description="Your role does not include access-request review access. Sign in with an admin account to approve requests."
        />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-gutter-xl">
      <PageHeader
        title="Access Requests"
        description="Review account requests, approve workspace accounts, and share one-time password-setting links securely."
      />

      {error ? (
        <p
          role="alert"
          className="rounded border border-error/30 bg-error-container px-gutter-md py-gutter-sm font-body text-body-sm text-on-error-container"
        >
          {error}
        </p>
      ) : null}
      {notice ? (
        <p
          role="status"
          className="rounded border border-success/30 bg-success-container px-gutter-md py-gutter-sm font-body text-body-sm text-on-success-container"
        >
          {notice}
        </p>
      ) : null}

      <div className="grid grid-cols-1 gap-gutter-md sm:grid-cols-3">
        <Card padding="md">
          <p className="font-label text-label-md text-on-surface-variant">
            Needs review
          </p>
          <p className="mt-1 font-headline text-headline-lg tabular-nums text-on-surface">
            {pendingItems.length}
          </p>
          <p className="mt-1 font-body text-body-sm text-on-surface-variant">
            Awaiting a decision
          </p>
        </Card>
        <Card padding="md">
          <p className="font-label text-label-md text-on-surface-variant">
            Approved
          </p>
          <p className="mt-1 font-headline text-headline-lg tabular-nums text-on-surface">
            {approvedItems.length}
          </p>
          <p className="mt-1 font-body text-body-sm text-on-surface-variant">
            Accounts provisioned
          </p>
        </Card>
        <Card padding="md">
          <p className="font-label text-label-md text-on-surface-variant">
            Rejected
          </p>
          <p className="mt-1 font-headline text-headline-lg tabular-nums text-on-surface">
            {rejectedItems.length}
          </p>
          <p className="mt-1 font-body text-body-sm text-on-surface-variant">
            Not provisioned
          </p>
        </Card>
      </div>

      <div
        className="flex flex-wrap items-center gap-gutter-sm"
        role="group"
        aria-label="Filter access requests"
      >
        {FILTERS.map((option) => {
          const active = filter === option.key;
          return (
            <Button
              key={option.key}
              type="button"
              size="sm"
              variant={active ? "primary" : "secondary"}
              onClick={() => setFilter(option.key)}
              aria-pressed={active}
            >
              {option.label}
              <span
                className={
                  active
                    ? "rounded-full bg-on-primary/20 px-1.5 py-0.5 text-[11px] tabular-nums"
                    : "rounded-full bg-surface-container-low px-1.5 py-0.5 text-[11px] tabular-nums"
                }
              >
                {counts[option.key]}
              </span>
            </Button>
          );
        })}
      </div>

      <Card padding="none" className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm border-b border-outline-variant px-gutter-lg py-gutter-md">
          <h2 className="font-headline text-headline-sm text-on-surface">
            {FILTERS.find((option) => option.key === filter)?.label}
          </h2>
          <span className="font-body text-body-sm text-on-surface-variant">
            {loading
              ? "Loading…"
              : `${filtered.length} ${filtered.length === 1 ? "request" : "requests"}`}
          </span>
        </div>

        {loading ? (
          <p className="p-gutter-lg font-body text-body-md text-on-surface-variant">
            Loading access requests…
          </p>
        ) : null}

        {!loading && filtered.length === 0 ? (
          <div className="p-gutter-lg">
            <EmptyState
              compact
              icon="inbox"
              title="No access requests here"
              description="New requests submitted from the sign-in page appear here and are posted to Slack when a webhook is configured."
            />
          </div>
        ) : null}

        {!loading ? (
          <div className="divide-y divide-outline-variant">
            {filtered.map((item) => {
              const canDecide =
                !item.is_provisioned &&
                item.status !== "rejected" &&
                item.status !== "approved";
              const busy = acting === item.id;
              const approveResult = approveResults[item.id];
              const resetResult = resetResults[item.id];
              return (
                <article key={item.id} className="p-gutter-lg">
                  <div className="flex flex-wrap items-start justify-between gap-gutter-md">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-gutter-sm">
                        <h3 className="break-words font-label text-label-lg text-on-surface">
                          {item.name}
                        </h3>
                        <Badge variant={statusVariant(item.status)} dot>
                          {statusLabel(item.status)}
                        </Badge>
                      </div>
                      <p className="mt-1 break-words font-body text-body-sm text-on-surface-variant">
                        {item.company ? `${item.company} · ` : ""}Requested role:{" "}
                        <span className="text-on-surface">
                          {roleLabel(item.role_requested)}
                        </span>
                      </p>
                    </div>
                    <span className="font-body text-body-sm text-on-surface-variant">
                      Received {formatDate(item.created_at)}
                    </span>
                  </div>

                  <dl className="mt-gutter-md grid gap-x-gutter-xl gap-y-gutter-sm sm:grid-cols-2">
                    <div className="min-w-0">
                      <dt className="font-label text-label-sm text-on-surface-variant">
                        Email
                      </dt>
                      <dd className="mt-0.5 break-all font-body text-body-sm text-on-surface">
                        <a
                          href={`mailto:${item.email}`}
                          className="text-primary hover:underline"
                        >
                          {item.email}
                        </a>
                      </dd>
                    </div>
                    <div className="min-w-0">
                      <dt className="font-label text-label-sm text-on-surface-variant">
                        Phone
                      </dt>
                      <dd className="mt-0.5 break-words font-body text-body-sm text-on-surface">
                        {item.phone ? (
                          <a
                            href={`tel:${item.phone}`}
                            className="text-primary hover:underline"
                          >
                            {item.phone}
                          </a>
                        ) : (
                          <span className="text-on-surface-variant">
                            Not provided
                          </span>
                        )}
                      </dd>
                    </div>
                    <div className="min-w-0 sm:col-span-2">
                      <dt className="font-label text-label-sm text-on-surface-variant">
                        What they need access for
                      </dt>
                      <dd className="mt-0.5 whitespace-pre-wrap break-words font-body text-body-sm text-on-surface">
                        {item.message || (
                          <span className="text-on-surface-variant">
                            Not provided
                          </span>
                        )}
                      </dd>
                    </div>
                  </dl>

                  {(item.is_provisioned ||
                    item.reviewed_by_name ||
                    item.admin_notes) && (
                    <div className="mt-gutter-md rounded border border-outline-variant bg-surface-container-low px-gutter-md py-gutter-sm font-body text-body-sm text-on-surface-variant">
                      {item.is_provisioned ? (
                        <p className="text-on-surface">
                          <span className="font-label">Account:</span>{" "}
                          {item.provisioned_user_email ?? item.email}
                        </p>
                      ) : null}
                      {item.reviewed_by_name ? (
                        <p className="mt-0.5">
                          Reviewed by {item.reviewed_by_name} ·{" "}
                          {formatDate(item.reviewed_at)}
                        </p>
                      ) : null}
                      {item.admin_notes ? (
                        <p className="mt-0.5 break-words">
                          Note: {item.admin_notes}
                        </p>
                      ) : null}
                    </div>
                  )}

                  {canDecide ? (
                    <div className="mt-gutter-lg flex flex-col gap-gutter-sm">
                      <FormField
                        id={`request-note-${item.id}`}
                        label="Admin note (optional)"
                      >
                        <Input
                          id={`request-note-${item.id}`}
                          value={notes[item.id] ?? ""}
                          onChange={(event) =>
                            setNotes((previous) => ({
                              ...previous,
                              [item.id]: event.target.value,
                            }))
                          }
                          placeholder="Internal review note, or reason for rejection"
                          disabled={busy}
                        />
                      </FormField>
                      <div className="flex flex-wrap items-center gap-gutter-sm">
                        <Button
                          type="button"
                          onClick={() => approve(item)}
                          disabled={busy}
                        >
                          <Icon name="check-circle" className="h-4 w-4" />
                          {busy ? "Working…" : "Approve & create account"}
                        </Button>
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() => reject(item)}
                          disabled={busy}
                        >
                          <Icon name="close" className="h-4 w-4" />
                          Reject
                        </Button>
                      </div>
                      <p className="font-body text-body-sm text-on-surface-variant">
                        Approving creates a local account for {item.email} with
                        the requested role and prepares a one-time
                        password-setting link.
                      </p>
                    </div>
                  ) : null}

                  {item.is_provisioned && !approveResult ? (
                    <div className="mt-gutter-lg flex flex-wrap items-center gap-gutter-sm">
                      <Button
                        type="button"
                        variant="secondary"
                        onClick={() => createResetLink(item)}
                        disabled={busy}
                      >
                        <Icon name="key" className="h-4 w-4" />
                        {busy
                          ? "Sending…"
                          : "Resend password-setting email"}
                      </Button>
                      <span className="font-body text-body-sm text-on-surface-variant">
                        Sends a fresh link to {item.email} and shows a copyable
                        link for manual sharing.
                      </span>
                    </div>
                  ) : null}

                  {approveResult ? (
                    <ApproveResultPanel
                      result={approveResult}
                      copied={copied}
                      onCopy={onCopy}
                      onResend={() => createResetLink(item)}
                      resending={busy}
                    />
                  ) : null}
                  {resetResult ? (
                    <ResetLinkPanel
                      result={resetResult}
                      copied={copied}
                      onCopy={onCopy}
                    />
                  ) : null}
                </article>
              );
            })}
          </div>
        ) : null}
      </Card>
    </div>
  );
}
