"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { Icon, StatusIndicator } from "@/components/ui";
import { useAuth } from "@/features/auth/auth-provider";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { APP_VERSION, isRouteActive, navGroups } from "@/lib/navigation";
import { useApi } from "@/lib/use-api";

import { BrandMark } from "./brand-mark";

export interface SidebarPanelProps {
  onNavigate?: () => void;
  onClose?: () => void;
}

export function SidebarPanel({ onNavigate, onClose }: SidebarPanelProps) {
  const pathname = usePathname();
  const { can } = useAuth();
  const { data: ready, error: readyError } = useApi(() => api.ready(), []);
  const visibleGroups = navGroups
    .map((group) => ({
      ...group,
      routes: group.routes.filter(
        (route) => !route.requiredPermission || can(route.requiredPermission),
      ),
    }))
    .filter((group) => group.routes.length > 0);

  const version = ready?.version ? String(ready.version) : APP_VERSION;
  const backendTone =
    readyError || ready?.status === "not_ready"
      ? "error"
      : ready?.status === "ready"
        ? "success"
        : "neutral";
  const backendLabel =
    readyError || ready?.status === "not_ready"
      ? "Backend offline"
      : ready?.status === "ready"
        ? "Backend ready"
        : "Checking backend";
  const backendTitle = readyError
    ? readyError
    : ready?.status === "ready"
      ? `Application and database checks: ${
          ready.checks
            ? Object.entries(ready.checks)
                .map(([key, value]) => `${key}=${value}`)
                .join(", ")
            : "ok"
        }`
      : "Backend readiness has not been confirmed.";

  return (
    <div className="flex h-full min-h-0 flex-col justify-between">
      <div className="flex min-h-0 flex-1 flex-col">
        <div className="flex h-14 shrink-0 items-center gap-gutter-sm border-b border-outline-variant px-gutter-lg">
          <BrandMark />
          <span className="font-headline text-headline-sm text-on-surface">
            ModelBench AI
          </span>
          {onClose ? (
            <button
              type="button"
              data-mobile-nav-close
              aria-label="Close navigation"
              onClick={onClose}
              className="ml-auto inline-flex h-8 w-8 shrink-0 items-center justify-center rounded text-on-surface-variant transition-colors duration-state-change ease-state-change hover:bg-surface-container-low hover:text-on-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              <Icon name="close" />
            </button>
          ) : null}
        </div>

        <nav
          aria-label="Primary navigation"
          className="flex flex-1 flex-col gap-gutter-lg overflow-y-auto p-gutter-md"
        >
          {visibleGroups.map((group) => (
            <div key={group.label} className="flex flex-col gap-gutter-xs">
              <span className="px-gutter-sm font-label text-label-sm uppercase text-on-surface-variant">
                {group.label}
              </span>
              {group.routes.map((route) => {
                const active = isRouteActive(pathname, route.href);

                return (
                  <Link
                    key={route.href}
                    href={route.href}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "flex items-center gap-gutter-sm rounded px-gutter-sm py-gutter-xs transition-colors duration-state-change ease-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
                      active
                        ? "bg-primary-tint font-label text-label-md text-primary"
                        : "font-body text-body-md text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface",
                    )}
                  >
                    <Icon name={route.icon} className="h-[18px] w-[18px]" />
                    <span>{route.navLabel}</span>
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>
      </div>

      <div className="shrink-0 border-t border-outline-variant p-gutter-md">
        <div className="flex items-center justify-between gap-gutter-xs rounded bg-surface px-gutter-sm py-gutter-xs">
          <span className="font-mono text-mono-sm text-on-surface-variant">
            v{version}
          </span>
          <StatusIndicator
            tone={backendTone}
            label={backendLabel}
            title={backendTitle}
          />
        </div>
      </div>
    </div>
  );
}

export function Sidebar() {
  return (
    <aside className="sticky top-0 hidden h-screen w-64 shrink-0 border-r border-outline-variant bg-surface-container-lowest lg:block">
      <SidebarPanel />
    </aside>
  );
}
