"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type RefObject } from "react";

import { Badge, Icon } from "@/components/ui";
import { useAuth } from "@/features/auth/auth-provider";
import { ChangePasswordDialog } from "@/features/auth/change-password-dialog";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { formatNumber, titleCase } from "@/lib/format";
import { findRouteForPath, WORKSPACE_NAME } from "@/lib/navigation";
import { useApi } from "@/lib/use-api";

type OpenMenu = "workspace" | "notifications" | "account" | null;

const ROLE_LABELS: Record<string, string> = {
  admin: "Admin",
  qa_engineer: "QA Engineer",
  security_reviewer: "Security Reviewer",
  viewer: "Viewer",
};

type SearchResult = {
  id: string;
  group: string;
  title: string;
  subtitle: string;
  href: string;
};

export interface TopbarProps {
  onOpenNavigation: () => void;
  navigationOpen: boolean;
  menuButtonRef: RefObject<HTMLButtonElement | null>;
}

const iconButtonClassName =
  "inline-flex h-8 w-8 shrink-0 items-center justify-center rounded border border-outline-variant bg-surface-container-lowest text-on-surface-variant transition-colors duration-state-change ease-state-change hover:bg-surface-container-low hover:text-on-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary";

const popoverClassName =
  "absolute top-full z-30 mt-gutter-sm rounded-lg border border-outline-variant bg-surface-container-lowest p-gutter-md shadow-lg";

function workspaceInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "MB";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
}

async function runGlobalSearch(query: string): Promise<SearchResult[]> {
  const settled = await Promise.allSettled([
    api.models.list({ search: query }),
    api.applications.list({ search: query }),
    api.datasets.list({ search: query }),
    api.testSuites.list({ search: query }),
    api.experiments.list({ search: query, limit: 5 }),
    api.reports.list({ search: query }),
  ]);
  const results: SearchResult[] = [];

  const [models, applications, datasets, suites, experiments, reports] = settled;

  if (models.status === "fulfilled") {
    for (const model of models.value.slice(0, 4)) {
      results.push({
        id: `model-${model.id}`,
        group: "Models",
        title: model.name,
        subtitle: `${model.provider_label} · ${model.model_name}`,
        href: "/models",
      });
    }
  }
  if (applications.status === "fulfilled") {
    for (const application of applications.value.slice(0, 4)) {
      results.push({
        id: `application-${application.id}`,
        group: "Applications",
        title: String(application.name ?? "Application"),
        subtitle: String(application.base_url ?? application.type_label ?? ""),
        href: "/applications",
      });
    }
  }
  if (datasets.status === "fulfilled") {
    for (const dataset of datasets.value.slice(0, 4)) {
      results.push({
        id: `dataset-${dataset.id}`,
        group: "Datasets",
        title: dataset.name,
        subtitle: `${dataset.category} · ${dataset.latest_version?.version_label ?? "no version"}`,
        href: "/datasets",
      });
    }
  }
  if (suites.status === "fulfilled") {
    for (const suite of suites.value.slice(0, 4)) {
      results.push({
        id: `suite-${String(suite.id)}`,
        group: "Test suites",
        title: String(suite.name ?? "Test suite"),
        subtitle: `${titleCase(String(suite.category ?? "general"))} · ${String(
          suite.version_label ?? "v1.0",
        )}`,
        href: "/test-suites",
      });
    }
  }
  if (experiments.status === "fulfilled") {
    for (const experiment of experiments.value.slice(0, 4)) {
      results.push({
        id: `experiment-${experiment.id}`,
        group: "Experiments",
        title: experiment.name,
        subtitle: `${experiment.code} · ${titleCase(experiment.status)}`,
        href: "/comparisons",
      });
    }
  }
  if (reports.status === "fulfilled") {
    for (const report of reports.value.slice(0, 4)) {
      results.push({
        id: `report-${report.id}`,
        group: "Reports",
        title: report.title,
        subtitle: titleCase(report.report_type),
        href: "/reports",
      });
    }
  }
  return results;
}

