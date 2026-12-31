"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import {
  Button,
  FormField,
  Input,
  Select,
  Textarea,
} from "@/components/ui";
import { api } from "@/lib/api";

import { DemoAccessCard } from "./demo-access-card";

type RequestForm = {
  name: string;
  email: string;
  company: string;
  role_requested: string;
  phone: string;
  message: string;
  website: string;
};

const EMPTY_FORM: RequestForm = {
  name: "",
  email: "",
  company: "",
  role_requested: "qa_engineer",
  phone: "",
  message: "",
  website: "",
};

const REQUEST_FIELDS: (keyof RequestForm)[] = [
  "name",
  "email",
  "company",
  "role_requested",
  "phone",
  "message",
];

const ROLE_OPTIONS = [
  { value: "viewer", label: "Viewer (read-only)" },
  { value: "qa_engineer", label: "QA Engineer (create/edit)" },
  { value: "security_reviewer", label: "Security Reviewer" },
  { value: "admin", label: "Admin (approval required)" },
] as const;

export interface RequestAccessPanelProps {
  className?: string;
  showDemo?: boolean;
}

export function RequestAccessPanel({
  className,
  showDemo = true,
}: RequestAccessPanelProps) {
  const [form, setForm] = useState<RequestForm>({ ...EMPTY_FORM });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  function setField<K extends keyof RequestForm>(key: K, value: RequestForm[K]) {
    setForm((previous) => ({ ...previous, [key]: value }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setDone(null);
    const cleaned: RequestForm = {
      name: form.name.trim(),
      email: form.email.trim().toLowerCase(),
      company: form.company.trim(),
      role_requested: form.role_requested.trim().toLowerCase(),
      phone: form.phone.trim(),
      message: form.message.trim(),
      website: form.website,
    };
    if (REQUEST_FIELDS.some((field) => !cleaned[field])) {
      setError(
        "All fields are required. Please complete every field before submitting.",
      );
      return;
    }
    setSubmitting(true);
    try {
      const result = await api.accessRequests.submit(cleaned);
      setDone(
        result.message ||
          "Access request received. We'll review it and follow up by email.",
      );
      setForm({ ...EMPTY_FORM });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not submit access request.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className={className} aria-labelledby="request-access-heading">
      {showDemo ? <DemoAccessCard className="mb-gutter-lg" /> : null}
      <div>
        <h2
          id="request-access-heading"
          className="font-headline text-headline-lg text-on-surface"
        >
          Need create access?
        </h2>
        <p className="mt-gutter-xs font-body text-body-md text-on-surface-variant">
          Request a workspace account. We review requests and follow up by email.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="mt-gutter-lg flex flex-col gap-gutter-md"
        noValidate
      >
        <p className="font-body text-body-sm text-on-surface-variant">
          All fields are required.
        </p>
        <FormField id="request-name" label="Full name" required>
          <Input
            id="request-name"
            name="name"
            autoComplete="name"
            value={form.name}
            onChange={(event) => setField("name", event.target.value)}
            required
            disabled={submitting}
          />
        </FormField>
        <FormField id="request-email" label="Work/personal email" required>
          <Input
            id="request-email"
            name="email"
            type="email"
            autoComplete="email"
            value={form.email}
            onChange={(event) => setField("email", event.target.value)}
            required
            disabled={submitting}
          />
        </FormField>
        <FormField id="request-company" label="Company / team" required>
          <Input
            id="request-company"
            name="company"
            autoComplete="organization"
            placeholder="Company, team, or Individual"
            value={form.company}
            onChange={(event) => setField("company", event.target.value)}
            required
            disabled={submitting}
          />
        </FormField>
        <FormField id="request-role" label="Requested role" required>
          <Select
            id="request-role"
            name="role_requested"
            value={form.role_requested}
            onChange={(event) => setField("role_requested", event.target.value)}
            required
            disabled={submitting}
          >
            {ROLE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </FormField>
        <FormField id="request-phone" label="Phone" required>
          <Input
            id="request-phone"
            name="phone"
            type="tel"
            autoComplete="tel"
            value={form.phone}
            onChange={(event) => setField("phone", event.target.value)}
            required
            disabled={submitting}
          />
        </FormField>
        <FormField
          id="request-message"
          label="What do you need access for?"
          required
        >
          <Textarea
            id="request-message"
            name="message"
            rows={4}
            placeholder="Project, team, and what you want to create or evaluate."
            value={form.message}
            onChange={(event) => setField("message", event.target.value)}
            required
            disabled={submitting}
          />
        </FormField>
        <label className="hidden" aria-hidden="true">
          Website
          <input
            tabIndex={-1}
            autoComplete="off"
            name="website"
            value={form.website}
            onChange={(event) => setField("website", event.target.value)}
          />
        </label>
        {error ? (
          <p
            role="alert"
            className="rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-xs font-body text-body-sm text-on-error-container"
          >
            {error}
          </p>
        ) : null}
        {done ? (
          <p
            role="status"
            className="rounded border border-success/30 bg-success-container px-gutter-sm py-gutter-xs font-body text-body-sm text-on-success-container"
          >
            {done}
          </p>
        ) : null}
        <Button type="submit" size="lg" disabled={submitting}>
          {submitting ? "Submitting…" : "Submit access request"}
        </Button>
        <p className="font-body text-body-sm text-on-surface-variant">
          By submitting, you agree to be contacted about this request. Demo data
          is sample data only.
        </p>
        <p className="font-body text-body-sm text-on-surface-variant">
          Already approved?{" "}
          <Link href="/login" className="text-primary hover:underline">
            Sign in
          </Link>{" "}
          with the credentials from your approval email.
        </p>
      </form>
      <div className="mt-gutter-md border-t border-outline-variant pt-gutter-md">
        <Link
          href="/login"
          className="font-label text-label-md text-primary hover:underline"
        >
          Back to sign in
        </Link>
      </div>
    </section>
  );
}
