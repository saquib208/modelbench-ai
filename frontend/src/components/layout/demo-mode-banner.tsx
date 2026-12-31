"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button, Icon } from "@/components/ui";
import { useAuth } from "@/features/auth/auth-provider";

export function DemoModeBanner() {
  const router = useRouter();
  const { isDemo, authMode, logout } = useAuth();
  const [exiting, setExiting] = useState(false);

  if (!isDemo || authMode !== "local") {
    return null;
  }

  async function exitDemo() {
    setExiting(true);
    await logout();
    router.push("/login");
  }

  return (
    <div
      role="status"
      aria-label="Demo view mode"
      className="sticky top-14 z-10 border-b border-primary/25 bg-primary-tint px-gutter-lg py-gutter-sm lg:px-gutter-xl"
    >
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-gutter-sm">
        <div className="flex min-w-0 items-start gap-gutter-sm">
          <Icon
            name="play-circle"
            className="mt-0.5 h-4 w-4 shrink-0 text-primary"
          />
          <p className="font-body text-body-sm text-on-primary-tint">
            <span className="font-label text-label-md">
              Demo view · Read-only.
            </span>{" "}
            You&apos;re exploring ModelBench AI in view mode. Create, edit, and
            delete actions are disabled.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-gutter-xs">
          <Link
            href="/request-access"
            className="inline-flex min-h-8 items-center justify-center rounded border border-primary/30 bg-surface-container-lowest px-gutter-md py-gutter-xs font-label text-label-md text-primary transition-colors duration-state-change ease-state-change hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            Request full access
          </Link>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={exitDemo}
            disabled={exiting}
          >
            {exiting ? "Exiting…" : "Exit demo"}
          </Button>
        </div>
      </div>
    </div>
  );
}