export function Topbar({
  onOpenNavigation,
  navigationOpen,
  menuButtonRef,
}: TopbarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { principal, authMode, can, logout, isDemo } = useAuth();
  const headerRef = useRef<HTMLElement>(null);
  const searchRef = useRef<HTMLDivElement>(null);
  const [openMenu, setOpenMenu] = useState<OpenMenu>(null);
  const [changePasswordOpen, setChangePasswordOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  const { data: summary } = useApi(() => api.workspaceSummary(), []);
  const {
    data: overview,
    error: overviewError,
    loading: overviewLoading,
  } = useApi(() => api.overview(), []);

  const workspaceName =
    String(summary?.workspace_name ?? "").trim() || WORKSPACE_NAME;
  const isOffMode = authMode === "off";
  const displayName = principal?.user.name ?? "Workspace operator";
  const roleLabel = principal
    ? ROLE_LABELS[principal.role] ?? titleCase(principal.role.replace(/_/g, " "))
    : "";
  const accountPrimary = isOffMode ? "Local Developer" : displayName;
  const accountSecondary = isOffMode
    ? "admin"
    : isDemo
      ? "Demo view · Read-only"
      : roleLabel || "Signed in";
  const accountInitials = workspaceInitials(accountPrimary);

  const notifications = useMemo(() => {
    const pendingReviews = Array.isArray(overview?.pending_reviews)
      ? (overview!.pending_reviews as Array<Record<string, any>>)
      : [];
    const totals = (overview?.totals ?? {}) as Record<string, any>;
    const gates = (overview?.release_gate_summary ?? {}) as Record<string, any>;
    return {
      pendingReviews,
      openSecurity: Number(totals.open_security_findings ?? 0),
      failedGates: Number(gates.failed ?? 0),
    };
  }, [overview]);

  useEffect(() => {
    setOpenMenu(null);
    setSearchOpen(false);
  }, [pathname]);

  useEffect(() => {
    const trimmed = searchQuery.trim();
    if (trimmed.length < 2) {
      setSearchResults([]);
      setSearchError(null);
      setSearching(false);
      return;
    }
    let cancelled = false;
    setSearching(true);
    setSearchError(null);
    const timer = window.setTimeout(() => {
      runGlobalSearch(trimmed)
        .then((results) => {
          if (!cancelled) setSearchResults(results);
        })
        .catch((err) => {
          if (!cancelled) {
            setSearchResults([]);
            setSearchError(
              err instanceof Error ? err.message : "Search failed. Try again.",
            );
          }
        })
        .finally(() => {
          if (!cancelled) setSearching(false);
        });
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [searchQuery]);

  useEffect(() => {
    if (!openMenu && !searchOpen) {
      return;
    }

    const handlePointerDown = (event: PointerEvent) => {
      const target = event.target;
      if (target instanceof Node && !headerRef.current?.contains(target)) {
        setOpenMenu(null);
        setSearchOpen(false);
      }
      if (
        searchOpen &&
        target instanceof Node &&
        !searchRef.current?.contains(target)
      ) {
        setSearchOpen(false);
      }
    };

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpenMenu(null);
        setSearchOpen(false);
      }
    };

    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [openMenu, searchOpen]);

  const toggleMenu = (menu: Exclude<OpenMenu, null>) => {
    setOpenMenu((current) => (current === menu ? null : menu));
  };

  const matchedRoute = findRouteForPath(pathname);
  const groupLabel = matchedRoute?.group.label ?? "Workspace";
  const currentLabel = matchedRoute?.route.navLabel ?? "Page not found";
  const initials = workspaceInitials(workspaceName);
  const trimmedQuery = searchQuery.trim();
  const showSearchPanel = searchOpen && trimmedQuery.length >= 2;
  const hasNotifications =
    notifications.pendingReviews.length > 0 ||
    notifications.openSecurity > 0 ||
    notifications.failedGates > 0;
  const notificationCount =
    notifications.pendingReviews.length +
    notifications.openSecurity +
    notifications.failedGates;

  return (
    <>
    <header
      ref={headerRef}
      className="sticky top-0 z-20 flex h-14 items-center justify-between gap-gutter-md border-b border-outline-variant bg-surface-container-lowest px-gutter-lg lg:px-gutter-xl"
    >
      <div className="flex min-w-0 items-center gap-gutter-md">
        <button
          ref={menuButtonRef}
          type="button"
          onClick={onOpenNavigation}
          aria-label="Open navigation"
          aria-controls={navigationOpen ? "mobile-navigation" : undefined}
          aria-expanded={navigationOpen}
          className={cn(iconButtonClassName, "lg:hidden")}
        >
          <Icon name="menu" />
        </button>

        <nav aria-label="Breadcrumb" className="min-w-0">
          <ol className="flex min-w-0 items-center gap-gutter-xs font-body text-body-md">
            <li className="hidden text-on-surface-variant sm:block">
              {groupLabel}
            </li>
            <li
              className="hidden text-on-surface-variant sm:block"
              aria-hidden="true"
            >
              /
            </li>
            <li
              aria-current="page"
              className="truncate font-label text-label-md text-on-surface"
            >
              {currentLabel}
            </li>
          </ol>
        </nav>

        <span
          className="hidden h-4 w-px bg-outline-variant md:block"
          aria-hidden="true"
        />

        <div className="relative hidden md:block">
          <button
            type="button"
            aria-haspopup="dialog"
            aria-expanded={openMenu === "workspace"}
            aria-controls={
              openMenu === "workspace" ? "workspace-panel" : undefined
            }
            onClick={() => toggleMenu("workspace")}
            className="inline-flex items-center gap-gutter-xs rounded border border-outline-variant bg-surface px-gutter-sm py-gutter-xs text-on-surface transition-colors duration-state-change ease-state-change hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <span
              className="h-2 w-2 rounded-full bg-primary"
              aria-hidden="true"
            />
            <span className="max-w-40 truncate font-label text-label-md">
              {workspaceName}
            </span>
            <Icon
              name="unfold-more"
              className="h-4 w-4 text-on-surface-variant"
            />
          </button>

          {openMenu === "workspace" ? (
            <div
              id="workspace-panel"
              role="dialog"
              aria-label="Workspace selector"
              className={cn(popoverClassName, "left-0 w-64")}
            >
              <p className="font-label text-label-sm uppercase text-on-surface-variant">
                Current workspace
              </p>
              <div className="mt-gutter-sm flex items-center gap-gutter-sm rounded border border-primary-tint bg-primary-soft px-gutter-sm py-gutter-sm">
                <span
                  className="h-2 w-2 rounded-full bg-primary"
                  aria-hidden="true"
                />
                <span className="truncate font-label text-label-md text-on-surface">
                  {workspaceName}
                </span>
              </div>
              <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
                This deployment runs a single workspace. Rename it in workspace
                settings.
              </p>
              {can("settings:read") ? (
                <Link
                  href="/settings"
                  onClick={() => setOpenMenu(null)}
                  className="mt-gutter-sm inline-flex items-center gap-gutter-xs font-label text-label-md text-primary hover:underline"
                >
                  Open workspace settings
                  <Icon name="arrow-right" className="h-4 w-4" />
                </Link>
              ) : null}
            </div>
          ) : null}
        </div>
      </div>

      <div className="flex items-center gap-gutter-sm md:gap-gutter-md">
        <div ref={searchRef} role="search" className="relative hidden w-64 md:block">
          <label htmlFor="global-search" className="sr-only">
            Global search
          </label>
          <Icon
            name="search"
            className="pointer-events-none absolute left-3 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-on-surface-variant"
          />
          <input
            id="global-search"
            type="search"
            role="combobox"
            aria-expanded={showSearchPanel}
            aria-controls="global-search-results"
            aria-autocomplete="list"
            autoComplete="off"
            value={searchQuery}
            onChange={(event) => {
              setSearchQuery(event.target.value);
              setSearchOpen(true);
            }}
            onFocus={() => setSearchOpen(true)}
            placeholder="Search models, suites, runs..."
            className="w-full rounded border border-outline-variant bg-surface py-gutter-xs pl-9 pr-gutter-md font-body text-body-sm text-on-surface placeholder:text-on-surface-variant focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/25"
          />

          {showSearchPanel ? (
            <div
              id="global-search-results"
              className="absolute right-0 top-full z-30 mt-gutter-xs max-h-96 w-96 overflow-y-auto rounded-lg border border-outline-variant bg-surface-container-lowest p-gutter-sm shadow-lg"
            >
              {searching ? (
                <p className="p-gutter-sm font-body text-body-sm text-on-surface-variant">
                  Searching…
                </p>
              ) : searchError ? (
                <p
                  role="alert"
                  className="p-gutter-sm font-body text-body-sm text-error"
                >
                  {searchError}
                </p>
              ) : searchResults.length === 0 ? (
                <p className="p-gutter-sm font-body text-body-sm text-on-surface-variant">
                  No matches for “{trimmedQuery}”.
                </p>
              ) : (
                <ul className="flex flex-col gap-1">
                  {searchResults.map((result) => (
                    <li key={result.id}>
                      <Link
                        href={result.href}
                        onClick={() => {
                          setSearchOpen(false);
                          setSearchQuery("");
                        }}
                        className="flex flex-col rounded px-gutter-sm py-gutter-xs hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                      >
                        <span className="flex items-center justify-between gap-gutter-sm">
                          <span className="truncate font-label text-label-md text-on-surface">
                            {result.title}
                          </span>
                          <span className="shrink-0 font-label text-label-sm uppercase text-on-surface-variant">
                            {result.group}
                          </span>
                        </span>
                        <span className="truncate font-body text-body-sm text-on-surface-variant">
                          {result.subtitle}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ) : null}
        </div>

        <div className="relative">
          <button
            type="button"
            aria-label={
              notificationCount > 0
                ? `Notifications (${notificationCount} active)`
                : "Notifications"
            }
            aria-haspopup="dialog"
            aria-expanded={openMenu === "notifications"}
            aria-controls={
              openMenu === "notifications" ? "notifications-panel" : undefined
            }
            onClick={() => toggleMenu("notifications")}
            className={cn(iconButtonClassName, "relative")}
          >
            <Icon name="bell" />
            {notificationCount > 0 ? (
              <span
                className="absolute -right-1 -top-1 inline-flex min-w-4 items-center justify-center rounded-full bg-error px-1 font-mono text-[10px] leading-4 text-on-error"
                aria-hidden="true"
              >
                {notificationCount > 99 ? "99+" : notificationCount}
              </span>
            ) : null}
          </button>

          {openMenu === "notifications" ? (
            <div
              id="notifications-panel"
              role="dialog"
              aria-label="Notifications"
              className={cn(popoverClassName, "right-0 w-80")}
            >
              <h2 className="font-headline text-headline-sm text-on-surface">
                Notifications
              </h2>
              {overviewLoading && !overview ? (
                <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                  Loading alerts…
                </p>
              ) : overviewError && !overview ? (
                <p
                  role="alert"
                  className="mt-gutter-xs font-body text-body-sm text-error"
                >
                  Could not load alerts: {overviewError}
                </p>
              ) : !hasNotifications ? (
                <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                  No active alerts. Pending reviews, gate failures, and open
                  security findings will appear here.
                </p>
              ) : (
                <ul className="mt-gutter-sm flex flex-col gap-gutter-sm">
                  {notifications.openSecurity > 0 ? (
                    <li>
                      <Link
                        href="/security-red-team"
                        onClick={() => setOpenMenu(null)}
                        className="block rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-xs font-body text-body-sm text-on-error-container hover:underline"
                      >
                        {formatNumber(notifications.openSecurity)} open security
                        finding
                        {notifications.openSecurity === 1 ? "" : "s"}
                      </Link>
                    </li>
                  ) : null}
                  {notifications.failedGates > 0 ? (
                    <li>
                      <Link
                        href="/regression-gates"
                        onClick={() => setOpenMenu(null)}
                        className="block rounded border border-error/30 bg-error-container px-gutter-sm py-gutter-xs font-body text-body-sm text-on-error-container hover:underline"
                      >
                        {formatNumber(notifications.failedGates)} failed release
                        gate{notifications.failedGates === 1 ? "" : "s"}
                      </Link>
                    </li>
                  ) : null}
                  {notifications.pendingReviews.slice(0, 4).map((review) => (
                    <li key={String(review.id)}>
                      <Link
                        href="/human-review"
                        onClick={() => setOpenMenu(null)}
                        className="block rounded border border-outline-variant px-gutter-sm py-gutter-xs hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                      >
                        <span className="block font-label text-label-md text-on-surface">
                          Review: {String(review.case_label ?? review.review_code)}
                        </span>
                        <span className="block font-body text-body-sm text-on-surface-variant">
                          {String(review.evaluator_name ?? review.evaluator_key)} ·{" "}
                          {titleCase(String(review.priority ?? "medium"))} priority
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ) : null}
        </div>

        {isDemo ? (
          <Badge variant="warning" className="hidden md:inline-flex">
            Demo view
          </Badge>
        ) : null}

        <div className="relative">
          <button
            type="button"
            aria-label={`Account menu for ${displayName}`}
            aria-haspopup="dialog"
            aria-expanded={openMenu === "account"}
            aria-controls={openMenu === "account" ? "account-panel" : undefined}
            onClick={() => toggleMenu("account")}
            className="flex items-center gap-gutter-sm rounded p-0.5 transition-colors duration-state-change ease-state-change hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <span
              className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-primary-tint font-label text-label-md text-on-primary-tint"
              aria-hidden="true"
            >
              {accountInitials}
            </span>
            <span className="hidden flex-col items-start text-left lg:flex">
              <span className="max-w-40 truncate font-label text-label-md leading-tight text-on-surface">
                {accountPrimary}
              </span>
              <span className="font-body text-body-sm leading-tight text-on-surface-variant">
                {accountSecondary}
              </span>
            </span>
          </button>

          {openMenu === "account" ? (
            <div
              id="account-panel"
              role="dialog"
              aria-label="Account menu"
              className={cn(popoverClassName, "right-0 w-64")}
            >
              <div className="flex flex-col gap-0.5">
                <p className="truncate font-label text-label-md text-on-surface">
                  {accountPrimary}
                </p>
                <p className="truncate font-body text-body-sm text-on-surface-variant">
                  {principal?.user.email ?? accountSecondary}
                </p>
              </div>
              <div className="mt-gutter-xs flex flex-wrap items-center gap-gutter-xs">
                <Badge variant="primary">{roleLabel || "admin"}</Badge>
                {isDemo ? <Badge variant="warning">Demo view</Badge> : null}
                {isOffMode ? (
                  <span className="font-body text-body-sm text-on-surface-variant">
                    Auth off · local dev
                  </span>
                ) : null}
              </div>
              {isDemo ? (
                <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant">
                  Read-only demo. Create, edit, and delete actions are disabled.
                </p>
              ) : null}
              <div className="mt-gutter-sm flex flex-col gap-0.5 border-t border-outline-variant pt-gutter-sm">
                {can("settings:read") ? (
                  <Link
                    href="/settings"
                    onClick={() => setOpenMenu(null)}
                    className="flex items-center gap-gutter-xs rounded px-gutter-sm py-gutter-xs font-body text-body-md text-on-surface-variant transition-colors duration-state-change ease-state-change hover:bg-surface-container-low hover:text-on-surface"
                  >
                    <Icon name="settings" className="h-4 w-4" />
                    Workspace settings
                  </Link>
                ) : null}
                {authMode === "local" && principal ? (
                  <>
                    {!isDemo ? (
                      <button
                        type="button"
                        onClick={() => {
                          setOpenMenu(null);
                          setChangePasswordOpen(true);
                        }}
                        className="flex items-center gap-gutter-xs rounded px-gutter-sm py-gutter-xs text-left font-body text-body-md text-on-surface-variant transition-colors duration-state-change ease-state-change hover:bg-surface-container-low hover:text-on-surface"
                      >
                        <Icon name="shield" className="h-4 w-4" />
                        Change password
                      </button>
                    ) : null}
                    <button
                      type="button"
                      onClick={() => {
                        setOpenMenu(null);
                        void logout().then(() => router.push("/login"));
                      }}
                      className="flex items-center gap-gutter-xs rounded px-gutter-sm py-gutter-xs text-left font-body text-body-md text-on-surface-variant transition-colors duration-state-change ease-state-change hover:bg-surface-container-low hover:text-on-surface"
                    >
                      <Icon name="arrow-right" className="h-4 w-4" />
                      {isDemo ? "Exit demo" : "Sign out"}
                    </button>
                  </>
                ) : null}
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </header>
    <ChangePasswordDialog
      open={changePasswordOpen}
      onOpenChange={setChangePasswordOpen}
    />
    </>
  );
}
