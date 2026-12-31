"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { BrandMark } from "@/components/layout/brand-mark";
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  FormField,
  Input,
} from "@/components/ui";
import { api } from "@/lib/api";

export function SetupPasswordScreen() {
  const [token, setToken] = useState("");
  const [ready, setReady] = useState(false);
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    setToken(params.get("token")?.trim() ?? "");
    setReady(true);
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (password.length < 12) {
      setError("Choose a password with at least 12 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setError("The passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await api.auth.passwordSetup({ token, new_password: password });
      setPassword("");
      setConfirmPassword("");
      setDone(true);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "This password-setting link is invalid or has expired. Ask a workspace admin for a new link.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  const validLink = Boolean(token);

  return (
    <main className="flex min-h-screen items-center justify-center bg-surface p-gutter-lg">
      <Card className="w-full max-w-md" padding="lg">
        <CardHeader>
          <BrandMark />
          <CardTitle>Set your ModelBench AI password</CardTitle>
          <CardDescription>
            Choose a password for your workspace account. After saving, sign in
            with your email and new password.
          </CardDescription>
        </CardHeader>
        <CardContent className="mt-gutter-lg">
          {!ready ? (
            <p className="font-body text-body-sm text-on-surface-variant">
              Checking your setup link…
            </p>
          ) : null}

          {ready && done ? (
            <div className="flex flex-col gap-gutter-md" role="status">
              <p className="rounded border border-success/30 bg-success-container px-gutter-sm py-gutter-xs font-body text-body-sm text-on-success-container">
                Password updated. You can now sign in with your new password.
              </p>
              <Link
                href="/login"
                className="inline-flex min-h-10 items-center justify-center rounded border border-primary bg-primary px-gutter-lg py-gutter-sm font-label text-label-lg text-on-primary transition-colors hover:border-primary-container hover:bg-primary-container"
              >
                Go to sign in
              </Link>
            </div>
          ) : null}

          {ready && !done && !validLink ? (
            <div className="flex flex-col gap-gutter-md">
              <p
                role="alert"
                className="rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-xs font-body text-body-sm text-on-error-container"
              >
                This password-setting link is incomplete or invalid. Ask a
                workspace admin for a new link.
              </p>
              <Link
                href="/login"
                className="font-label text-label-md text-primary hover:underline"
              >
                Back to sign in
              </Link>
            </div>
          ) : null}

          {ready && !done && validLink ? (
            <form
              onSubmit={handleSubmit}
              className="flex flex-col gap-gutter-md"
              noValidate
            >
              <FormField
                id="setup-password"
                label="New password"
                required
                hint="At least 12 characters."
              >
                <Input
                  id="setup-password"
                  name="new_password"
                  type="password"
                  autoComplete="new-password"
                  minLength={12}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                  disabled={submitting}
                />
              </FormField>
              <FormField
                id="setup-confirm-password"
                label="Confirm new password"
                required
              >
                <Input
                  id="setup-confirm-password"
                  name="confirm_password"
                  type="password"
                  autoComplete="new-password"
                  minLength={12}
                  value={confirmPassword}
                  onChange={(event) => setConfirmPassword(event.target.value)}
                  required
                  disabled={submitting}
                />
              </FormField>
              {error ? (
                <p
                  role="alert"
                  className="rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-xs font-body text-body-sm text-on-error-container"
                >
                  {error}
                </p>
              ) : null}
              <Button type="submit" size="lg" disabled={submitting}>
                {submitting ? "Saving password…" : "Update password"}
              </Button>
              <p className="font-body text-body-sm text-on-surface-variant">
                Links expire after 24 hours and can be used once. If yours
                expired, ask a workspace admin for a new link.
              </p>
              <Link
                href="/login"
                className="font-label text-label-md text-primary hover:underline"
              >
                Back to sign in
              </Link>
            </form>
          ) : null}
        </CardContent>
      </Card>
    </main>
  );
}
