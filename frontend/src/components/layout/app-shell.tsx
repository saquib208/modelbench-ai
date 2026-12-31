"use client";

import { usePathname } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";

import { DemoModeBanner } from "./demo-mode-banner";
import { MobileNavigation } from "./mobile-navigation";
import { Sidebar } from "./sidebar";
import { Topbar } from "./topbar";

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [mobileNavigationOpen, setMobileNavigationOpen] = useState(false);
  const menuButtonRef = useRef<HTMLButtonElement>(null);

  const openMobileNavigation = useCallback(() => {
    setMobileNavigationOpen(true);
  }, []);

  const closeMobileNavigation = useCallback(() => {
    setMobileNavigationOpen(false);
  }, []);

  useEffect(() => {
    setMobileNavigationOpen(false);
  }, [pathname]);

  return (
    <div className="min-h-screen bg-surface text-on-surface">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-gutter-lg focus:top-gutter-lg focus:z-50 focus:rounded focus:border focus:border-primary focus:bg-surface-container-lowest focus:px-gutter-md focus:py-gutter-sm focus:font-label focus:text-label-md focus:text-primary focus:shadow-lg"
      >
        Skip to main content
      </a>

      <div className="flex min-h-screen">
        <Sidebar />

        <div className="flex min-w-0 flex-1 flex-col">
          <Topbar
            onOpenNavigation={openMobileNavigation}
            navigationOpen={mobileNavigationOpen}
            menuButtonRef={menuButtonRef}
          />
          <DemoModeBanner />

          <main
            id="main-content"
            tabIndex={-1}
            className="mx-auto flex w-full max-w-[1440px] flex-1 flex-col gap-gutter-xl px-gutter-lg py-gutter-lg focus-visible:outline-none lg:px-gutter-xl lg:py-gutter-xl"
          >
            {children}
          </main>
        </div>
      </div>

      <MobileNavigation
        open={mobileNavigationOpen}
        onClose={closeMobileNavigation}
        triggerRef={menuButtonRef}
      />
    </div>
  );
}
