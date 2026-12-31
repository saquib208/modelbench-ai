"use client";

import { useRouter } from "next/navigation";
import { useId, useState } from "react";

import { Badge, Button, Icon } from "@/components/ui";
import { useAuth } from "@/features/auth/auth-provider";
import { cn } from "@/lib/cn";

const PREVIEW_ITEMS = [
  "Read-only view of the workspace",
  "Overview, models, datasets, and test suites",
  "Benchmark runs, reports, and release gates",
  "No account or password required",
];

export interface DemoAccessCardProps {
  className?: string;
  variant?: "compact" | "preview";
}

export function DemoAccessCard({
  className,
  variant = "compact",
}: DemoAccessCardProps) {
  const router = useRouter();
  const headingId = useId();
  const { ready, demoAvailable, enterDemo } = useAuth();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const unavailable = ready && !demoAvailable;
  const expanded = variant === "preview";

  async function handleViewDemo() {
    setError(null);
    setLoading(true);
    try {
      await enterDemo();
      router.push("/overview");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not open the demo view.",
      );
      setLoading(false);
    }
  }

  return (
    <section
      aria-labelledby={headingId}
      className={cn(
        "rounded-lg border border-outline-variant bg-surface-container-low",
        expanded ? "p-gutter-lg" : "p-gutter-md",
        className,
      )}
    >
      <div className="flex items-start gap-gutter-sm">
        <span
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-tint text-primary"
          aria-hidden="true"
        >
          <Icon name="play-circle" className="h-5 w-5" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-gutter-xs">
            <h2
              id={headingId}
              className="font-label text-label-lg text-on-surface"
            >
              View demo
            </h2>
            <Badge variant="primary">Read-only</Badge>
          </div>
          <p className="mt-1 font-body text-body-sm text-on-surface-variant">
            Explore ModelBench AI in view mode with sample data. Create, edit,
            and delete actions are disabled.
          </p>
        </div>
      </div>

      {expanded ? (
        <div className="mt-gutter-md rounded-md border border-outline-variant bg-surface-container-lowest p-gutter-md">
          <p className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
            View mode includes
          </p>
          <ul className="mt-gutter-sm flex flex-col gap-gutter-xs">
            {PREVIEW_ITEMS.map((item) => (
              <li
                key={item}
                className="flex items-start gap-gutter-xs font-body text-body-sm text-on-surface"
              >
                <Icon
                  name="check-circle"
                  className="mt-0.5 h-4 w-4 shrink-0 text-primary"
                />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {unavailable ? (
        <p className="mt-gutter-sm rounded border border-outline-variant bg-surface-container-lowest px-gutter-sm py-gutter-xs font-body text-body-sm text-on-surface-variant">
          Demo view is not enabled for this workspace yet. Submit an access
          request to get started.
        </p>
      ) : null}
      {error ? (
        <p
          role="alert"
          className="mt-gutter-sm rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-xs font-body text-body-sm text-on-error-container"
        >
          {error}
        </p>
      ) : null}

      <div className="mt-gutter-md">
        <Button
          type="button"
          variant="secondary"
          size={expanded ? "lg" : "md"}
          onClick={handleViewDemo}
          disabled={loading || !ready || unavailable}
          className="w-full"
        >
          <Icon name="play-circle" className="h-4 w-4" />
          {loading ? "Opening demo…" : "View demo"}
        </Button>
        <p className="mt-gutter-xs text-center font-body text-body-sm text-on-surface-variant">
          {unavailable
            ? "Demo view unavailable"
            : "Opens the readable workspace view — no sign-in needed."}
        </p>
      </div>
    </section>
  );
}
