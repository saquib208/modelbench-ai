"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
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
import { useAuth } from "@/features/auth/auth-provider";
import { RequestAccessPanel } from "@/features/auth/request-access-panel";
import { ApiError } from "@/lib/api";

function normalizeNext(value: string | null): string {
  if (!value) return "/overview";
  if (!value.startsWith("/") || value.startsWith("//")) return "/overview";
  if (value.startsWith("/login") || value.startsWith("/forgot-password")) {
    return "/overview";
  }
  return value;
}

export function LoginScreen() {
  const router = useRouter();
  const { ready, authMode, setupRequired, principal, login, setup, refresh } =
    useAuth();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [nextPath, setNextPath] = useState("/overview");
  const [sessionExpired, setSessionExpired] = useState(false);
  const [showRequest, setShowRequest] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    setNextPath(normalizeNext(params.get("next")));
    setSessionExpired(params.get("expired") === "1");
    const requestParam = params.get("request");
    setShowRequest(requestParam !== null && requestParam !== "0");
  }, []);

  useEffect(() => {
    if (ready && principal) {
      router.replace(nextPath);
    }
  }, [ready, principal, nextPath, router]);

  if (!ready) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-surface p-gutter-lg">
        <p className="font-body text-body-md text-on-surface-variant">
          Checking session…
        </p>
      </main>
    );
  }

  if (authMode === "off") {
    return (
      <main className="flex min-h-screen items-center justify-center bg-surface p-gutter-lg">
        <Card className="w-full max-w-md">
          <CardHeader>
            <BrandMark />
            <CardTitle>Development mode</CardTitle>
            <CardDescription>
              Authentication is disabled for local development. You are signed
              in as the synthetic local admin. Set{" "}
              <span className="font-mono text-mono-sm">
                MODELBENCH_AUTH_MODE=local
              </span>{" "}
              on the backend and restart to use local sign-in.
            </CardDescription>
          </CardHeader>
          <CardContent className="mt-gutter-md">
            <Link
              href="/overview"
              className="inline-flex items-center font-label text-label-md text-primary hover:underline"
            >
              Continue to overview
            </Link>
          </CardContent>
        </Card>
      </main>
    );
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (setupRequired) {
      if (password.length < 12) {
        setError("Password must be at least 12 characters.");
        return;
      }
      if (password !== confirmPassword) {
        setError("Password and confirmation do not match.");
        return;
      }
    }
    setSubmitting(true);
    try {
      if (setupRequired) {
        await setup(email.trim(), name.trim(), password);
      } else {
        await login(email.trim(), password);
      }
      setPassword("");
      setConfirmPassword("");
      router.replace(nextPath);
    } catch (err) {
      if (
        setupRequired &&
        err instanceof ApiError &&
        err.code === "setup_already_completed"
      ) {
        await refresh().catch(() => undefined);
        setError("Setup is already complete. Sign in with the admin account.");
      } else {
        setError(err instanceof Error ? err.message : "Authentication failed.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const signInCard = (
    <Card
      className={showRequest ? "w-full max-w-md lg:max-w-none" : "w-full max-w-md"}
      padding="lg"
    >
      <CardHeader>
        <BrandMark />
        <CardTitle>
          {setupRequired ? "Create admin account" : "Sign in to ModelBench AI"}
        </CardTitle>
        <CardDescription>
          {setupRequired
            ? "This is the first run for this workspace. Create the initial admin account to get started."
            : "Use your workspace email and password to continue."}
        </CardDescription>
      </CardHeader>
      <CardContent className="mt-gutter-lg">
        {sessionExpired && !setupRequired ? (
          <p
            role="status"
            className="mb-gutter-md rounded border border-warning/30 bg-warning-container px-gutter-sm py-gutter-xs font-body text-body-sm text-on-warning-container"
          >
            Your session expired. Sign in again to continue.
          </p>
        ) : null}
        <form onSubmit={handleSubmit} className="flex flex-col gap-gutter-md">
          {setupRequired ? (
            <FormField id="login-name" label="Name" required>
              <Input
                id="login-name"
                name="name"
                autoComplete="name"
                value={name}
                onChange={(event) => setName(event.target.value)}
                required
                disabled={submitting}
              />
            </FormField>
          ) : null}
          <FormField id="login-email" label="Email" required>
            <Input
              id="login-email"
              name="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
              disabled={submitting}
            />
          </FormField>
          <FormField
            id="login-password"
            label="Password"
            required
            hint={setupRequired ? "At least 12 characters." : undefined}
          >
            <Input
              id="login-password"
              name="password"
              type="password"
              autoComplete={setupRequired ? "new-password" : "current-password"}
              minLength={setupRequired ? 12 : undefined}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
              disabled={submitting}
            />
          </FormField>
          {setupRequired ? (
            <FormField id="login-confirm-password" label="Confirm password" required>
              <Input
                id="login-confirm-password"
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
          ) : null}
          {error ? (
            <p
              role="alert"
              className="rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-xs font-body text-body-sm text-on-error-container"
            >
              {error}
            </p>
          ) : null}
          <Button type="submit" size="lg" disabled={submitting}>
            {submitting
              ? setupRequired
                ? "Creating account…"
                : "Signing in…"
              : setupRequired
                ? "Create admin account"
                : "Sign in"}
          </Button>
        </form>
        {setupRequired ? (
          <p className="mt-gutter-md font-body text-body-sm text-on-surface-variant">
            Already have an account?{" "}
            <Link href="/login" className="text-primary hover:underline">
              Sign in
            </Link>
          </p>
        ) : (
          <div className="mt-gutter-md flex flex-col gap-gutter-xs">
            <Link
              href="/forgot-password"
              className="font-label text-label-md text-primary hover:underline"
            >
              Forgot password?
            </Link>
            <p className="font-body text-body-sm text-on-surface-variant">
              Need a workspace account?{" "}
              <Link
                href="/login?request=1"
                className="font-label text-label-md text-primary hover:underline"
              >
                Request access
              </Link>
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  );

  return (
    <main className="flex min-h-screen items-center justify-center bg-surface p-gutter-lg">
      {showRequest && !setupRequired ? (
        <div className="grid w-full max-w-5xl items-start gap-gutter-xl lg:grid-cols-2">
          {signInCard}
          <Card className="w-full" padding="lg">
            <CardContent>
              <RequestAccessPanel />
            </CardContent>
          </Card>
        </div>
      ) : (
        signInCard
      )}
    </main>
  );
}
